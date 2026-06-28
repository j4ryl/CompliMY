"""
Seed KYC cases for the Malaysia POC.
These are fictional cases for demo flow only.
"""
import json
from datetime import datetime, timezone


KYC_CASES = [
    {
        "id": "KYC-DEMO001",
        "account_type": "Individual",
        "full_name": "Aisha Rahman",
        "fund_scheme": "CompliMY Growth Fund",
        "nationality": "Malaysian",
        "id_number": "900101-10-1234",
        "date_of_birth": "1990-01-01",
        "place_of_birth": "Kuala Lumpur",
        "address": "Mont Kiara, Kuala Lumpur",
        "country_of_residence": "Malaysia",
        "source_of_funds": "Employment income and investment portfolio",
        "investment_amount": 2500000,
        "purpose_of_investment": "Long-term growth allocation",
        "risk_rating": "low",
        "ai_risk_summary": json.dumps({
            "risk_rating": "low",
            "summary": "Malaysian resident with clear source of funds, no sanctions match and no adverse media in the demo dataset.",
            "recommendation": "Proceed with standard onboarding subject to document completion.",
            "confidence": 0.86,
        }),
        "sanctions_result": json.dumps({
            "configured": False,
            "match": False,
            "source": "OpenSanctions demo adapter",
            "notes": "No sanctions or PEP match found in demo mode.",
        }),
        "adverse_media_result": json.dumps({
            "adverse_findings": False,
            "severity": "low",
            "summary": "No adverse media found in demo mode.",
        }),
        "accredited_investor": 1,
        "rm_notes": "Existing relationship, clean onboarding pack, source of funds evidenced by bank statements.",
        "status": "submitted",
        "created_by": "relationship-manager",
    },
    {
        "id": "KYC-DEMO002",
        "account_type": "Corporate",
        "full_name": "Rimba Capital Sdn Bhd",
        "fund_scheme": "CompliMY Private Markets Fund",
        "nationality": "Malaysia",
        "id_number": "202001012345",
        "date_of_birth": None,
        "place_of_birth": None,
        "address": "Bangsar South, Kuala Lumpur",
        "country_of_residence": "Malaysia",
        "source_of_funds": "Operating cash flow and shareholder capital",
        "investment_amount": 5000000,
        "purpose_of_investment": "Treasury diversification",
        "risk_rating": "medium",
        "ai_risk_summary": json.dumps({
            "risk_rating": "medium",
            "summary": "Corporate onboarding requires beneficial ownership evidence and enhanced review of shareholder source of wealth.",
            "recommendation": "Request latest SSM profile, ownership chart and board approval before submission.",
            "confidence": 0.82,
        }),
        "sanctions_result": None,
        "adverse_media_result": None,
        "accredited_investor": 0,
        "rm_notes": "Pending ownership chart and latest board resolution.",
        "status": "in_progress",
        "created_by": "relationship-manager",
    },
    {
        "id": "KYC-DEMO003",
        "account_type": "Individual",
        "full_name": "Daniel Lim",
        "fund_scheme": "CompliMY Growth Fund",
        "nationality": "Singaporean",
        "id_number": "S7654321A",
        "date_of_birth": "1982-04-18",
        "place_of_birth": "Singapore",
        "address": "Bukit Damansara, Kuala Lumpur",
        "country_of_residence": "Malaysia",
        "source_of_funds": "Consulting income",
        "investment_amount": 1200000,
        "purpose_of_investment": "Portfolio diversification",
        "risk_rating": "high",
        "ai_risk_summary": json.dumps({
            "risk_rating": "high",
            "summary": "Demo case rejected because source of wealth evidence is incomplete and adverse media requires clarification.",
            "recommendation": "Do not onboard until documentary evidence and Compliance review are complete.",
            "confidence": 0.79,
        }),
        "sanctions_result": json.dumps({
            "configured": False,
            "match": False,
            "source": "OpenSanctions demo adapter",
            "notes": "No sanctions match, but unresolved adverse media remains.",
        }),
        "adverse_media_result": json.dumps({
            "adverse_findings": True,
            "severity": "medium",
            "summary": "Demo adverse media flag for unresolved business dispute.",
        }),
        "accredited_investor": 0,
        "rm_notes": "Client could not provide complete source of wealth evidence before review.",
        "status": "rejected",
        "created_by": "relationship-manager",
        "reviewed_by": "compliance-officer",
        "rejection_reason": "Incomplete source of wealth evidence and unresolved adverse media clarification.",
    },
]


def run(conn):
    now = datetime.now(timezone.utc).isoformat()
    for case in KYC_CASES:
        existing = conn.execute(
            "SELECT id FROM kyc_clients WHERE id = ?", (case["id"],)
        ).fetchone()
        if existing:
            continue

        reviewed_at = now if case.get("reviewed_by") else None
        conn.execute(
            """INSERT INTO kyc_clients
               (id, account_type, full_name, fund_scheme, nationality, id_number,
                date_of_birth, place_of_birth, address, country_of_residence,
                source_of_funds, investment_amount, purpose_of_investment,
                risk_rating, ai_risk_summary, sanctions_result, adverse_media_result,
                accredited_investor, rm_notes, status, created_by, created_at,
                reviewed_by, reviewed_at, rejection_reason)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                case["id"],
                case["account_type"],
                case["full_name"],
                case.get("fund_scheme"),
                case.get("nationality"),
                case.get("id_number"),
                case.get("date_of_birth"),
                case.get("place_of_birth"),
                case.get("address"),
                case.get("country_of_residence"),
                case.get("source_of_funds"),
                case.get("investment_amount"),
                case.get("purpose_of_investment"),
                case.get("risk_rating"),
                case.get("ai_risk_summary"),
                case.get("sanctions_result"),
                case.get("adverse_media_result"),
                case.get("accredited_investor", 0),
                case.get("rm_notes"),
                case.get("status", "in_progress"),
                case.get("created_by"),
                now,
                case.get("reviewed_by"),
                reviewed_at,
                case.get("rejection_reason"),
            ),
        )

    conn.commit()
    print("Seed KYC: inserted demo cases successfully.")
