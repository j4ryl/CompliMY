"""
Regulatory scraper — httpx + BeautifulSoup4.
SHA-256 deduplication. No Selenium.
"""
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
from uuid import uuid4

import httpx
from bs4 import BeautifulSoup

from backend.db import get_db
from backend.services.guardrails import check_content_hash_unique

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

TIMEOUT = 30.0

SOURCES = [
    # Tier 1
    {
        "source": "SC Malaysia",
        "doc_type": "guideline",
        "tier": 1,
        "url": "https://www.sc.com.my/regulation/guidelines",
    },
    {
        "source": "SC Malaysia",
        "doc_type": "circular",
        "tier": 1,
        "url": "https://www.sc.com.my/resources/media-releases-and-announcements",
    },
    {
        "source": "BNM",
        "doc_type": "policy",
        "tier": 1,
        "url": "https://www.bnm.gov.my/banking-islamic-banking",
    },
    {
        "source": "SSM",
        "doc_type": "circular",
        "tier": 1,
        "url": "https://www.ssm.com.my/Pages/Home.aspx",
    },
    {
        "source": "Labuan_FSA",
        "doc_type": "circular",
        "tier": 1,
        "url": "https://www.labuanfsa.gov.my/guidelines.html",
    },
    # Tier 2
    {
        "source": "PwC Malaysia",
        "doc_type": "whitepaper",
        "tier": 2,
        "url": "https://www.pwc.com/my/en/industries/financial-services.html",
    },
    {
        "source": "KPMG Malaysia",
        "doc_type": "whitepaper",
        "tier": 2,
        "url": "https://kpmg.com/my/en/home/industries/financial-services.html",
    },
    {
        "source": "Skrine",
        "doc_type": "whitepaper",
        "tier": 2,
        "url": "https://www.skrine.com/insights/alerts",
    },
    {
        "source": "Lee Hishammuddin Allen & Gledhill",
        "doc_type": "whitepaper",
        "tier": 2,
        "url": "https://www.lh-ag.com/category/articles/",
    },
]

# Focused Malaysia sources for a fund management CMSL POC.
RELEVANT_SOURCES = [
    {
        "source": "SC Malaysia",
        "doc_type": "guideline",
        "tier": 1,
        "url": "https://www.sc.com.my/regulation/guidelines",
    },
    {
        "source": "BNM",
        "doc_type": "policy",
        "tier": 1,
        "url": "https://www.bnm.gov.my/banking-islamic-banking",
    },
    {
        "source": "Labuan_FSA",
        "doc_type": "circular",
        "tier": 1,
        "url": "https://www.labuanfsa.gov.my/guidelines.html",
    },
]

SC_FOCUS_GUIDELINE_SLUGS = {
    "regulation/guidelines/fund-management",
    "regulation/guidelines/amla",
    "regulation/guidelines/conduct-for-capital-market-intermediaries",
}


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _fetch_page(url: str) -> Optional[str]:
    try:
        with httpx.Client(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
            if _looks_like_block_or_challenge(response.text):
                logger.warning("Blocked/challenge page returned for %s", url)
                return None
            return response.text
    except Exception as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return None


def _looks_like_block_or_challenge(html: str) -> bool:
    lower = html[:5000].lower()
    return any(
        marker in lower
        for marker in [
            "awswafintegration",
            "verify that you're not a robot",
            "request blocked",
            "the request could not be satisfied",
            "javascript is disabled",
        ]
    )


def _extract_json_object_after(html: str, marker: str) -> Optional[Dict[str, Any]]:
    start = html.find(marker)
    if start < 0:
        return None
    brace_start = html.find("{", start)
    if brace_start < 0:
        return None

    depth = 0
    in_string = False
    escaped = False
    for pos in range(brace_start, len(html)):
        char = html[pos]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[brace_start:pos + 1])
                except json.JSONDecodeError as exc:
                    logger.debug("Failed to parse embedded JSON after %s: %s", marker, exc)
                    return None
    return None


