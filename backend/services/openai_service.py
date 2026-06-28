"""
OpenAI service — all AI prompts for CompliMY.
Every call wraps the Malaysian fund management context.
Returns parsed JSON (or plain text for Slack chatbot).
"""
import json
import os
from typing import Any, Dict, List, Optional

from openai import OpenAI

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

MALAYSIA_CONTEXT = """Licensed Capital Markets Services firm in Malaysia holding a
Capital Markets Services Licence (CMSL) under the Capital Markets and Services Act 2007.

Regulators:  SC Malaysia (Securities Commission Malaysia) + BNM (Bank Negara Malaysia)
Activities:  Fund Management + Financial Advisory
Clients:     UHNW families, family offices, accredited and institutional investors
Jurisdictions: Malaysia (primary), Labuan IBFC
Compliance:  Dedicated compliance team. SC Malaysia regulatory filings.
             BNM AML/CFT requirements. Production KYC screening may integrate
             Regtank, World-Check, Dow Jones or Tookitaki; this demo uses
             OpenSanctions plus web search as a transparent fallback.

Focus only on regulations relevant to fund management companies, AML/CFT,
and UHNW client onboarding. Ignore banking, insurance, retail brokerage.
Assessment and diff generation must handle Bahasa Malaysia and English source
documents. For citations, use Malaysia-specific references such as the SC
Licensing Handbook (SC-GL/LH-2007), SC Guidelines, CMSA, AMLA 2001 and BNM
AML/CFT policy documents. Never use non-Malaysian regulator notice tags."""


def _call_openai(
    system_prompt: str,
    user_message: str,
    max_tokens: int = 2000,
    model: str | None = None,
) -> str:
    """
    Call OpenAI and return the final text content.
    """
    model = model or MODEL
    api_key = os.getenv("OPENAI_API_KEY", "")

    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable not set")

    client = OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        temperature=0.1,
    )

    return response.choices[0].message.content or ""


def _parse_json_response(text: str) -> Dict[str, Any]:
    """Extract JSON from LLM response, stripping markdown fences and preamble."""
    text = text.strip()

    # Try to extract JSON from markdown fences first
    import re
    fence_match = re.search(r"```(?:json)?\s*\n([\s\S]*?)```", text)
    if fence_match:
        text = fence_match.group(1).strip()
    else:
        # Strip leading non-JSON text (find first [ or {)
        for i, ch in enumerate(text):
            if ch in ("[", "{"):
                text = text[i:]
                break

    # Try to parse; if truncated array/object, attempt repair
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to fix truncated JSON arrays — close open braces/brackets
        repaired = text.rstrip().rstrip(",")
        # Count unmatched brackets
        opens = repaired.count("[") - repaired.count("]")
        opens_b = repaired.count("{") - repaired.count("}")
        repaired += "}" * opens_b + "]" * opens
        return json.loads(repaired)


# ── Web Search: SC Malaysia Regulation Discovery ───────────────────────────

def search_sc_regulations() -> List[Dict[str, Any]]:
    """
    Use OpenAI with web search to find the latest SC Malaysia and BNM
    regulations relevant to fund management companies.
    Returns up to 20 structured regulation items.

    Note: This uses OpenAI Responses API with web_search_preview tool.
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are a regulatory intelligence researcher for a Malaysian fund management company.
Search for the most recent SC Malaysia (Securities Commission Malaysia) and BNM
(Bank Negara Malaysia) regulations, guidelines, and notices relevant to fund management.

Search for:
- SC Malaysia guidelines for fund management companies
- SC Malaysia guidelines on risk management
- CMSA (Capital Markets and Services Act) updates
- SC Malaysia AML/CFT guidelines and updates
- SC Malaysia guidelines on accredited investors and sophisticated investors
- BNM AML/CFT policy documents
- SC Malaysia technology risk management guidelines
- SC Malaysia notices on outsourcing, capital adequacy
- Labuan FSA updates only where CompliMY Capital services Labuan structures

Do NOT include: banking regulations (unless AML/CFT relevant), insurance, retail brokerage,
payment services, digital assets/crypto (unless SC guidelines).

After searching, return a list of up to 20 regulation items.
Each item should include: title, url, published_date (YYYY-MM-DD or null), and
a 200-500 word summary of the regulation and its key requirements for fund managers.

Sort by most recent first. Only include items genuinely relevant to an FMC holding
a CMSL for the regulated activity of fund management and financial advisory."""

    user_msg = (
        "Search for the 20 most recent SC Malaysia, BNM and, where relevant, "
        "Labuan FSA regulations, guidelines, "
        "and notices relevant to licensed fund management companies in Malaysia. "
        "Include CMSA, AML/CFT, and risk management regulations."
    )

    try:
        # OpenAI Responses API with web_search_preview
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

        response = client.responses.create(
            model=MODEL,
            tools=[{"type": "web_search_preview"}],
            input=f"{system_prompt}\n\n{user_msg}\n\nRespond with a JSON array of regulation objects."
        )

        output_text = response.output_text or ""

        if not output_text.strip():
            raise RuntimeError("OpenAI web search returned no text content.")

        result = _parse_json_response(output_text)
        if isinstance(result, list):
            return result
        return []

    except Exception as exc:
        raise RuntimeError(f"OpenAI web search for SC Malaysia regulations failed: {exc}") from exc


