"""Slash commands: /generate-teaser, /pipeline-status."""
import logging
import os

logger = logging.getLogger(__name__)


def register_command_handlers(app):

    @app.command("/generate-teaser")
    def handle_generate_teaser(ack, command, client):
        ack()
        company_name = command.get("text", "").strip()
        channel = command.get("channel_id", "")

        if not company_name:
            client.chat_postEphemeral(
                channel=channel,
                user=command["user_id"],
                text="Usage: `/generate-teaser Company Name`",
            )
            return

        try:
            from mimi.db import list_deals
            from backend.db import get_db

            # Find the deal by company name OR contact person
            deals = list_deals(limit=100)
            search = company_name.lower()
            deal = next((d for d in deals if search in d["company_name"].lower()), None)
            if not deal:
                deal = next((d for d in deals if d.get("contact_person") and search in d["contact_person"].lower()), None)

            # If still no deal, check KYC clients and create a deal on the fly
            if not deal:
                conn2 = get_db()
                kyc_match = conn2.execute(
                    "SELECT full_name, status, risk_rating FROM kyc_clients WHERE full_name LIKE ? ORDER BY created_at DESC LIMIT 1",
                    (f"%{company_name}%",),
                ).fetchone()
                conn2.close()

                if kyc_match:
                    kyc_match = dict(kyc_match)
                    from mimi.db import insert_deal as _insert
                    deal = _insert({
                        "company_name": company_name,
                        "contact_person": kyc_match["full_name"],
                        "stage": "Lead",
                    })
                else:
                    client.chat_postEphemeral(
                        channel=channel,
                        user=command["user_id"],
                        text=f":x: No deal or KYC record found for *{company_name}*. Post a lead first.",
                    )
                    return

            # Check KYC status — must be approved or low risk
            contact = deal.get("contact_person") or deal["company_name"]
            conn = get_db()
            kyc = conn.execute(
                "SELECT id, status, risk_rating FROM kyc_clients WHERE full_name LIKE ? ORDER BY created_at DESC LIMIT 1",
                (f"%{contact}%",),
            ).fetchone()
            conn.close()

            if kyc:
                kyc = dict(kyc)
                if kyc["risk_rating"] == "high" and kyc["status"] != "approved":
                    client.chat_postEphemeral(
                        channel=channel,
                        user=command["user_id"],
                        text=f":rotating_light: Cannot generate teaser — *{contact}* is flagged HIGH risk (KYC: `{kyc['id']}`). Get compliance approval first.",
                    )
                    return

            from mimi.formatters.documents import generate_teaser
            path = generate_teaser(
                company_name=deal["company_name"],
                sector=deal.get("sector", ""),
                deal_type=deal.get("deal_type", "Advisory"),
                contact=deal.get("contact_person", ""),
                notes=deal.get("notes", ""),
            )

            status_note = ""
            if kyc and kyc["status"] == "approved":
                status_note = " | :white_check_mark: KYC Approved"
            elif kyc and kyc["risk_rating"] == "low":
                status_note = " | :large_green_circle: Low Risk"
            elif kyc:
                status_note = f" | :warning: KYC: {kyc['status']}"

            client.files_upload_v2(
                channels=[channel],
                file=path,
                filename=f"{company_name.replace(' ', '_')}_Teaser.docx",
                initial_comment=f":page_facing_up: Deal teaser for *{deal['company_name']}* — CONFIDENTIAL{status_note}",
            )
        except Exception as exc:
            logger.error("Teaser generation failed: %s", exc)
            client.chat_postEphemeral(
                channel=channel,
                user=command["user_id"],
                text=f"Error generating teaser: {exc}",
            )

    @app.command("/pipeline-status")
    def handle_pipeline_status(ack, command, client):
        ack()
        channel = command.get("channel_id", "")

        try:
            from mimi.db import get_pipeline_summary
            from mimi.formatters.blocks import pipeline_summary_blocks

            summary = get_pipeline_summary()
            client.chat_postMessage(
                channel=channel,
                blocks=pipeline_summary_blocks(summary),
                text="Pipeline Summary",
            )
        except Exception as exc:
            logger.error("Pipeline status failed: %s", exc)
            client.chat_postEphemeral(
                channel=channel,
                user=command["user_id"],
                text=f"Error: {exc}",
            )
