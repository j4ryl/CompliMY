"""
Web search service for adverse media using OpenAI Responses API.
Replaces OpenClaw CLI with OpenAI's built-in web search capability.
"""
import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from openai import OpenAI

logger = logging.getLogger(__name__)


def _openai_web_search(api_key: str, search_input: str) -> str:
    """Run OpenAI web search, supporting both newer SDKs and this repo's pinned SDK."""
    client = OpenAI(api_key=api_key)
    if hasattr(client, "responses"):
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            tools=[{"type": "web_search_preview"}],
            input=search_input,
        )
        return response.output_text or ""

    # The project pins an older OpenAI SDK that does not expose
    # client.responses. Call the Responses API directly so demo adverse-media
    # search still works without a dependency upgrade.
    with httpx.Client(timeout=45.0) as http:
        response = http.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": os.getenv("OPENAI_MODEL", "gpt-4o"),
                "tools": [{"type": "web_search_preview"}],
                "input": search_input,
            },
        )
        response.raise_for_status()
        data = response.json()

    if isinstance(data.get("output_text"), str):
        return data["output_text"]

    chunks: List[str] = []
    for item in data.get("output", []) or []:
        for content in item.get("content", []) or []:
            if content.get("type") in ("output_text", "text"):
                text = content.get("text")
                if isinstance(text, str):
                    chunks.append(text)
    return "\n".join(chunks)


def _search_baidu(query: str) -> List[Dict[str, Any]]:
    """Search Baidu for Chinese-language adverse media results."""
    from bs4 import BeautifulSoup
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                "https://www.baidu.com/s",
                params={"wd": query},
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                },
                follow_redirects=True,
            )
            resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        results = []
        for item in soup.find_all("div", class_="result", limit=10):
            title_tag = item.find("a")
            if not title_tag:
                continue
            title = title_tag.get_text(strip=True)
            url = title_tag.get("href", "")
            snippet_tag = item.find("span", class_="content-right_8Zs40")
            if not snippet_tag:
                snippet_tag = item.find("div", class_="c-abstract")
            snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
            if len(title) > 5:
                results.append({
                    "title": title[:200],
                    "source": "Baidu",
                    "url": url,
                    "snippet": snippet[:500],
                    "date": None,
                })
        return results
    except Exception as exc:
        logger.warning("Baidu search failed: %s", exc)
        return []


def search_adverse_media(
    full_name: str,
    nationality: Optional[str] = None,
    additional_terms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Search for adverse media via OpenAI Web Search (Responses API).
    For clients of CN/HK/TW nationality, also searches Baidu for Chinese-language results.
    Searches the internet for adverse media, sanctions, PEP status,
    and criminal activity related to the person.
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        logger.warning("OPENAI_API_KEY not set — returning empty result.")
        return {
            "configured": False,
            "query": full_name,
            "message": "OpenAI API key not configured",
            "results": [],
        }

    query_parts = [full_name]
    if nationality:
        query_parts.append(nationality)
    if additional_terms:
        query_parts.extend(additional_terms)

    search_query = " ".join(query_parts)

    # Build the search prompt
    search_input = (
        f"Search for adverse media, sanctions, fraud, money laundering, "
        f"criminal activity, and negative news about: {search_query}. "
        f"Focus on financial crime, regulatory violations, and reputational risk. "
        f"Include PEP (politically exposed person) status if found."
    )

    try:
        logger.info("OpenAI web search for adverse media: %s", full_name)
        response_text = _openai_web_search(api_key, search_input)

        # For CN/HK/TW clients, also search Baidu for Chinese-language adverse media.
        baidu_results = []
        is_chinese = nationality and nationality.lower() in (
            "cn", "chinese", "china", "prc", "hk", "hong kong", "tw", "taiwan",
        )
        if is_chinese:
            logger.info("Chinese client detected — running Baidu search for: %s", full_name)
            baidu_query = f"{full_name} 欺诈 OR 制裁 OR 洗钱 OR 犯罪 OR 不良媒体 OR 政治人物"
            baidu_results = _search_baidu(baidu_query)
            logger.info("Baidu returned %d results", len(baidu_results))

        return {
            "configured": True,
            "query": search_query,
            "results": baidu_results,
            "raw_response": response_text,
            "baidu_searched": is_chinese,
        }

    except Exception as exc:
        logger.error("OpenAI web search error: %s", exc)
        return {
            "configured": True,
            "query": search_query,
            "message": f"OpenAI web search error: {exc}",
            "results": [],
            "raw_response": "",
        }
