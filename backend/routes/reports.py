import io
import logging
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.db import get_db
from backend.models import MonthlyReportRequest
from backend.services.zoho_service import get_entities

logger = logging.getLogger(__name__)

router = APIRouter(tags=["reports"])


@router.post("/reports/monthly")
def generate_monthly_report(body: MonthlyReportRequest):
    """Generate a monthly compliance DOCX report."""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise HTTPException(status_code=500, detail="python-docx is not installed.")

    try:
        year_str, month_str = body.month.split("-")
        year = int(year_str)
        month = int(month_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="month must be in YYYY-MM format.")

    import calendar
    month_name = calendar.month_name[month]

    conn = get_db()
    try:
        # Fetch obligations for the month
        obligations = conn.execute(
            """SELECT * FROM obligations
               WHERE strftime('%Y-%m', next_deadline) = ?
               ORDER BY next_deadline""",
            (body.month,),
        ).fetchall()
        obligations = [dict(r) for r in obligations]

        # Regulations received this month
        regulations = conn.execute(
            """SELECT * FROM regulations
               WHERE strftime('%Y-%m', scraped_at) = ?
               ORDER BY scraped_at DESC""",
            (body.month,),
        ).fetchall()
        regulations = [dict(r) for r in regulations]

        # High/medium impact regulations
        high_impact_regs = [r for r in regulations if r.get("impact_level") in ("high", "medium")]

        # KYC clients created this month
        kyc_clients = conn.execute(
            """SELECT * FROM kyc_clients
               WHERE strftime('%Y-%m', created_at) = ?
               ORDER BY created_at""",
            (body.month,),
        ).fetchall()
        kyc_clients = [dict(r) for r in kyc_clients]

        # Compliance score
        all_obs = conn.execute(
            "SELECT status FROM obligations WHERE priority != 9"
        ).fetchall()
        total = len(all_obs)
        compliant_count = sum(1 for r in all_obs if r["status"] == "compliant")
        score = round(compliant_count / total * 100, 1) if total > 0 else 100.0

        # Audit log for the month
        audit_entries = conn.execute(
            """SELECT * FROM audit_log
               WHERE strftime('%Y-%m', ts) = ?
               ORDER BY ts DESC LIMIT 50""",
            (body.month,),
        ).fetchall()
        audit_entries = [dict(r) for r in audit_entries]

    finally:
        conn.close()

    # Build the Word document
    word_doc = Document()

    # Title
    title = word_doc.add_heading(
        f"CompliMY Capital Management Sdn. Bhd. - Monthly Compliance Report", level=0
    )
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    subtitle = word_doc.add_heading(f"{month_name} {year}", level=1)
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    meta = word_doc.add_paragraph(f"Generated: {date.today().strftime('%d %B %Y')}")
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    word_doc.add_paragraph()

    # Executive summary
    word_doc.add_heading("1. Executive Summary", level=1)
    word_doc.add_paragraph(
        f"This report covers compliance activities for {month_name} {year}. "
        f"Overall compliance score: {score}%."
    )
    word_doc.add_paragraph(
        f"Obligations due this month: {len(obligations)}. "
        f"Regulatory updates received: {len(regulations)}. "
        f"High/medium impact regulations: {len(high_impact_regs)}. "
        f"New KYC cases: {len(kyc_clients)}."
    )

    # Obligations
    word_doc.add_heading("2. Obligations", level=1)
    if obligations:
        table = word_doc.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        hdr[0].text = "Title"
        hdr[1].text = "Jurisdiction"
        hdr[2].text = "Deadline"
        hdr[3].text = "Status"
        hdr[4].text = "Owner"
        for ob in obligations:
            row = table.add_row().cells
            row[0].text = ob.get("title", "")[:60]
            row[1].text = ob.get("jurisdiction", "")
            row[2].text = ob.get("next_deadline", "")
            row[3].text = ob.get("status", "")
            row[4].text = ob.get("owner", "")
    else:
        word_doc.add_paragraph("No obligations due this month.")

    # Regulatory updates
    word_doc.add_heading("3. Regulatory Updates", level=1)
    if regulations:
        for reg in regulations[:20]:
            para = word_doc.add_paragraph()
            para.add_run(f"{reg.get('source')} — {reg.get('title', '')[:80]}").bold = True
            word_doc.add_paragraph(
                f"Impact: {reg.get('impact_level', 'pending')} | "
                f"Date: {reg.get('scraped_at', '')[:10]}"
            )
            if reg.get("impact_summary"):
                word_doc.add_paragraph(reg["impact_summary"][:300])
            word_doc.add_paragraph()
    else:
        word_doc.add_paragraph("No regulatory updates this month.")

    # KYC
    word_doc.add_heading("4. KYC Cases", level=1)
    if kyc_clients:
        table = word_doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        hdr[0].text = "Client ID"
        hdr[1].text = "Type"
        hdr[2].text = "Risk Rating"
        hdr[3].text = "Status"
        for client in kyc_clients:
            row = table.add_row().cells
            row[0].text = client.get("id", "")
            row[1].text = client.get("account_type", "")
            row[2].text = client.get("risk_rating", "pending")
            row[3].text = client.get("status", "")
    else:
        word_doc.add_paragraph("No new KYC cases this month.")

    # Audit trail
    word_doc.add_heading("5. Audit Trail (50 most recent)", level=1)
    if audit_entries:
        table = word_doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        hdr[0].text = "Timestamp"
        hdr[1].text = "Entity"
        hdr[2].text = "Action"
        hdr[3].text = "Actor"
        for entry in audit_entries[:50]:
            row = table.add_row().cells
            row[0].text = (entry.get("ts") or "")[:19]
            row[1].text = f"{entry.get('entity_type', '')} {entry.get('entity_id', '')}"
            row[2].text = entry.get("action", "")
            row[3].text = entry.get("actor", "")
    else:
        word_doc.add_paragraph("No audit events this month.")

    # Compliance score
    word_doc.add_heading("6. Compliance Score", level=1)
    word_doc.add_paragraph(
        f"Overall score: {score}% ({compliant_count}/{total} obligations compliant)."
    )

    word_doc.add_paragraph()
    word_doc.add_paragraph(
        "This report is generated by CompliMY. "
        "For queries contact the Compliance team."
    )

    # Save to buffer
    buffer = io.BytesIO()
    word_doc.save(buffer)
    buffer.seek(0)

    filename = f"CompliMY_Compliance_Report_{body.month}.docx"

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/zoho/entities")
def zoho_entities():
    """Fetch entity data from Zoho CRM."""
    return get_entities()
