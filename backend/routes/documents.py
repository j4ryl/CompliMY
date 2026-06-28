import io
import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.db import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])


# ── Models ────────────────────────────────────────────────────────────────

class SaveContentBody(BaseModel):
    title: str
    doc_type: str = "policy"
    content: str


# ── Routes ────────────────────────────────────────────────────────────────

@router.get("")
def list_documents():
    conn = get_db()
    try:
        rows = conn.execute("SELECT id, title, doc_type, description, version, last_updated, updated_by FROM documents ORDER BY id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.get("/{doc_id}/content")
def get_document_content(doc_id: str):
    """Return the raw editor content for a document."""
    conn = get_db()
    try:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        doc = dict(doc)
        return {
            "document": doc,
            "content": doc.get("content") or "",
        }
    finally:
        conn.close()


@router.put("/{doc_id}/content")
def save_document_content(doc_id: str, body: SaveContentBody):
    """Save editor content directly to the document."""
    conn = get_db()
    try:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")

        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """UPDATE documents
               SET title = ?, doc_type = ?, content = ?, version = version + 1,
                   last_updated = ?, updated_by = 'editor'
               WHERE id = ?""",
            (body.title, body.doc_type, body.content, now, doc_id),
        )
        conn.commit()
        line_count = len([l for l in body.content.split("\n") if l.strip()])
        return {"status": "ok", "document_id": doc_id, "line_count": line_count}
    finally:
        conn.close()


@router.post("/{doc_id}/export")
def export_document(doc_id: str):
    """Generate and return a .docx file from the document's raw content."""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise HTTPException(status_code=500, detail="python-docx is not installed.")

    conn = get_db()
    try:
        doc_row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc_row:
            raise HTTPException(status_code=404, detail="Document not found.")
        doc_row = dict(doc_row)
    finally:
        conn.close()

    FONT_NAME = "Times New Roman"
    BLACK = RGBColor(0, 0, 0)

    def _set_font(run, size=Pt(12), bold=False):
        run.font.name = FONT_NAME
        run.font.size = size
        run.font.color.rgb = BLACK
        run.font.bold = bold

    word_doc = Document()

    # Default style
    style = word_doc.styles["Normal"]
    style.font.name = FONT_NAME
    style.font.size = Pt(12)
    style.font.color.rgb = BLACK

    # Title
    title_para = word_doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = title_para.add_run(doc_row["title"])
    _set_font(run, Pt(20), bold=True)

    # Metadata
    meta = word_doc.add_paragraph()
    r1 = meta.add_run(f"Version: {doc_row.get('version', 1)}   ")
    _set_font(r1, Pt(10))
    r2 = meta.add_run(f"Last Updated: {doc_row.get('last_updated', 'N/A')}")
    _set_font(r2, Pt(10))
    meta.paragraph_format.space_after = Pt(12)

    # Parse content lines into the Word doc
    content = doc_row.get("content") or ""
    for line in content.split("\n"):
        stripped = line.strip()
        if not stripped:
            word_doc.add_paragraph()
            continue

        # Detect heading level
        heading_level = 0
        text = stripped
        if stripped.startswith("### "):
            heading_level = 3
            text = stripped[4:]
        elif stripped.startswith("## "):
            heading_level = 2
            text = stripped[3:]
        elif stripped.startswith("# "):
            heading_level = 1
            text = stripped[2:]

        sizes = {0: Pt(12), 1: Pt(18), 2: Pt(15), 3: Pt(13)}

        p = word_doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(text)
        _set_font(run, sizes.get(heading_level, Pt(12)), bold=(heading_level > 0))

        if heading_level == 0:
            p.paragraph_format.space_after = Pt(4)
        else:
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(4)

    buffer = io.BytesIO()
    word_doc.save(buffer)
    buffer.seek(0)

    today = date.today().strftime("%Y-%m-%d")
    version = doc_row.get("version", 1)
    safe_title = doc_row["title"].replace(" ", "_").replace("/", "-")
    safe_title = safe_title.encode("ascii", "ignore").decode("ascii").strip("_- ")
    filename = f"CompliMY_{doc_id}_{safe_title}_v{version}_{today}.docx"

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{doc_id}/push-to-google-docs")
def push_to_google_docs(doc_id: str):
    """Push a document to Google Docs. Reuses existing doc if already created (source of truth).
    Adds new comments for any pending diffs."""
    from backend.services.google_docs_service import create_document_with_suggestions, add_comments_to_doc

    conn = get_db()
    try:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        doc = dict(doc)

        existing_gdoc_id = doc.get("google_doc_id")
        existing_gdoc_url = doc.get("google_doc_url")

        # Get paragraphs
        paras = conn.execute(
            """SELECT id, heading_level, text FROM document_paragraphs
               WHERE doc_id = ? AND is_deleted = 0 ORDER BY order_index""",
            (doc_id,),
        ).fetchall()
        paragraphs = [dict(p) for p in paras]

        # Get pending diffs with regulation info
        diff_rows = conn.execute(
            """SELECT d.paragraph_id, d.change_type, d.proposed_text, d.reason,
                      r.title as regulation_title, r.source as regulation_source
               FROM document_diffs d
               LEFT JOIN regulations r ON d.regulation_id = r.id
               WHERE d.doc_id = ? AND d.status = 'pending'""",
            (doc_id,),
        ).fetchall()
        diffs = [dict(d) for d in diff_rows]

        # If doc already exists in Google Docs, just add new comments
        if existing_gdoc_id:
            try:
                comments_added = add_comments_to_doc(existing_gdoc_id, paragraphs, diffs)
                return {
                    "status": "ok",
                    "document_id": doc_id,
                    "doc_id": existing_gdoc_id,
                    "doc_url": existing_gdoc_url,
                    "suggestions_added": comments_added,
                    "reused": True,
                }
            except Exception as exc:
                logger.warning("Failed to add comments to existing doc: %s. Creating new.", exc)

        # Create new Google Doc
        result = create_document_with_suggestions(
            title=f"[CompliMY Capital] {doc['title']}",
            paragraphs=paragraphs,
            diffs=diffs,
        )

        # Save the Google Doc ID for future reuse
        conn.execute(
            "UPDATE documents SET google_doc_id = ?, google_doc_url = ? WHERE id = ?",
            (result["doc_id"], result["doc_url"], doc_id),
        )
        conn.commit()

        return {
            "status": "ok",
            "document_id": doc_id,
            **result,
            "reused": False,
        }

    except Exception as exc:
        logger.error("Google Docs push failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Google Docs error: {exc}")
    finally:
        conn.close()


