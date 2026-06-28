"""
Zoho CRM integration service.
Fetches entity/contact data via Zoho OAuth2.
"""
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

ZOHO_TOKEN_URL = "https://accounts.zoho.com/oauth/v2/token"
ZOHO_API_BASE = "https://www.zohoapis.com/crm/v3"


def _get_credentials() -> Optional[Dict[str, str]]:
    client_id = os.getenv("ZOHO_CLIENT_ID")
    client_secret = os.getenv("ZOHO_CLIENT_SECRET")
    refresh_token = os.getenv("ZOHO_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        return None

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
    }


def _refresh_access_token(creds: Dict[str, str]) -> Optional[str]:
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                ZOHO_TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "client_id": creds["client_id"],
                    "client_secret": creds["client_secret"],
                    "refresh_token": creds["refresh_token"],
                },
            )
            data = resp.json()
            return data.get("access_token")
    except Exception as exc:
        logger.error("Failed to refresh Zoho token: %s", exc)
        return None


def get_entities() -> Dict[str, Any]:
    """
    Fetch entities (Accounts / Contacts) from Zoho CRM.
    Returns mock data if Zoho is not configured.
    """
    creds = _get_credentials()
    if not creds:
        return {
            "configured": False,
            "message": "Zoho CRM credentials not configured. Set ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET, and ZOHO_REFRESH_TOKEN.",
            "entities": [],
        }

    access_token = _refresh_access_token(creds)
    if not access_token:
        return {
            "configured": True,
            "message": "Failed to obtain Zoho access token.",
            "entities": [],
        }

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                f"{ZOHO_API_BASE}/Accounts",
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                params={"fields": "Account_Name,Phone,Website,Industry,Type", "per_page": 50},
            )
            data = resp.json()
            return {
                "configured": True,
                "entities": data.get("data", []),
                "info": data.get("info", {}),
            }
    except Exception as exc:
        logger.error("Zoho API error: %s", exc)
        return {
            "configured": True,
            "message": f"Zoho API error: {exc}",
            "entities": [],
        }


def get_contacts() -> Dict[str, Any]:
    """
    Fetch Contacts from Zoho CRM with KYC-relevant fields.
    Returns configured=False if credentials are missing.
    """
    creds = _get_credentials()
    if not creds:
        return {
            "configured": False,
            "message": "Zoho CRM credentials not configured.",
            "contacts": [],
        }

    access_token = _refresh_access_token(creds)
    if not access_token:
        return {
            "configured": True,
            "message": "Failed to obtain Zoho access token.",
            "contacts": [],
        }

    try:
        # Fetch all KYC-relevant fields from Zoho Contacts
        zoho_fields = ",".join([
            "First_Name", "Last_Name", "Full_Name", "Email", "Phone", "Mobile",
            "Mailing_Street", "Mailing_City", "Mailing_State", "Mailing_Zip", "Mailing_Country",
            "Date_of_Birth", "Title", "Department", "Description",
            "Account_Name",
        ])

        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                f"{ZOHO_API_BASE}/Contacts",
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                params={"fields": zoho_fields, "per_page": 100},
            )
            data = resp.json()
            logger.info("Zoho Contacts response status=%s", resp.status_code)

            if "code" in data and data["code"] != "SUCCESS":
                return {
                    "configured": True,
                    "message": f"Zoho error: {data.get('code')} — {data.get('message', '')}",
                    "contacts": [],
                }

            raw = data.get("data", [])
            contacts = []
            for c in raw:
                full_name = c.get("Full_Name") or (
                    f"{c.get('First_Name', '')} {c.get('Last_Name', '')}".strip()
                )
                # Build full address
                addr_parts = [
                    c.get("Mailing_Street", ""),
                    c.get("Mailing_City", ""),
                    c.get("Mailing_State", ""),
                    c.get("Mailing_Zip", ""),
                    c.get("Mailing_Country", ""),
                ]
                address = ", ".join(p for p in addr_parts if p)

                # Account/company name
                account = c.get("Account_Name")
                account_name = account.get("name", "") if isinstance(account, dict) else str(account or "")

                contacts.append({
                    "id": c.get("id"),
                    "full_name": full_name,
                    "email": c.get("Email"),
                    "phone": c.get("Phone") or c.get("Mobile"),
                    "country_of_residence": c.get("Mailing_Country"),
                    "date_of_birth": c.get("Date_of_Birth"),
                    "nationality": c.get("Mailing_Country"),  # Use country as nationality fallback
                    "address": address,
                    "account_name": account_name,
                    "title": c.get("Title"),
                    "description": c.get("Description"),
                })
            return {
                "configured": True,
                "contacts": contacts,
            }
    except Exception as exc:
        logger.error("Zoho Contacts API error: %s", exc)
        return {
            "configured": True,
            "message": f"Zoho API error: {exc}",
            "contacts": [],
        }
