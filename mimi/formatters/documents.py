"""Generate .docx teaser documents."""
import os
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


def generate_teaser(company_name: str, sector: str = "", deal_type: str = "Advisory",
                    contact: str = "", notes: str = "") -> str:
    """Generate a deal teaser .docx and return the file path."""
    doc = Document()

    # Header
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = h.add_run("BUGLEROCK CAPITAL PTE. LTD.")
    r.bold = True
    r.font.size = Pt(16)
    r.font.color.rgb = RGBColor(0, 51, 102)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = sub.add_run("CONFIDENTIAL DEAL TEASER")
    r2.bold = True
    r2.font.size = Pt(12)
    r2.font.color.rgb = RGBColor(180, 0, 0)

    doc.add_paragraph()

    # Company section
    doc.add_heading(f"Company: {company_name}", level=1)
    doc.add_paragraph(f"Sector: {sector or 'Technology / Financial Services'}")
    doc.add_paragraph(f"Deal Type: {deal_type}")
    doc.add_paragraph(f"Primary Contact: {contact or 'To be confirmed'}")

    doc.add_heading("Investment Highlights", level=2)
    highlights = [
        f"{company_name} is a high-growth company operating in the {sector or 'technology'} sector.",
        "Strong revenue trajectory with expanding margins across key business lines.",
        "Well-positioned to capitalise on favourable regulatory and market tailwinds in Southeast Asia.",
        "Experienced management team with deep domain expertise and regional network.",
    ]
    for h in highlights:
        doc.add_paragraph(h, style="List Bullet")

    doc.add_heading("Transaction Overview", level=2)
    doc.add_paragraph(
        f"CompliMY Capital Management has been mandated to advise {company_name} on a potential "
        f"{deal_type.lower()} transaction. The company is seeking strategic partners "
        "to support its next phase of growth across the APAC region."
    )

    doc.add_heading("Key Financials (Illustrative)", level=2)
    table = doc.add_table(rows=4, cols=3)
    table.style = "Light Grid Accent 1"
    headers = ["Metric", "FY2024", "FY2025E"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    data = [
        ("Revenue (USD mn)", "45.2", "62.8"),
        ("EBITDA (USD mn)", "12.1", "18.5"),
        ("Net Profit (USD mn)", "8.3", "13.2"),
    ]
    for i, (m, a, b) in enumerate(data):
        table.rows[i + 1].cells[0].text = m
        table.rows[i + 1].cells[1].text = a
        table.rows[i + 1].cells[2].text = b

    if notes:
        doc.add_heading("Additional Notes", level=2)
        doc.add_paragraph(notes)

    # Footer
    doc.add_paragraph()
    footer = doc.add_paragraph()
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run("CONFIDENTIAL - For intended recipient only")
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor(128, 128, 128)

    safe_name = company_name.replace(" ", "_").replace("/", "-")
    path = f"/tmp/{safe_name}_Teaser.docx"
    doc.save(path)
    return path
