"""
Demo sanctions screening service.
Production deployments can integrate Regtank, World-Check, Dow Jones or Tookitaki.
This POC uses OpenSanctions for sanctions, PEP and watchlist screening.
"""
import logging
import os
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)

OPENSANCTIONS_API_BASE = "https://api.opensanctions.org"


def _build_entity_payload(
    full_name: str,
    id_number: Optional[str] = None,
    date_of_birth: Optional[str] = None,
    nationality: Optional[str] = None,
) -> Dict[str, Any]:
    entity_payload: Dict[str, Any] = {
        "schema": "Person",
        "properties": {
            "name": [full_name],
        },
    }

    if date_of_birth:
        entity_payload["properties"]["birthDate"] = [str(date_of_birth)]

    if nationality:
        entity_payload["properties"]["nationality"] = [nationality]

    if id_number:
        entity_payload["properties"]["idNumber"] = [id_number]

    return entity_payload


def _post_match(client: httpx.Client, api_key: str, entity_payload: Dict[str, Any]) -> Dict[str, Any]:
    headers = {
        "Authorization": f"ApiKey {api_key}",
        "Content-Type": "application/json",
    }

    resp = client.post(
        f"{OPENSANCTIONS_API_BASE}/match/default",
        json={"queries": {"q1": entity_payload}},
        headers=headers,
    )
    resp.raise_for_status()
    return resp.json()


def _result_count(data: Dict[str, Any]) -> int:
    return len(data.get("responses", {}).get("q1", {}).get("results", []))


def sanctions_check(
    full_name: str,
    id_number: Optional[str] = None,
    date_of_birth: Optional[str] = None,
    nationality: Optional[str] = None,
) -> Dict[str, Any]:
    """
    OpenSanctions sanctions and PEP screening via API.
    Falls back to mock if OpenSanctions is not configured.

    Uses: POST /match/default
    """
    api_key = os.getenv("OPENSANCTIONS_API_KEY")
    if not api_key:
        logger.warning("OpenSanctions not configured — returning mock result.")
        return _opensanctions_mock_result(full_name, id_number, date_of_birth, nationality)

    # First use all supplied identity fields. If that returns no candidates,
    # retry name-only so a bad DOB/nationality does not hide a known adverse hit.
    entity_payload = _build_entity_payload(full_name, id_number, date_of_birth, nationality)

    try:
        with httpx.Client(timeout=30.0) as client:
            data = _post_match(client, api_key, entity_payload)

            used_broad_retry = False
            if _result_count(data) == 0 and (id_number or date_of_birth or nationality):
                logger.info(
                    "OpenSanctions strict query returned no results for %s; retrying name-only.",
                    full_name,
                )
                data = _post_match(client, api_key, _build_entity_payload(full_name))
                used_broad_retry = True

            logger.info("OpenSanctions screening complete for: %s", full_name)

        # Parse OpenSanctions response
        result = _parse_opensanctions_response(full_name, id_number, date_of_birth, nationality, data)
        result["broad_retry_used"] = used_broad_retry
        if used_broad_retry:
            result["screening_result"]["summary"] += (
                " Strict identity fields returned no candidates, so Mimi retried name-only."
            )
        return result

    except httpx.HTTPStatusError as exc:
        logger.error("OpenSanctions API error %s: %s", exc.response.status_code, exc.response.text[:500])
        return {
            "configured": True,
            "subject": full_name,
            "error": f"OpenSanctions API error: {exc.response.status_code}",
            "screening_result": {
                "sanctions_hit": False,
                "pep_hit": False,
                "adverse_media_hit": False,
                "risk_score": 0,
                "matches": [],
                "screened_lists": ["OpenSanctions"],
                "status": "error",
                "summary": f"OpenSanctions API returned error {exc.response.status_code}. Manual review required.",
            },
        }
    except Exception as exc:
        logger.error("OpenSanctions connection error: %s", exc)
        return _opensanctions_mock_result(full_name, id_number, date_of_birth, nationality, error=str(exc))


