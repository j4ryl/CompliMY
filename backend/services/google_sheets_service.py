"""Google Sheets sync — keeps the investor list spreadsheet in sync with KYC data."""
import json
import logging
import os

logger = logging.getLogger(__name__)

SHEET_ID = "1rXT46wxEhB3VDiQwZadqrzVMxUb_aQQdnhjMBQtcd_I"

HEADERS = [
    "KYC ID", "Full Name", "Nationality", "Company", "Investment Amount (MYR)",
    "Risk Rating", "KYC Status", "Screening Status", "PEP", "Sanctions",
    "Created Date", "Reviewed By"
]


def sync_kyc_to_sheets():
    """Sync all KYC clients to Google Sheets — called after any KYC status change."""
    try:
        from backend.services.google_docs_service import _get_credentials
        from googleapiclient.discovery import build
        from backend.db import get_db

        creds = _get_credentials()
        sheets = build("sheets", "v4", credentials=creds)

        conn = get_db()
        clients = conn.execute("SELECT * FROM kyc_clients ORDER BY created_at DESC").fetchall()
        conn.close()

        approved, submitted, incoming, rejected = [], [], [], []

        for c in [dict(c) for c in clients]:
            row = [
                c.get("id", ""),
                c.get("full_name", ""),
                c.get("nationality", "") or "",
                "",
                str(c.get("investment_amount", "")) if c.get("investment_amount") else "",
                c.get("risk_rating", "") or "",
                c.get("status", ""),
                "", "", "",
                str(c.get("created_at", ""))[:10] if c.get("created_at") else "",
                c.get("reviewed_by", "") or "",
            ]

            if c.get("sanctions_result"):
                try:
                    rt = json.loads(c["sanctions_result"]) if isinstance(c["sanctions_result"], str) else c["sanctions_result"]
                    sr = rt.get("screening_result", {})
                    row[7] = sr.get("status", "")
                    row[8] = "YES" if sr.get("pep_hit") else "No"
                    row[9] = "YES" if sr.get("sanctions_hit") else "No"
                except Exception:
                    pass

            status = c.get("status", "")
            if status == "approved":
                approved.append(row)
            elif status == "rejected":
                rejected.append(row)
            elif status == "submitted":
                submitted.append(row)
            else:
                incoming.append(row)

        # Clear and rewrite each tab
        for tab, data in [
            ("Approved Investors", approved),
            ("Submitted to Compliance", submitted),
            ("Incoming (RM Only)", incoming),
            ("Rejected", rejected),
        ]:
            try:
                # Clear existing data (keep headers)
                sheets.spreadsheets().values().clear(
                    spreadsheetId=SHEET_ID,
                    range=f"'{tab}'!A2:L500",
                ).execute()

                if data:
                    sheets.spreadsheets().values().update(
                        spreadsheetId=SHEET_ID,
                        range=f"'{tab}'!A2:L{len(data) + 1}",
                        valueInputOption="RAW",
                        body={"values": data},
                    ).execute()
            except Exception as exc:
                logger.warning("Sheet sync failed for tab %s: %s", tab, exc)

        logger.info("Google Sheets synced: %d approved, %d submitted, %d incoming, %d rejected",
                     len(approved), len(submitted), len(incoming), len(rejected))

    except Exception as exc:
        logger.warning("Google Sheets sync failed: %s", exc)
