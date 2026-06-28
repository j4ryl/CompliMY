"""
Seed a pre-built Malaysia demo regulation with pending diffs against DOC-001.
This guarantees the document diff review demo works without live scraping.
"""
import json
from datetime import datetime, timezone
from backend.data.seed_documents import _DOC_001_PARAS, _build_content

DEMO_REG_ID = "REG-DEMO0001"
DEMO_DOC_ID = "DOC-001"


def _para_id(index: int) -> str:
    return f"DOC-001-P-{index + 1:04d}"


def run(conn, force_reset: bool = False):
    now = datetime.now(timezone.utc).isoformat()

    if force_reset:
        conn.execute("DELETE FROM document_paragraphs WHERE doc_id = ?", (DEMO_DOC_ID,))
        conn.execute(
            """UPDATE documents
               SET content = ?, version = 1, last_updated = ?, updated_by = 'seed',
                   google_doc_id = NULL, google_doc_url = NULL
               WHERE id = ?""",
            (_build_content(_DOC_001_PARAS), now, DEMO_DOC_ID),
        )
        conn.commit()

    existing_paras = conn.execute(
        "SELECT COUNT(*) FROM document_paragraphs WHERE doc_id = ?", (DEMO_DOC_ID,)
    ).fetchone()[0]

    if existing_paras == 0:
        for i, (heading_level, text) in enumerate(_DOC_001_PARAS):
            conn.execute(
                """INSERT OR IGNORE INTO document_paragraphs
                   (id, doc_id, order_index, heading_level, text, is_deleted, last_updated, updated_by)
                   VALUES (?, ?, ?, ?, ?, 0, ?, 'seed')""",
                (_para_id(i), DEMO_DOC_ID, float(i + 1), heading_level, text, now),
            )
        conn.commit()
        print(f"Seed demo: inserted {len(_DOC_001_PARAS)} paragraphs for DOC-001.")

    existing_reg = conn.execute(
        "SELECT id FROM regulations WHERE id = ?", (DEMO_REG_ID,)
    ).fetchone()

    if not existing_reg:
        full_text = (
            "SC Malaysia and BNM-aligned compliance expectations require Malaysian CMSL fund managers "
            "to maintain a documented regulatory change register, evidence AML/CFT risk-based customer "
            "due diligence, screen customers and beneficial owners against sanctions and PEP sources, "
            "record suspicious transaction reporting decisions, and strengthen PDPA controls for KYC data. "
            "High-risk clients should require senior management approval before onboarding, unresolved "
            "sanctions or PEP matches should block approval, and client data transfers to cloud or cross-border "
            "vendors should be reviewed by Compliance."
        )
        impact_summary = (
            "This Malaysia regulatory update directly affects CompliMY Capital's Compliance Manual. Immediate actions: "
            "tighten breach escalation, add senior management approval for high-risk AML/CFT relationships, "
            "document STR decision rationale, and add PDPA controls for KYC data exports."
        )
        conn.execute(
            """INSERT INTO regulations
               (id, source, doc_type, tier, title, published_date, scraped_at,
                raw_url, pdf_url, content_hash, full_text,
                impact_level, impact_summary, affected_doc_id, affected_areas,
                confidence, slack_sent, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'assessed')""",
            (
                DEMO_REG_ID,
                "SC Malaysia / BNM",
                "guidance",
                1,
                "Malaysia CMSL Compliance Update - AML/CFT, Regulatory Change and PDPA Controls",
                "2026-06-21",
                now,
                "https://www.sc.com.my/regulation/guidelines",
                "",
                "demo-reg-hash-malaysia-cmsl-2026",
                full_text,
                "high",
                impact_summary,
                "DOC-001",
                json.dumps(["AML/KYC", "sanctions screening", "STR decisions", "PDPA", "regulatory change"]),
                0.92,
            ),
        )
        conn.commit()
        print("Seed demo: inserted demo regulation REG-DEMO0001.")

    existing_diffs = conn.execute(
        "SELECT COUNT(*) FROM document_diffs WHERE regulation_id = ?", (DEMO_REG_ID,)
    ).fetchone()[0]

    if existing_diffs == 0:
        diffs = [
            {
                "id": "DIFF-DEMO001",
                "paragraph_index": 14,
                "change_type": "modify",
                "proposed_text": (
                    "All suspected breaches must be reported to the Compliance Officer within one business day. "
                    "Potential AML/CFT, sanctions, privacy or client-impacting breaches must be escalated immediately, "
                    "assessed for regulatory notification, and logged with root cause, owner, target date and closure evidence."
                ),
                "reason": "Malaysia POC migration: breach handling should route through Compliance and cover SC Malaysia, BNM/AMLA and PDPA notification assessment rather than a non-Malaysian escalation path.",
                "confidence": 0.91,
            },
            {
                "id": "DIFF-DEMO002",
                "paragraph_index": 63,
                "change_type": "modify",
                "proposed_text": (
                    "EDD applies to PEPs, high-risk jurisdictions, complex or opaque structures, adverse media, "
                    "unusual transaction patterns, high-value relationships and unclear source of wealth. Senior "
                    "management approval is required before onboarding high-risk clients, and Compliance must record "
                    "source of wealth evidence, screening results, approval rationale and next review date."
                ),
                "reason": "BNM-aligned AML/CFT controls require a defensible risk-based EDD process with senior management approval and clear evidence for high-risk relationships.",
                "confidence": 0.89,
            },
            {
                "id": "DIFF-DEMO003",
                "paragraph_index": 56,
                "change_type": "modify",
                "proposed_text": (
                    "Personal data, including MyKad/passport details, address, contact information, financial data "
                    "and beneficial ownership information, is collected only for legitimate business and regulatory "
                    "purposes. KYC exports, cross-border cloud processing and vendor access require documented "
                    "Compliance review covering notice, consent or lawful basis, security safeguards, retention and deletion."
                ),
                "reason": "Malaysia migration: KYC workflows process sensitive investor data, so the POC needs visible PDPA controls and vendor/cross-border review language.",
                "confidence": 0.88,
            },
        ]

        for diff in diffs:
            para_index = diff["paragraph_index"]
            conn.execute(
                """INSERT INTO document_diffs
                   (id, regulation_id, doc_id, paragraph_id, change_type,
                    original_text, proposed_text, reason, confidence, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
                (
                    diff["id"],
                    DEMO_REG_ID,
                    DEMO_DOC_ID,
                    _para_id(para_index),
                    diff["change_type"],
                    _DOC_001_PARAS[para_index][1],
                    diff["proposed_text"],
                    diff["reason"],
                    diff["confidence"],
                    now,
                ),
            )

        conn.commit()
        print("Seed demo: inserted 3 pending diffs for REG-DEMO0001.")
    else:
        print(f"Seed demo: {existing_diffs} diffs already exist, skipping.")