def _parse_opensanctions_response(
    full_name: str,
    id_number: Optional[str],
    date_of_birth: Optional[str],
    nationality: Optional[str],
    data: Dict[str, Any],
) -> Dict[str, Any]:
    """Parse OpenSanctions API response into our standard screening result format."""

    # OpenSanctions returns: {"responses": {"q1": {"results": [...], "query": {...}}}}
    query_results = data.get("responses", {}).get("q1", {})
    results = query_results.get("results", [])

    # Analyze results for hits. Company names with common suffixes such as
    # "Capital Sdn Bhd" produce many weak candidates, so only actionable flags
    # should drive the hit status. We still keep lower-score candidates visible
    # for demo review as "closest candidate".
    sanctions_hit = False
    pep_hit = False
    adverse_media_hit = False
    matches = []
    actionable_match_count = 0

    for result in results:
        score = result.get("score", 0.0)
        match_data = result.get("entity") or result.get("target") or {}
        if not isinstance(match_data, dict):
            match_data = result.get("match", {})
        if not isinstance(match_data, dict):
            match_data = {}
        properties = match_data.get("properties") or result.get("properties", {})
        if not isinstance(properties, dict):
            properties = {}

        # Score >= 0.7 is worth showing as a candidate, but only >= 0.85 is an
        # actionable match. This avoids false positives for generic corporate
        # name overlap while preserving strong person/entity hits.
        if score >= 0.7:
            is_actionable = score >= 0.85
            datasets = match_data.get("datasets", [])
            if not datasets:
                datasets = result.get("datasets", [])
            topics = properties.get("topics", []) or result.get("topics", [])
            name_values = properties.get("name", []) or result.get("name", []) or ["Unknown"]
            display_name = result.get("caption")
            if not display_name:
                display_name = name_values[0] if isinstance(name_values, list) and name_values else str(name_values)
            country_values = properties.get("country", []) or result.get("countries", [])

            if is_actionable:
                actionable_match_count += 1

            # Check for sanctions
            if is_actionable and any("sanction" in str(d).lower() for d in datasets):
                sanctions_hit = True

            # Check for PEP
            if is_actionable and any("pep" in str(t).lower() or "politics" in str(t).lower() for t in topics):
                pep_hit = True

            # Check for OpenSanctions crime/watchlist topics. This is not the
            # same as web-search adverse media, and weak fuzzy candidates should
            # not be elevated to an adverse-media hit.
            if is_actionable and any("crime" in str(t).lower() or "fraud" in str(t).lower() for t in topics):
                adverse_media_hit = True

            matches.append({
                "score": score,
                "name": display_name,
                "datasets": datasets,
                "topics": topics,
                "countries": country_values,
                "actionable": is_actionable,
            })

    has_hit = sanctions_hit or pep_hit or adverse_media_hit
    screening_status = "hit" if has_hit else "clear"

    summary = (
        f"OpenSanctions screening complete for {full_name}. "
        f"{'MATCHES FOUND — manual review required.' if has_hit else 'No matches found in OpenSanctions database.'} "
        f"Total results: {len(results)}, High-confidence matches: {actionable_match_count}."
    )

    return {
        "configured": True,
        "subject": full_name,
        "id_number": id_number,
        "date_of_birth": date_of_birth,
        "nationality": nationality,
        "screening_result": {
            "sanctions_hit": sanctions_hit,
            "pep_hit": pep_hit,
            "adverse_media_hit": adverse_media_hit,
            "risk_score": max([m.get("score", 0.0) for m in matches], default=0.0),
            "matches": matches,
            "screened_lists": [
                "OpenSanctions (UN, OFAC, EU, UK HM Treasury, Interpol, PEPs, etc.)"
            ],
            "status": screening_status,
            "summary": summary,
        },
        "raw_response": data,
    }


def _opensanctions_mock_result(
    full_name: str,
    id_number: Optional[str] = None,
    date_of_birth: Optional[str] = None,
    nationality: Optional[str] = None,
    error: str = "",
) -> Dict[str, Any]:
    """Return mock OpenSanctions result when API is not configured or fails."""
    return {
        "configured": False,
        "subject": full_name,
        "id_number": id_number,
        "date_of_birth": date_of_birth,
        "nationality": nationality,
        "error": error or "OpenSanctions not configured",
        "screening_result": {
            "sanctions_hit": False,
            "pep_hit": False,
            "adverse_media_hit": False,
            "risk_score": 0,
            "matches": [],
            "screened_lists": [
                "OpenSanctions (UN, OFAC, EU, UK HM Treasury, Interpol, PEPs, etc.)"
            ],
            "status": "mock",
            "summary": f"Mock result for {full_name}. OpenSanctions API not configured or unavailable.",
        },
    }
