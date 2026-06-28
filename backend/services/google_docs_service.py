"""
Google Docs integration — push documents with suggested edits and comments.

Prefer a service account via GOOGLE_APPLICATION_CREDENTIALS for server-side
exports. A legacy OAuth token file is still supported as fallback.
"""
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

TOKEN_PATH = os.path.join(os.path.dirname(__file__), "..", "google-token.json")
DEFAULT_FOLDER_ID = "1Q6ctnllO-9UWJJ5IFmAP1OuTFIwkCAHN"
SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]


def _get_credentials() -> Credentials:
    """Load Google credentials from a service-account JSON or OAuth token."""
    service_account_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if service_account_path:
        if not os.path.isabs(service_account_path):
            service_account_path = os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..", service_account_path)
            )
        if not os.path.exists(service_account_path):
            raise RuntimeError(
                f"GOOGLE_APPLICATION_CREDENTIALS points to missing file: {service_account_path}"
            )
        return service_account.Credentials.from_service_account_file(
            service_account_path,
            scopes=SCOPES,
        )

    if not os.path.exists(TOKEN_PATH):
        raise RuntimeError(
            "Google Docs not authorized. Set GOOGLE_APPLICATION_CREDENTIALS=backend/google-sa.json "
            "or provide backend/google-token.json."
        )
    with open(TOKEN_PATH) as f:
        token_data = json.load(f)

    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=token_data.get("client_id"),
        client_secret=token_data.get("client_secret"),
        scopes=token_data.get("scopes"),
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        # Save refreshed token
        token_data["token"] = creds.token
        with open(TOKEN_PATH, "w") as f:
            json.dump(token_data, f)
    return creds


def _get_docs_service():
    return build("docs", "v1", credentials=_get_credentials())


def _get_drive_service():
    return build("drive", "v3", credentials=_get_credentials())


def _target_folder_id() -> str:
    value = (os.getenv("GOOGLE_DRIVE_FOLDER_ID") or DEFAULT_FOLDER_ID).strip()
    match = re.search(r"/folders/([A-Za-z0-9_-]+)", value)
    if match:
        return match.group(1)
    return value


