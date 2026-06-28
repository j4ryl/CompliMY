"""Slack Block Kit message builders for Mimi, the CompliMY deal-intake assistant."""
import os


def deal_summary_blocks(deal: dict) -> list:
    """Rich deal summary card posted as thread reply."""
    risk_emoji = {"high": ":red_circle:", "medium": ":large_orange_circle:", "low": ":large_green_circle:"}
    kyc_emoji = risk_emoji.get(deal.get("kyc_risk", ""), ":white_circle:")

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"New Lead: {deal['company_name']}"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Contact*\n{deal.get('contact_person', '—')}"},
                {"type": "mrkdwn", "text": f"*Sector*\n{deal.get('sector', '—')}"},
                {"type": "mrkdwn", "text": f"*Deal Type*\n{deal.get('deal_type', 'Advisory')}"},
                {"type": "mrkdwn", "text": f"*Stage*\n{deal.get('stage', 'Lead')}"},
            ],
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": f"Deal ID: `{deal['id']}` | Created: {deal.get('created_at', '—')[:10]}"},
            ],
        },
    ]
    if deal.get("notes"):
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"_{deal['notes']}_"},
        })
    return blocks


def kyc_result_blocks(deal: dict, sanctions: dict, adverse: dict) -> list:
    """KYC screening result card posted as thread reply."""
    sr = sanctions.get("screening_result", {})
    status = sr.get("status", "unknown")
    sanctions_hit = sr.get("sanctions_hit", False)
    pep_hit = sr.get("pep_hit", False)

    if sanctions_hit:
        icon = ":rotating_light:"
    elif pep_hit:
        icon = ":warning:"
    elif status in ("clear", "unresolved", "no match"):
        icon = ":white_check_mark:"
    else:
        icon = ":grey_question:"

    summary = sr.get("summary", "No result")
    matches = sr.get("matches", []) or []
    closest = matches[0] if matches else None
    closest_text = ""
    if closest:
        topics = ", ".join(closest.get("topics", [])[:3]) or "watchlist"
        closest_label = "Closest match" if status == "hit" or closest.get("actionable") else "Closest candidate"
        closest_text = (
            f"*{closest_label}*\n{closest.get('name', 'Unknown')} "
            f"(score {closest.get('score', 0)}, {topics})"
        )

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"{icon} KYC Screening: {deal.get('contact_person', deal['company_name'])}"},
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*KYC Vendor Screening* _(production: Regtank / World-Check; demo: OpenSanctions)_"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Sanctions*\n{'*HIT*' if sanctions_hit else ':white_check_mark: Clear'}"},
                {"type": "mrkdwn", "text": f"*PEP*\n{'*HIT*' if pep_hit else ':white_check_mark: Clear'}"},
                {"type": "mrkdwn", "text": f"*Risk Score*\n{sr.get('risk_score', 0)}"},
                {"type": "mrkdwn", "text": f"*Status*\n{status.upper()}"},
            ],
        },
        *([{
            "type": "section",
            "text": {"type": "mrkdwn", "text": closest_text},
        }] if closest_text else []),
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"_{summary[:1500]}_"},
        },
        {"type": "divider"},
    ]

    # Adverse media section — always show
    raw = adverse.get("raw_response", "")
    baidu_results = adverse.get("results", [])
    baidu_searched = adverse.get("baidu_searched", False)

    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": "*Adverse Media Search (OpenAI Web Search)*"},
    })

    if raw:
        # Truncate but keep meaningful content
        clean = raw.replace("```json", "").replace("```", "").strip()
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": clean[:2500]},
        })
    else:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "_No adverse media findings from web search._"},
        })

    # Baidu results for Chinese clients
    if baidu_searched and baidu_results:
        baidu_text = "*Baidu Search Results (Chinese language):*\n"
        for r in baidu_results[:3]:
            baidu_text += f"  :small_blue_diamond: {r.get('title', '')[:80]}\n"
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": baidu_text},
        })
    elif baidu_searched:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "_Baidu search: no adverse results found._"},
        })

    # Overall assessment
    has_adverse = bool(raw and ("adverse" in raw.lower() or "fraud" in raw.lower() or "sanction" in raw.lower()))
    overall = ":rotating_light: *Requires review*" if (sanctions_hit or pep_hit or has_adverse) else ":white_check_mark: *Cleared for initial engagement*"
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "section",
        "text": {"type": "mrkdwn", "text": f"*Overall Assessment:* {overall}"},
    })

    return blocks


def compliance_alert_blocks(deal: dict, risk_level: str, reason: str) -> list:
    """Alert posted to #compliance-alerts for high-risk deals."""
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f":rotating_light: HIGH RISK DEAL: {deal['company_name']}"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Contact*\n{deal.get('contact_person', '—')}"},
                {"type": "mrkdwn", "text": f"*Deal ID*\n`{deal['id']}`"},
                {"type": "mrkdwn", "text": f"*Risk Level*\n{risk_level.upper()}"},
                {"type": "mrkdwn", "text": f"*Source*\nMimi deal intake"},
            ],
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": reason[:2000]},
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Review in CompliMY"},
                    "url": f"{os.getenv('APP_BASE_URL', 'http://localhost:3000')}/kyc",
                    "style": "danger",
                },
            ],
        },
    ]


def pipeline_summary_blocks(summary: dict) -> list:
    """Pipeline overview for weekly briefing or query response."""
    stages = summary.get("by_stage", {})
    stage_lines = "\n".join(f"  {s}: *{c}*" for s, c in stages.items()) or "  No deals"

    kyc = summary.get("by_kyc_status", {})
    kyc_lines = "\n".join(f"  {s}: *{c}*" for s, c in kyc.items()) or "  No data"

    recent = summary.get("recent_deals", [])
    recent_lines = "\n".join(
        f"  `{d['id']}` {d['company_name']} — {d['stage']} ({d.get('kyc_status', '?')})"
        for d in recent[:5]
    ) or "  No recent deals"

    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": ":bar_chart: Mimi Deal Intake"},
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Total Deals:* {summary.get('total_deals', 0)}"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*By Stage*\n{stage_lines}"},
                {"type": "mrkdwn", "text": f"*By KYC Status*\n{kyc_lines}"},
            ],
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Recent Deals*\n{recent_lines}"},
        },
    ]