# ── Prompt 1: Impact Assessment ────────────────────────────────────────────

def assess_impact(
    source: str,
    doc_type: str,
    tier: int,
    title: str,
    full_text: str,
) -> Dict[str, Any]:
    """
    Assess the regulatory impact on the fund management company.
    Returns: {impact_level, summary, affected_doc_id, affected_areas,
              recommended_action, send_slack_alert, confidence}
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are a compliance AI assistant. Assess the regulatory impact of the provided document.

Respond ONLY with a valid JSON object (no markdown, no extra text) with exactly these keys:
{{
  "impact_level": "high" | "medium" | "low" | "none",
  "summary": "<2-3 sentence impact summary>",
  "affected_doc_id": "<one of DOC-001, DOC-002, or null>",
  "affected_areas": ["<area1>", "<area2>"],
  "recommended_action": "<clear action for the compliance team>",
  "send_slack_alert": true | false,
  "confidence": <0.0 to 1.0>
}}

Rules:
- impact_level is "high" if immediate action or policy change is required.
- impact_level is "medium" if monitoring or review is needed within 30 days.
- impact_level is "low" if informational with no near-term action.
- impact_level is "none" if not relevant.
- send_slack_alert = true if impact_level is "high" or "medium".
- Tier {tier} regulation — Tier 2 is intelligence/signal only, Tier 1 is law/circular.
- Use DOC-001 for compliance manual, AML/CFT, KYC, privacy/PDPA, conduct or client onboarding changes.
- Use DOC-002 for enterprise risk, governance, outsourcing, cross-border, Labuan or board/committee risk changes.
"""

    user_message = f"""Source: {source}
Document type: {doc_type}
Title: {title}

Full text:
{full_text[:8000]}"""

    try:
        text = _call_openai(system_prompt, user_message)
        return _parse_json_response(text)
    except Exception as exc:
        raise RuntimeError(f"OpenAI impact assessment failed: {exc}") from exc


# ── Prompt 2: Paragraph Diff Generation ───────────────────────────────────