def _extract_sc_guideline_index_items(html: str, base_url: str) -> List[Dict[str, Any]]:
    """SC renders guideline listings from an embedded $X.PPG JavaScript object."""
    data = _extract_json_object_after(html, "$X.PPG =")
    if not data:
        return []

    items: List[Dict[str, Any]] = []
    seen = set()
    for plugin in data.values():
        pages = plugin.get("pages") if isinstance(plugin, dict) else None
        if not isinstance(pages, dict):
            continue
        for page_rows in pages.values():
            if not isinstance(page_rows, list):
                continue
            for row in page_rows:
                if not isinstance(row, dict):
                    continue
                title = (row.get("Page Name") or "").strip()
                href = (row.get("Page Address") or "").strip()
                if len(title) < 5 or not href:
                    continue
                parsed_base = urlparse(base_url)
                origin = f"{parsed_base.scheme}://{parsed_base.netloc}/"
                absolute_url = urljoin(origin if href.startswith("/") or "/" in href else base_url, href)
                key = (title.lower(), absolute_url)
                if key in seen:
                    continue
                seen.add(key)
                items.append({
                    "title": title[:250],
                    "url": absolute_url,
                    "published_date": None,
                    "full_text": (row.get("Description") or title)[:2000],
                })

    return items


def _extract_items_generic(html: str, base_url: str) -> List[Dict[str, Any]]:
    """Generic extractor — pull anchor tags with heading-like context."""
    soup = BeautifulSoup(html, "html.parser")
    items = []

    # Try to find list items or article links
    for tag in soup.find_all(["article", "li", "div"], limit=50):
        link = tag.find("a", href=True)
        if not link:
            continue
        title = link.get_text(strip=True)
        if len(title) < 15:
            continue
        href = link["href"]
        if not href.startswith("http"):
            href = urljoin(base_url, href)

        # Look for date nearby
        date_text = None
        for date_tag in tag.find_all(["time", "span", "div"], limit=5):
            txt = date_tag.get_text(strip=True)
            if any(c.isdigit() for c in txt) and len(txt) <= 20:
                date_text = txt
                break

        # Extract paragraph text
        paragraphs = tag.find_all("p")
        body = " ".join(p.get_text(strip=True) for p in paragraphs[:3])
        if not body:
            body = tag.get_text(separator=" ", strip=True)[:500]

        if len(body) < 20:
            body = title

        items.append({
            "title": title[:250],
            "url": href,
            "published_date": date_text,
            "full_text": body[:2000],
        })

    return items[:20]