def create_document_with_suggestions(
    title: str,
    paragraphs: List[Dict[str, Any]],
    diffs: List[Dict[str, Any]],
    share_with_email: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a Google Doc with the document content, then add suggested edits
    for each diff with comments citing the regulation.

    Args:
        title: Document title
        paragraphs: List of {id, heading_level, text} from the document
        diffs: List of {paragraph_id, change_type, proposed_text, reason, regulation_title}
        share_with_email: Optional email to share the doc with (editor access)

    Returns: {doc_id, doc_url, suggestions_added}
    """
    docs = _get_docs_service()
    drive = _get_drive_service()
    folder_id = _target_folder_id()

    # Step 1: Create the Google Doc directly in the shared folder. Service
    # accounts may not have a normal visible My Drive, so creating then moving
    # can fail even when the target folder is shared correctly.
    try:
        file_meta = {
            "name": title,
            "mimeType": "application/vnd.google-apps.document",
            "parents": [folder_id],
        }
        file_obj = drive.files().create(
            body=file_meta,
            fields="id,webViewLink",
            supportsAllDrives=True,
        ).execute()
        doc_id = file_obj["id"]
        logger.info("Created Google Doc in folder %s: %s (%s)", folder_id, title, doc_id)
    except Exception as exc:
        detail = str(exc)
        if hasattr(exc, "content"):
            try:
                detail = exc.content.decode("utf-8", "ignore")
            except Exception:
                detail = str(exc)
        raise RuntimeError(
            f"Failed to create Google Doc in folder {folder_id}. "
            "Confirm the folder ID is correct, Drive API is enabled, and the folder is shared "
            f"with the service account as Editor. Google error: {detail[:800]}"
        ) from exc

    # Build a lookup of diffs by paragraph_id
    diffs_by_para = {}
    for diff in diffs:
        pid = diff.get("paragraph_id", "")
        if pid:
            diffs_by_para.setdefault(pid, []).append(diff)

    # Step 2: Insert document content with inline suggested edits
    requests = []
    content_lines = []
    for para in paragraphs:
        hl = para.get("heading_level", 0)
        text = para.get("text", "")
        pid = para.get("id", "")
        if hl and hl > 0:
            content_lines.append({"text": text, "heading": True, "para_id": pid})
        elif text.strip():
            content_lines.append({"text": text, "heading": False, "para_id": pid})
        # Insert inline edits right after the affected paragraph
        if pid in diffs_by_para:
            for diff in diffs_by_para[pid]:
                reg_title = diff.get("regulation_title", "Regulation")
                reason = diff.get("reason", "")
                proposed = diff.get("proposed_text", "")
                if proposed:
                    content_lines.append({
                        "text": f"[{reg_title}]",
                        "heading": False,
                        "para_id": f"{pid}_citation",
                        "style": "citation",
                    })
                    if reason:
                        content_lines.append({
                            "text": reason,
                            "heading": False,
                            "para_id": f"{pid}_reason",
                            "style": "reason",
                        })
                    content_lines.append({
                        "text": f"PROPOSED: {proposed}",
                        "heading": False,
                        "para_id": f"{pid}_proposed",
                        "style": "proposed",
                    })

    # Color definitions
    suggestions_added = 0
    BLUE = {"color": {"rgbColor": {"red": 0.15, "green": 0.35, "blue": 0.85}}}
    RED = {"color": {"rgbColor": {"red": 0.85, "green": 0.15, "blue": 0.15}}}
    GREY = {"color": {"rgbColor": {"red": 0.5, "green": 0.5, "blue": 0.5}}}

    # Insert all content at index 1 (after the implicit empty paragraph)
    insert_idx = 1
    para_locations = {}

    for line in content_lines:
        text = line["text"] + "\n"
        style = line.get("style")

        requests.append({
            "insertText": {
                "location": {"index": insert_idx},
                "text": text,
            }
        })
        para_locations[line["para_id"]] = {
            "start": insert_idx,
            "end": insert_idx + len(text),
        }

        if line["heading"]:
            requests.append({
                "updateParagraphStyle": {
                    "range": {"startIndex": insert_idx, "endIndex": insert_idx + len(text)},
                    "paragraphStyle": {"namedStyleType": "HEADING_2"},
                    "fields": "namedStyleType",
                }
            })
        elif style == "citation":
            requests.append({
                "updateTextStyle": {
                    "range": {"startIndex": insert_idx, "endIndex": insert_idx + len(text)},
                    "textStyle": {"foregroundColor": BLUE, "bold": True, "fontSize": {"magnitude": 9, "unit": "PT"}},
                    "fields": "foregroundColor,bold,fontSize",
                }
            })
        elif style == "reason":
            requests.append({
                "updateTextStyle": {
                    "range": {"startIndex": insert_idx, "endIndex": insert_idx + len(text)},
                    "textStyle": {"foregroundColor": GREY, "italic": True, "fontSize": {"magnitude": 8, "unit": "PT"}},
                    "fields": "foregroundColor,italic,fontSize",
                }
            })
        elif style == "proposed":
            requests.append({
                "updateTextStyle": {
                    "range": {"startIndex": insert_idx, "endIndex": insert_idx + len(text)},
                    "textStyle": {"foregroundColor": RED, "italic": True, "fontSize": {"magnitude": 10, "unit": "PT"}},
                    "fields": "foregroundColor,italic,fontSize",
                }
            })
            suggestions_added += 1

        insert_idx += len(text)

    if requests:
        docs.documents().batchUpdate(
            documentId=doc_id,
            body={"requests": requests},
        ).execute()
        logger.info("Inserted %d items into Google Doc (%d inline edits)", len(content_lines), suggestions_added)

    # Step 3: Share the document
    if share_with_email:
        try:
            drive.permissions().create(
                fileId=doc_id,
                body={
                    "type": "user",
                    "role": "writer",
                    "emailAddress": share_with_email,
                },
                sendNotificationEmail=False,
            ).execute()
            logger.info("Shared doc with: %s", share_with_email)
        except Exception as exc:
            logger.warning("Failed to share doc: %s", exc)

    # Make doc accessible via link
    try:
        drive.permissions().create(
            fileId=doc_id,
            body={
                "type": "anyone",
                "role": "commenter",
            },
        ).execute()
    except Exception as exc:
        logger.warning("Failed to set link sharing: %s", exc)

    doc_url = f"https://docs.google.com/document/d/{doc_id}/edit"

    return {
        "doc_id": doc_id,
        "doc_url": doc_url,
        "suggestions_added": suggestions_added,
        "paragraphs_added": len(content_lines),
    }


def _get_para_text(paragraphs: List[Dict], para_id: str) -> str:
    """Get the original text for a paragraph ID."""
    for p in paragraphs:
        if p.get("id") == para_id:
            return p.get("text", "")
    return ""


def add_comments_to_doc(
    doc_id: str,
    paragraphs: List[Dict[str, Any]],
    diffs: List[Dict[str, Any]],
) -> int:
    """Add comments for new diffs to an existing Google Doc."""
    drive = _get_drive_service()
    comments_added = 0

    for diff in diffs:
        para_id = diff.get("paragraph_id", "")
        proposed_text = diff.get("proposed_text", "")
        reason = diff.get("reason", "")
        reg_title = diff.get("regulation_title", "")
        reg_source = diff.get("regulation_source", "")

        original_text = _get_para_text(paragraphs, para_id)
        if not original_text:
            continue

        try:
            comment_parts = []
            if reg_title:
                comment_parts.append(f"REGULATION: {reg_title}")
            if reg_source:
                comment_parts.append(f"Source: {reg_source}")
            if reason:
                comment_parts.append(f"\nReason: {reason}")
            if proposed_text:
                comment_parts.append(f"\n--- PROPOSED REPLACEMENT ---\n{proposed_text[:1500]}")

            drive.comments().create(
                fileId=doc_id,
                body={
                    "content": "\n".join(comment_parts),
                    "quotedFileContent": {
                        "mimeType": "text/plain",
                        "value": original_text[:200],
                    },
                },
                fields="id",
            ).execute()
            comments_added += 1
        except Exception as exc:
            logger.warning("Failed to add comment: %s", exc)

    return comments_added


def get_document_suggestions_status(doc_id: str) -> Dict[str, Any]:
    """Check the status of suggestions in a Google Doc."""
    docs = _get_docs_service()

    doc = docs.documents().get(documentId=doc_id).execute()

    # Count suggested changes
    suggested_inserts = 0
    suggested_deletes = 0
    accepted = 0

    body = doc.get("body", {})
    content = body.get("content", [])

    for element in content:
        para = element.get("paragraph", {})
        for elem in para.get("elements", []):
            if elem.get("textRun", {}).get("suggestedInsertionIds"):
                suggested_inserts += 1
            if elem.get("textRun", {}).get("suggestedDeletionIds"):
                suggested_deletes += 1

    return {
        "doc_id": doc_id,
        "pending_suggestions": suggested_inserts + suggested_deletes,
        "suggested_inserts": suggested_inserts,
        "suggested_deletes": suggested_deletes,
    }
