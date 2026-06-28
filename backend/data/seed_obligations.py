"""
Seed Malaysia POC obligations for a CMSL fund management company.
Dates are illustrative for NexHack demo data, not legal filing advice.
"""
from datetime import datetime, date, timezone

TODAY = date(2026, 6, 27)


def _status(deadline_str: str) -> str:
    """Return 'overdue' if deadline < today, else 'pending'."""
    try:
        d = date.fromisoformat(deadline_str)
        return "overdue" if d < TODAY else "pending"
    except ValueError:
        return "pending"


OBLIGATIONS = [
    {
        "id": "OBL-001",
        "title": "SC Malaysia annual compliance review",
        "type": "filing",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-07-31",
        "owner": "Compliance Officer",
        "form_reference": "SC Malaysia CMSL compliance review pack",
        "notes": "Prepare board-approved annual compliance review and evidence pack for CMSL obligations.",
        "priority": 5,
    },
    {
        "id": "OBL-002",
        "title": "Audited financial statements and directors' report",
        "type": "filing",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-08-31",
        "owner": "CFO",
        "form_reference": "SSM / Companies Act filing",
        "notes": "Submit audited financial statements through the corporate filing process after board approval.",
        "priority": 5,
    },
    {
        "id": "OBL-003",
        "title": "AML/CFT enterprise risk assessment refresh",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-09-30",
        "owner": "Compliance Officer",
        "form_reference": "BNM AML/CFT risk assessment",
        "notes": "Refresh client, product, geography, channel and transaction risk scoring. Present to senior management.",
        "priority": 5,
    },
    {
        "id": "OBL-004",
        "title": "Targeted financial sanctions screening attestations",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "monthly",
        "next_deadline": "2026-07-05",
        "owner": "Compliance Analyst",
        "form_reference": "Sanctions screening control",
        "notes": "Evidence that clients, beneficial owners, directors and connected parties were screened against updated sanctions lists.",
        "priority": 5,
    },
    {
        "id": "OBL-005",
        "title": "High-risk client annual KYC review",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-07-15",
        "owner": "KYC Team",
        "form_reference": "EDD review",
        "notes": "Complete annual review of PEP, high-risk geography, complex structure and adverse-media clients.",
        "priority": 5,
    },
    {
        "id": "OBL-006",
        "title": "Suspicious transaction reporting decision log review",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "monthly",
        "next_deadline": "2026-07-10",
        "owner": "Compliance Officer",
        "form_reference": "BNM FIED STR decision log",
        "notes": "Review suspicious activity escalations and document STR / no-STR rationale.",
        "priority": 4,
    },
    {
        "id": "OBL-007",
        "title": "Personal account dealing declarations Q2",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "quarterly",
        "next_deadline": "2026-07-14",
        "owner": "All Licensed Representatives",
        "form_reference": "PAD declaration",
        "notes": "Collect quarterly personal account dealing declarations and exception approvals.",
        "priority": 4,
    },
    {
        "id": "OBL-008",
        "title": "Fit and proper annual declarations",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-12-31",
        "owner": "HR / Compliance Officer",
        "form_reference": "Fit and proper declaration",
        "notes": "Collect annual declarations from directors, responsible persons, licensed representatives and control function holders.",
        "priority": 4,
    },
    {
        "id": "OBL-009",
        "title": "Conflict of interest disclosures",
        "type": "internal",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-12-31",
        "owner": "All Staff",
        "form_reference": "COI disclosure",
        "notes": "Annual declaration plus ad hoc updates for new conflicts.",
        "priority": 4,
    },
    {
        "id": "OBL-010",
        "title": "PDPA personal data notice and retention review",
        "type": "audit",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-10-31",
        "owner": "Data Protection Lead",
        "form_reference": "PDPA controls review",
        "notes": "Review privacy notices, consent basis, retention, access controls and cross-border transfer safeguards.",
        "priority": 4,
    },
    {
        "id": "OBL-011",
        "title": "Business continuity plan tabletop test",
        "type": "audit",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-11-30",
        "owner": "Risk Officer",
        "form_reference": "BCP test report",
        "notes": "Run cyber outage and market disruption scenario, capture gaps and remediation owners.",
        "priority": 3,
    },
    {
        "id": "OBL-012",
        "title": "Outsourcing and vendor due diligence refresh",
        "type": "audit",
        "jurisdiction": "MYS",
        "frequency": "annual",
        "next_deadline": "2026-09-15",
        "owner": "Operations / Compliance",
        "form_reference": "Vendor risk register",
        "notes": "Refresh risk rating and due diligence evidence for cloud, KYC, fund admin and IT vendors.",
        "priority": 3,
    },
    {
        "id": "OBL-013",
        "title": "Board compliance dashboard",
        "type": "report",
        "jurisdiction": "MYS",
        "frequency": "quarterly",
        "next_deadline": "2026-07-20",
        "owner": "Compliance Officer",
        "form_reference": "Board pack",
        "notes": "Summarise obligations, regulatory updates, incidents, KYC risk, complaints and open remediation.",
        "priority": 4,
    },
]


def run(conn):
    """Insert seed obligations if they do not already exist."""
    now = datetime.now(timezone.utc).isoformat()

    for ob in OBLIGATIONS:
        existing = conn.execute(
            "SELECT id FROM obligations WHERE id = ?", (ob["id"],)
        ).fetchone()

        if not existing:
            status = _status(ob["next_deadline"])
            conn.execute(
                """INSERT INTO obligations
                   (id, title, type, jurisdiction, frequency, next_deadline, owner,
                    status, form_reference, notes, priority, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ob["id"],
                    ob["title"],
                    ob["type"],
                    ob["jurisdiction"],
                    ob["frequency"],
                    ob["next_deadline"],
                    ob.get("owner"),
                    status,
                    ob.get("form_reference"),
                    ob.get("notes"),
                    ob.get("priority", 5),
                    now,
                ),
            )

    conn.commit()
    print("Seed obligations: inserted successfully.")