def _extract_table_items(html: str, base_url: str) -> List[Dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    items = []

    rows = soup.find_all("tr")
    for row in rows:
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        link = row.find("a", href=True)
        if not link:
            continue
        title = link.get_text(strip=True)
        if len(title) < 10:
            continue
        href = link["href"]
        if not href.startswith("http"):
            href = urljoin(base_url, href)

        date_text = cells[0].get_text(strip=True) if cells else None

        items.append({
            "title": title[:250],
            "url": href,
            "published_date": date_text,
            "full_text": title,
        })

    if not items:
        return _extract_items_generic(html, base_url)
    return items[:20]


def scrape_source(source_config: Dict[str, Any]) -> List[str]:
    """
    Scrape a single source. Returns list of newly inserted regulation IDs.
    """
    url = source_config["url"]
    source = source_config["source"]
    doc_type = source_config["doc_type"]
    tier = source_config["tier"]

    logger.info("Scraping %s (%s)...", source, url)

    html = _fetch_page(url)
    if not html:
        return []

    if "sc.com.my/regulation/guidelines" in url:
        items = _extract_sc_guideline_index_items(html, url)
    else:
        items = _extract_items_generic(html, url)

    if not items:
        logger.info("No items found for %s", source)
        return []

    inserted_ids = []
    conn = get_db()

    try:
        for item in items:
            full_text = item.get("full_text", item["title"])
            content_hash = _sha256(full_text)

            ok, reason = check_content_hash_unique(conn, content_hash)
            if not ok:
                logger.debug("Duplicate skipped: %s", reason)
                continue

            reg_id = f"REG-{uuid4().hex[:8].upper()}"
            now = datetime.now(timezone.utc).isoformat()

            conn.execute(
                """INSERT INTO regulations
                   (id, source, doc_type, tier, title, published_date, scraped_at,
                    raw_url, pdf_url, content_hash, full_text, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    reg_id,
                    source,
                    doc_type,
                    tier,
                    item["title"],
                    item.get("published_date"),
                    now,
                    item["url"],
                    item.get("pdf_url", ""),
                    content_hash,
                    full_text,
                ),
            )
            conn.commit()
            inserted_ids.append(reg_id)
            logger.info("Inserted regulation %s: %s", reg_id, item["title"][:60])

    except Exception as exc:
        logger.error("Error inserting regulation from %s: %s", source, exc)
        conn.rollback()
    finally:
        conn.close()

    return inserted_ids


def scrape_all() -> Dict[str, Any]:
    """Scrape all configured sources. Returns summary."""
    total_new = 0
    results = {}

    for source_config in SOURCES:
        source_name = source_config["source"]
        try:
            ids = scrape_source(source_config)
            results[source_name] = {"new": len(ids), "ids": ids}
            total_new += len(ids)
        except Exception as exc:
            logger.error("Scrape failed for %s: %s", source_name, exc)
            results[source_name] = {"error": str(exc)}

    return {"total_new": total_new, "by_source": results}


def _extract_pdf_text(pdf_url: str, max_pages: int = 5) -> Optional[str]:
    """Download a PDF and extract text from the first N pages."""
    try:
        import io

        with httpx.Client(headers=HEADERS, timeout=60.0, follow_redirects=True) as client:
            resp = client.get(pdf_url)
            resp.raise_for_status()

        try:
            import fitz  # PyMuPDF

            doc = fitz.open(stream=resp.content, filetype="pdf")
            pages_text = []
            for page in doc[:max_pages]:
                blocks = page.get_text("blocks")
                blocks = sorted(blocks, key=lambda block: (round(block[1], 1), round(block[0], 1)))
                text = "\n".join(
                    re.sub(r"[ \t]+", " ", block[4]).strip()
                    for block in blocks
                    if len(block) > 4 and block[4].strip()
                )
                if text:
                    pages_text.append(text)
            doc.close()
            if pages_text:
                return "\n\n".join(pages_text)
        except Exception as exc:
            logger.debug("PyMuPDF extraction unavailable/failed for %s: %s", pdf_url, exc)

        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(resp.content))
        pages_text = []
        for i, page in enumerate(reader.pages[:max_pages]):
            text = page.extract_text()
            if text:
                pages_text.append(text.strip())
        return "\n\n".join(pages_text) if pages_text else None
    except Exception as exc:
        logger.warning("Failed to extract PDF %s: %s", pdf_url, exc)
        return None


def _scrape_regulatory_page(url: str) -> Optional[Dict[str, Any]]:
    """Scrape a single regulator page for title, content, and PDF text."""
    html = _fetch_page(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None
    if not title or len(title) < 10:
        return None
    title = (
        title.replace(" | Securities Commission Malaysia", "")
        .replace(" | Bank Negara Malaysia", "")
        .strip()
    )

    # Skip cancelled regulations
    if "[cancelled]" in title.lower() or "[cancelled]" in html[:5000].lower():
        logger.info("Skipping cancelled regulation: %s", title[:60])
        return None

    # Skip "Page Not Found"
    if "page not found" in title.lower():
        return None

    # Extract revised/issued date where available. SC guideline pages commonly
    # render dates in text such as "(Revised: 30 March 2026)".
    published_date = None
    page_visible_text = soup.get_text(" ", strip=True).replace("\xa0", " ").replace("\u200b", "")
    date_patterns = [
        r"Last Revised Date:\s*([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
        r"Last Revised:\s*([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
        r"Revised:\s*([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
        r"Date Issued:\s*([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
    ]
    for pattern in date_patterns:
        match = re.search(pattern, page_visible_text, flags=re.IGNORECASE)
        if not match:
            continue
        try:
            from dateutil import parser as dp
            parsed = dp.parse(match.group(1))
            published_date = parsed.strftime("%Y-%m-%d")
            break
        except Exception:
            published_date = None

    # Get page content paragraphs
    main = soup.find("main") or soup.find("article") or soup
    paragraphs = main.find_all("p")
    page_text = " ".join(p.get_text(strip=True) for p in paragraphs[:10])
    if len(page_text) < 30:
        list_items = main.find_all("li")
        page_text = " ".join(li.get_text(" ", strip=True) for li in list_items[:12])

    # Find all PDFs on the page.
    pdf_text = ""
    pdf_href = None
    all_pdf_urls = []
    pdf_links = [
        a for a in soup.find_all("a", href=True)
        if ".pdf" in a["href"].lower() or "download.ashx" in a["href"].lower()
    ]

    for a in pdf_links:
        href = a["href"]
        if not href.startswith("http"):
            href = urljoin(url, href)
        if href not in all_pdf_urls:
            all_pdf_urls.append(href)
            if not pdf_href:
                pdf_href = href

    # Extract text from ALL PDFs (up to 3 per page to avoid timeout)
    pdf_texts = []
    for i, purl in enumerate(all_pdf_urls[:3]):
        logger.info("Extracting PDF %d/%d: %s", i + 1, min(len(all_pdf_urls), 3), purl[:80])
        extracted = _extract_pdf_text(purl)
        if extracted:
            pdf_name = pdf_links[i].get_text(strip=True) if i < len(pdf_links) else f"PDF {i+1}"
            pdf_texts.append(f"[{pdf_name}]\n{extracted}")

    if pdf_texts:
        pdf_text = "\n\n".join(pdf_texts)

    # Combine page text + ALL PDF texts
    full_text = page_text
    if pdf_text:
        full_text = f"{page_text}\n\n--- PDF Content ---\n\n{pdf_text}"

    if len(full_text) < 30:
        full_text = title

    return {
        "title": title[:250],
        "url": url,
        "pdf_url": pdf_href or "",
        "published_date": published_date,
        "full_text": full_text[:8000],
    }


def _scrape_sc_focus_guidelines(index_url: str) -> List[Dict[str, Any]]:
    html = _fetch_page(index_url)
    if not html:
        return []
    index_items = _extract_sc_guideline_index_items(html, index_url)
    focused_items: List[Dict[str, Any]] = []
    for item in index_items:
        relative = item["url"].replace("https://www.sc.com.my/", "").strip("/")
        if relative not in SC_FOCUS_GUIDELINE_SLUGS:
            continue
        detail = _scrape_regulatory_page(item["url"])
        if detail:
            focused_items.append(detail)
    return focused_items


_MALAYSIA_SEED_ITEMS = [
    {
        "title": "SC Malaysia Guidelines on Compliance Function for Fund Management Companies - POC change notice",
        "url": "https://www.sc.com.my/regulation/guidelines",
        "published_date": "2026-06-15",
        "full_text": "SC Malaysia has updated expectations for the compliance function of licensed fund management companies. Key POC impact areas: compliance officers must maintain a documented regulatory change register, table material updates to senior management, evidence periodic compliance testing, and keep board-level reporting on open remediation. Fund managers should update compliance manuals to describe ownership of regulatory change, evidence retention, board reporting cadence, and escalation of material breaches.",
        "_source": "SC Malaysia",
        "_doc_type": "guideline",
        "_tier": 1,
    },
    {
        "title": "BNM AML/CFT and Targeted Financial Sanctions control refresh for capital market intermediaries",
        "url": "https://www.bnm.gov.my/banking-islamic-banking",
        "published_date": "2026-06-10",
        "full_text": "BNM's AML/CFT and targeted financial sanctions framework requires risk-based customer due diligence, beneficial ownership checks, ongoing monitoring, sanctions screening, suspicious transaction escalation and documented STR decision rationale. For the POC, CompliMY Capital must update its AML/CFT policy so high-risk clients require senior management approval, unresolved sanctions or PEP matches block approval, and STR decisions are recorded with the Compliance Officer's rationale.",
        "_source": "BNM",
        "_doc_type": "policy",
        "_tier": 1,
    },
    {
        "title": "PDPA controls review for cross-border processing of KYC and investor data",
        "url": "https://www.pdp.gov.my/ppdpv1/en/personal-data-protection-act-2010/",
        "published_date": "2026-06-01",
        "full_text": "Malaysia's personal data protection obligations require financial services firms to handle client identity, MyKad or passport, financial, contact and beneficial ownership data with notice, consent or other lawful basis, purpose limitation, security controls, retention discipline and controlled disclosure. CompliMY Capital should update data protection procedures for KYC data exports, cross-border cloud services, vendor access and retention of stale onboarding files.",
        "_source": "Personal Data Protection Department",
        "_doc_type": "guidance",
        "_tier": 1,
    },
    {
        "title": "SC Malaysia fit and proper declaration refresh for licensed representatives and responsible persons",
        "url": "https://www.sc.com.my/regulation/guidelines",
        "published_date": "2026-05-28",
        "full_text": "SC Malaysia expects regulated persons to remain fit and proper. A practical CMSL fund manager control is to collect annual declarations covering honesty, integrity, reputation, competence, capability, financial soundness, outside business interests and conflicts. CompliMY Capital should add an annual fit and proper attestation obligation and require interim updates when a trigger event occurs.",
        "_source": "SC Malaysia",
        "_doc_type": "guideline",
        "_tier": 1,
    },
    {
        "title": "Labuan FSA fund services reminder for cross-border or Labuan fund structures",
        "url": "https://www.labuanfsa.gov.my/guidelines.html",
        "published_date": "2026-05-20",
        "full_text": "Where a Malaysian fund manager services Labuan structures, compliance should confirm scope, delegation, outsourcing, AML/CFT responsibilities, investor eligibility and records access. CompliMY Capital should add a cross-border product approval checklist before onboarding Labuan or offshore fund mandates.",
        "_source": "Labuan_FSA",
        "_doc_type": "circular",
        "_tier": 1,
    },
]


def scrape_relevant() -> Dict[str, Any]:
    """
    Find Malaysia regulations relevant to a CMSL fund management POC.

    Strategy (in order):
      1. Try focused Malaysia regulator pages via httpx + BeautifulSoup.
      2. Always append curated Malaysia seed items so demos are deterministic.

    Returns newly inserted regulation IDs.
    """
    all_items: List[Dict[str, Any]] = []

    logger.info("Relevant-scrape: scraping %d Malaysia source pages...", len(RELEVANT_SOURCES))
    for source_config in RELEVANT_SOURCES:
        if source_config["source"] == "SC Malaysia":
            sc_items = _scrape_sc_focus_guidelines(source_config["url"])
            for item in sc_items:
                item["_source"] = source_config["source"]
                item["_doc_type"] = source_config["doc_type"]
                item["_tier"] = source_config["tier"]
                all_items.append(item)
                logger.info("Relevant-scrape: scraped SC detail page: %s", item["title"][:60])
            continue

        item = _scrape_regulatory_page(source_config["url"])
        if item:
            item["_source"] = source_config["source"]
            item["_doc_type"] = source_config["doc_type"]
            item["_tier"] = source_config["tier"]
            all_items.append(item)
            logger.info("Relevant-scrape: scraped Malaysia page: %s", item["title"][:60])

    relevant_items = all_items[:5] + _MALAYSIA_SEED_ITEMS
    logger.info("Relevant-scrape: %d Malaysia items ready for insertion.", len(relevant_items))

    # Step 3: deduplicate and insert
    inserted_ids: List[str] = []
    conn = get_db()

    try:
        for item in relevant_items:
            full_text = item.get("full_text", item["title"])
            content_hash = _sha256(full_text)

            ok, reason = check_content_hash_unique(conn, content_hash)
            if not ok:
                logger.debug("Duplicate skipped: %s", reason)
                continue

            reg_id = f"REG-{uuid4().hex[:8].upper()}"
            now = datetime.now(timezone.utc).isoformat()

            conn.execute(
                """INSERT INTO regulations
                   (id, source, doc_type, tier, title, published_date, scraped_at,
                    raw_url, pdf_url, content_hash, full_text, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    reg_id,
                    item.get("_source", "SC Malaysia"),
                    item.get("_doc_type", "circular"),
                    item.get("_tier", 1),
                    item["title"],
                    item.get("published_date"),
                    now,
                    item["url"],
                    item.get("pdf_url", ""),
                    content_hash,
                    full_text,
                ),
            )
            conn.commit()
            inserted_ids.append(reg_id)
            logger.info("Inserted relevant regulation %s: %s", reg_id, item["title"][:60])

    except Exception as exc:
        logger.error("Error inserting relevant regulation: %s", exc)
        conn.rollback()
    finally:
        conn.close()

    return {"total_new": len(inserted_ids), "ids": inserted_ids}