def generate_paragraph_diffs(
    regulation: Dict[str, Any],
    paragraphs: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Generate proposed paragraph-level diffs for a Tier 1 regulation.
    Returns: [{paragraph_id, change_type, proposed_text, reason, confidence}]
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are a compliance document editor. Given a new regulation and the current compliance manual paragraphs, propose changes needed to keep the document compliant.

There are THREE types of changes:

1. "modify" — Update an existing paragraph. Keep it CONCISE — only add/change the minimum words needed.
   Do NOT rewrite the entire paragraph. Only modify the specific clause that needs updating.

2. "insert" — Add a NEW short paragraph (2-4 sentences max) for a requirement the manual is missing.
   paragraph_id = the id of the paragraph AFTER which to insert.

3. "delete" — Remove a paragraph that contradicts the regulation.

Respond ONLY with a valid JSON array. Each element:
{{
  "paragraph_id": "<existing paragraph id, or id after which to insert>",
  "change_type": "modify" | "insert" | "delete",
  "proposed_text": "<for modify: the FULL updated paragraph. for insert: the new paragraph text>",
  "reason": "<cite specific section/paragraph from the regulation, then 1-2 sentence explanation>",
  "confidence": <0.0 to 1.0>
}}

Rules:
- For "modify": proposed_text = the FULL paragraph with your changes integrated. Keep changes minimal.
- For "insert": proposed_text = a short new paragraph (2-4 sentences).
- Only include changes with confidence >= 0.6.
- Maximum 5 diffs per regulation.
- Cite the specific section from the regulation using Malaysia-specific references only
  (for example SC-GL/LH-2007, SC Guidelines, CMSA, AMLA 2001, BNM AML/CFT policy
  documents or Labuan FSA guidance where applicable). Do not emit non-Malaysian
  regulator notice tags.
- Focus ONLY on MATERIAL compliance gaps — skip cosmetic/wording changes.
- Do NOT add lengthy preambles. Be surgical.
"""

    paragraphs_json = json.dumps(paragraphs, indent=2)
    reg_summary = f"""Regulation ID: {regulation.get('id')}
Source: {regulation.get('source')}
Title: {regulation.get('title')}
Impact summary: {regulation.get('impact_summary')}
Affected areas: {regulation.get('affected_areas')}

Full text:
{str(regulation.get('full_text', ''))[:6000]}"""

    user_message = f"""{reg_summary}

Current document paragraphs:
{paragraphs_json[:4000]}"""

    try:
        text = _call_openai(system_prompt, user_message)
        result = _parse_json_response(text)
        if isinstance(result, list):
            return result
        return []
    except Exception as exc:
        raise RuntimeError(f"OpenAI diff generation failed: {exc}") from exc


# ── Prompt 3: KYC Risk Summary ─────────────────────────────────────────────

def kyc_risk_summary(
    client_json: Dict[str, Any],
    sanctions_result: Optional[str],
    adverse_media_result: Optional[str],
) -> Dict[str, Any]:
    """
    Generate a KYC risk summary for a client.
    Returns: {risk_rating, accredited_investor_eligible, risk_factors,
              enhanced_due_diligence_required, edd_reasons,
              review_frequency_years, summary, recommended_action, confidence}
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are a KYC compliance AI. Assess the risk profile of this client
under SC Malaysia and BNM AML/CFT requirements for an FMC holding a CMSL
for the regulated activity of fund management.

Respond ONLY with a valid JSON object (no markdown, no extra text):
{{
  "risk_rating": "low" | "medium" | "high",
  "accredited_investor_eligible": true | false,
  "risk_factors": ["<factor1>", "<factor2>"],
  "enhanced_due_diligence_required": true | false,
  "edd_reasons": ["<reason1>"],
  "review_frequency_years": <1 | 2 | 3>,
  "summary": "<3-5 sentence comprehensive risk summary>",
  "recommended_action": "<clear next step for the RM>",
  "confidence": <0.0 to 1.0>
}}

Rules:
- Accredited investor threshold: investment_amount >= 2,000,000 MYR equivalent.
- High risk triggers EDD: PEP, sanctions hit, adverse media, high-risk jurisdiction.
- Only describe "adverse media" when the Adverse media result has adverse_findings=true.
- OpenSanctions candidates below 0.85 are weak fuzzy candidates, not confirmed hits.
- review_frequency_years: high=1, medium=2, low=3.
"""

    sanctions_parsed = sanctions_result or "Not yet run"
    adverse_parsed = adverse_media_result or "Not yet run"

    user_message = f"""Client information:
{json.dumps(client_json, indent=2, default=str)}

Sanctions screening result:
{sanctions_parsed}

Adverse media result:
{adverse_parsed}"""

    try:
        text = _call_openai(system_prompt, user_message)
        return _parse_json_response(text)
    except Exception as exc:
        raise RuntimeError(f"OpenAI KYC summary failed: {exc}") from exc


# ── Prompt 4: Adverse Media ────────────────────────────────────────────────

def adverse_media_analysis(
    full_name: str,
    nationality: Optional[str],
    associated_entities: Optional[List[str]],
    search_results: Any,
) -> Dict[str, Any]:
    """
    Analyse adverse media findings.
    Returns: {adverse_findings, severity, findings, recommendation, confidence}
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are an adverse media compliance analyst.
Analyse the provided search results for adverse media related to this individual or entity.

Respond ONLY with a valid JSON object (no markdown, no extra text):
{{
  "adverse_findings": true | false,
  "severity": "none" | "low" | "medium" | "high",
  "findings": [
    {{
      "headline": "<headline>",
      "source": "<source>",
      "date": "<date or null>",
      "relevance": "<why this is relevant>"
    }}
  ],
  "recommendation": "<clear action — clear | monitor | escalate | reject>",
  "confidence": <0.0 to 1.0>
}}

Rules:
- Include findings that are genuinely adverse for AML/CFT, PEP or reputational-risk review:
  fraud, money laundering, sanctions, criminal activity, corruption, bribery,
  abuse of public office, procurement controversy, conflict-of-interest
  allegations, regulatory action, or unresolved integrity concerns.
- For PEPs, credible public-office or procurement controversies may be low or
  medium severity even if no criminal charge is reported; explain the outcome
  if the person was cleared.
- Ignore irrelevant, positive, purely partisan, or trivial personal-conduct
  stories unless they connect to integrity, public office, procurement, money,
  regulatory breaches or financial crime.
- severity "high" if criminal conviction, sanctions, money laundering,
  fraud, bribery or serious unresolved corruption involvement.
"""

    user_message = f"""Subject: {full_name}
Nationality: {nationality or 'Unknown'}
Associated entities: {json.dumps(associated_entities or [])}

Web search results:
{json.dumps(search_results, indent=2, default=str)[:6000]}"""

    try:
        text = _call_openai(system_prompt, user_message)
        return _parse_json_response(text)
    except Exception as exc:
        raise RuntimeError(f"OpenAI adverse media analysis failed: {exc}") from exc


# ── Prompt 6: Relevance Filter ─────────────────────────────────────────────

def filter_relevant_regulations(
    items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Filter scraped items for relevance to the Malaysian CMSL licence.
    Returns up to 20 most relevant items.
    """
    if not items:
        return []

    system_prompt = f"""{MALAYSIA_CONTEXT}

You are a regulatory intelligence filter. Given a list of scraped regulatory items,
identify which are relevant to a Malaysian fund management company's specific licences and operations.

INCLUDE regulations about:
- Fund management companies holding a CMSL for fund management
- Financial adviser requirements
- AML/CFT requirements, sanctions screening, CDD/EDD
- Accredited / sophisticated investor rules
- Regulatory filings, capital adequacy
- Technology risk management (TRM), outsourcing, business continuity
- Market conduct, conflicts of interest

EXCLUDE regulations about:
- Banking (deposit-taking)
- Insurance
- Retail brokerage for non-accredited investors
- Payment services
- Digital assets / crypto exchange licensing (unless SC guidelines)

Respond ONLY with a JSON array of indices (0-based) of the relevant items,
sorted by relevance (most relevant first). Maximum 20 items.
Example: [3, 0, 7, 12]
If nothing is relevant, return [].
"""

    items_summary = json.dumps(
        [
            {"index": i, "title": item["title"], "text": item.get("full_text", "")[:500]}
            for i, item in enumerate(items)
        ],
        indent=2,
    )

    try:
        text = _call_openai(system_prompt, f"Scraped items:\n{items_summary[:8000]}")
        indices = _parse_json_response(text)
        if isinstance(indices, list):
            return [items[i] for i in indices if isinstance(i, int) and 0 <= i < len(items)][:20]
        return []
    except Exception as exc:
        raise RuntimeError(f"OpenAI relevance filter failed: {exc}") from exc


# ── Prompt 5: Slack Chatbot ────────────────────────────────────────────────

def slack_chatbot_response(
    thread_history: List[Dict[str, Any]],
    overdue_obligations: List[Dict[str, Any]],
    upcoming_obligations: List[Dict[str, Any]],
    recent_regulations: List[Dict[str, Any]],
    compliance_score: float,
    latest_message: str,
) -> str:
    """
    Generate a plain text response for the Slack compliance chatbot.
    Returns plain text (not JSON).
    """
    system_prompt = f"""{MALAYSIA_CONTEXT}

You are Mimi, the CompliMY AI assistant on Slack.
Answer compliance questions concisely, accurately, and helpfully.
You have access to real-time compliance data provided below.
Never fabricate specific regulation references — only cite what is in the provided data.
Do not use emojis. Use plain text with minimal formatting.
Keep responses under 300 words.
"""

    context_block = f"""Current compliance score: {compliance_score:.1f}%

Overdue obligations ({len(overdue_obligations)}):
{json.dumps(overdue_obligations[:5], indent=2, default=str)}

Upcoming obligations in next 14 days ({len(upcoming_obligations)}):
{json.dumps(upcoming_obligations[:5], indent=2, default=str)}

Recent regulatory updates ({len(recent_regulations)}):
{json.dumps(recent_regulations[:3], indent=2, default=str)}

Thread history:
{json.dumps(thread_history[-10:], indent=2, default=str)}

Latest message from user: {latest_message}"""

    try:
        return _call_openai(system_prompt, context_block).strip()
    except Exception as exc:
        raise RuntimeError(f"OpenAI Slack chatbot failed: {exc}") from exc