@router.post("/push-all-to-google-docs")
def push_all_to_google_docs():
    """Push ALL documents to Google Docs. Reuses existing docs (source of truth)."""
    from backend.services.google_docs_service import create_document_with_suggestions, add_comments_to_doc

    conn = get_db()
    try:
        docs_rows = conn.execute("SELECT * FROM documents").fetchall()
        results = []

        for doc_row in docs_rows:
            doc = dict(doc_row)
            doc_id = doc["id"]
            existing_gdoc_id = doc.get("google_doc_id")

            paras = conn.execute(
                """SELECT id, heading_level, text FROM document_paragraphs
                   WHERE doc_id = ? AND is_deleted = 0 ORDER BY order_index""",
                (doc_id,),
            ).fetchall()
            paragraphs = [dict(p) for p in paras]

            diff_rows = conn.execute(
                """SELECT d.paragraph_id, d.change_type, d.proposed_text, d.reason,
                          r.title as regulation_title, r.source as regulation_source
                   FROM document_diffs d
                   LEFT JOIN regulations r ON d.regulation_id = r.id
                   WHERE d.doc_id = ? AND d.status = 'pending'""",
                (doc_id,),
            ).fetchall()
            diffs = [dict(d) for d in diff_rows]

            try:
                if existing_gdoc_id:
                    # Reuse existing doc — just add new comments
                    comments = add_comments_to_doc(existing_gdoc_id, paragraphs, diffs)
                    results.append({
                        "document_id": doc_id,
                        "title": doc["title"],
                        "status": "ok",
                        "doc_id": existing_gdoc_id,
                        "doc_url": doc.get("google_doc_url", ""),
                        "suggestions_added": comments,
                        "reused": True,
                    })
                else:
                    # Create new doc
                    result = create_document_with_suggestions(
                        title=f"[CompliMY Capital] {doc['title']}",
                        paragraphs=paragraphs,
                        diffs=diffs,
                    )
                    conn.execute(
                        "UPDATE documents SET google_doc_id = ?, google_doc_url = ? WHERE id = ?",
                        (result["doc_id"], result["doc_url"], doc_id),
                    )
                    conn.commit()
                    results.append({
                        "document_id": doc_id,
                        "title": doc["title"],
                        "status": "ok",
                        **result,
                        "reused": False,
                    })
                logger.info("Pushed %s to Google Docs", doc_id)
            except Exception as exc:
                logger.error("Failed to push %s: %s", doc_id, exc)
                results.append({
                    "document_id": doc_id,
                    "title": doc["title"],
                    "status": "error",
                    "error": str(exc),
                })

    finally:
        conn.close()

    return {
        "status": "complete",
        "documents_pushed": len([r for r in results if r["status"] == "ok"]),
        "results": results,
    }


@router.delete("/{doc_id}")
def delete_document(doc_id: str):
    conn = get_db()
    try:
        doc = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        conn.execute("DELETE FROM document_paragraphs WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
        return {"status": "ok", "deleted": doc_id}
    finally:
        conn.close()
