"""Lead intake handler — listens to the configured deal-intake channel."""
import json
import logging
import os
import re
import threading

logger = logging.getLogger(__name__)

COMPLIANCE_ALERTS_CHANNEL = os.getenv("SLACK_COMPLIANCE_ALERTS_CHANNEL_ID", "")


def register_pipeline_handler(app):
    """Register message handler for the deal-intake channel."""

    @app.message(re.compile(r".*", re.DOTALL))
    def handle_pipeline_message(message, say, client):
        # Ignore bot messages
        if message.get("bot_id") or message.get("subtype"):
            return

        text = message.get("text", "")
        channel = message.get("channel", "")
        ts = message.get("ts", "")

        # Only process messages that look like leads (have company/person names)
        if len(text) < 10:
            return

        # Process in background to respond to Slack fast
        threading.Thread(
            target=_process_lead,
            args=(text, channel, ts, say, client),
            daemon=True,
        ).start()


def _process_lead(text: str, channel: str, ts: str, say, client):
    """Parse lead from message, create deal, run KYC, post results."""
    try:
        from backend.services.openai_service import _call_openai, _parse_json_response
        from backend.services.opensanctions_service import sanctions_check
        from backend.services.websearch_service import search_adverse_media
        from mimi.db import insert_deal, update_deal
        from mimi.formatters.blocks import deal_summary_blocks, kyc_result_blocks, compliance_alert_blocks

        # Step 1: Use OpenAI to parse the lead from natural language
        parse_prompt = """Extract deal information from this Slack message. Return JSON:
{"company_name": "", "contact_person": "", "sector": "", "deal_type": "Advisory", "deal_size_myr": null, "notes": ""}
If info is missing, leave as empty string or null. company_name is required."""

        parsed_text = _call_openai(parse_prompt, text, max_tokens=500)
        try:
            lead = _parse_json_response(parsed_text)
        except Exception:
            lead = {"company_name": text[:50], "contact_person": "", "sector": "", "notes": text}

        if not lead.get("company_name"):
            return

        # Step 2: Insert deal
        lead["slack_channel"] = channel
        lead["slack_thread_ts"] = ts
        deal = insert_deal(lead)
        logger.info("New deal: %s - %s", deal["id"], deal["company_name"])

        # Step 2b: Also create a KYC client so it appears on the website
        from backend.db import get_db
        from uuid import uuid4
        from datetime import datetime, timezone
        conn = get_db()
        kyc_id = f"KYC-{uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc).isoformat()
        try:
            conn.execute(
                """INSERT INTO kyc_clients (id, full_name, nationality, status, created_by, created_at)
                   VALUES (?, ?, ?, 'in_progress', 'mimi-deal-intake', ?)""",
                (kyc_id, deal.get("contact_person") or deal["company_name"],
                 lead.get("nationality", ""), now),
            )
            conn.commit()
            logger.info("Created KYC case: %s for %s", kyc_id, deal.get("contact_person"))
        except Exception as exc:
            logger.warning("KYC client creation failed: %s", exc)
        finally:
            conn.close()

        # Step 3: Post deal summary as thread reply
        say(
            blocks=deal_summary_blocks(deal),
            thread_ts=ts,
        )

        # Step 4: Run KYC screening
        contact = deal.get("contact_person") or deal.get("company_name")
        sanctions = sanctions_check(full_name=contact)
        adverse = search_adverse_media(full_name=contact)

        # Determine risk — check sanctions, PEP, AND adverse media
        sr = sanctions.get("screening_result", {})
        adverse_raw = adverse.get("raw_response", "").lower()
        has_serious_adverse = any(kw in adverse_raw for kw in [
            "fraud", "criminal", "indicted", "sanction", "money laundering",
            "corruption", "investigation", "charged", "convicted", "pep",
        ])

        if sr.get("sanctions_hit") or sr.get("pep_hit"):
            risk = "high"
        elif has_serious_adverse:
            risk = "high"
        elif sr.get("risk_score", 0) > 30:
            risk = "medium"
        else:
            risk = "low"

        update_deal(deal["id"], {
            "kyc_status": "screened",
            "kyc_risk": risk,
            "compliance_flag": "clear" if risk == "low" else risk,
        })
        deal["kyc_risk"] = risk

        # Update KYC client with screening results
        import json as _json
        try:
            conn = get_db()
            conn.execute(
                """UPDATE kyc_clients SET sanctions_result = ?, adverse_media_result = ?,
                   risk_rating = ?, status = 'submitted'
                   WHERE id = ?""",
                (_json.dumps(sanctions, default=str),
                 _json.dumps(adverse, default=str),
                 risk, kyc_id),
            )
            conn.commit()
            conn.close()
            # Sync to Google Sheets
            try:
                from backend.services.google_sheets_service import sync_kyc_to_sheets
                sync_kyc_to_sheets()
            except Exception:
                pass
        except Exception as exc:
            logger.warning("KYC update failed: %s", exc)

        # Step 5: Post KYC results as thread reply
        say(
            blocks=kyc_result_blocks(deal, sanctions, adverse),
            thread_ts=ts,
        )

        # Step 6: If high risk, alert #compliance-alerts
        if risk == "high" and COMPLIANCE_ALERTS_CHANNEL:
            reason = sr.get("summary", "High risk detected during screening.")
            try:
                client.chat_postMessage(
                    channel=COMPLIANCE_ALERTS_CHANNEL,
                    blocks=compliance_alert_blocks(deal, risk, reason),
                    text=f"HIGH RISK: {deal['company_name']}",
                )

                # Send voice alert for high-risk KYC
                try:
                    from backend.services.slack_service import send_voice_alert
                    voice_text = f"High risk KYC alert. {deal.get('company_name', 'Unknown')}. {reason[:150]}"
                    send_voice_alert(COMPLIANCE_ALERTS_CHANNEL, voice_text)
                except Exception as voice_exc:
                    logger.warning("Voice alert failed: %s", voice_exc)

            except Exception as exc:
                logger.warning("Failed to post compliance alert: %s", exc)

        # Add reaction to original message
        try:
            emoji = "white_check_mark" if risk == "low" else ("warning" if risk == "medium" else "rotating_light")
            client.reactions_add(channel=channel, timestamp=ts, name=emoji)
        except Exception:
            pass

    except Exception as exc:
        logger.error("Deal intake processing error: %s", exc)
        try:
            say(text=f"Error processing lead: {exc}", thread_ts=ts)
        except Exception:
            pass
