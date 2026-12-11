"""Live public-data and web research helpers."""

import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup


WORLD_BANK_COUNTRY_URL = "https://api.worldbank.org/v2/country"
WORLD_BANK_INDICATOR_URL = "https://api.worldbank.org/v2/country/{country}/indicator/{indicator}"
USER_AGENT = "PRISM-TAM-Proof-of-Concept/1.0"
SOCIAL_MEDIA_DOMAINS = {
    "youtube.com",
    "youtu.be",
    "dailymotion.com",
    "tiktok.com",
    "facebook.com",
    "instagram.com",
    "pinterest.com",
    "reddit.com",
}


def _get_json(url: str, params: Optional[Dict[str, str]] = None) -> object:
    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def resolve_country(country_query: str) -> Tuple[str, str]:
    """Resolve a user geography to a World Bank country code and name."""
    payload = _get_json(WORLD_BANK_COUNTRY_URL, {"format": "json", "per_page": "300"})
    countries = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
    normalized_query = _normalize(country_query)
    aliases = {
        "usa": "unitedstates",
        "us": "unitedstates",
        "america": "unitedstates",
        "uk": "unitedkingdom",
        "greatbritain": "unitedkingdom",
    }
    normalized_query = aliases.get(normalized_query, normalized_query)

    for country in countries:
        name = country.get("name", "")
        iso2 = country.get("iso2Code", "")
        iso3 = country.get("id", "")
        if normalized_query in {_normalize(name), _normalize(iso2), _normalize(iso3)}:
            return iso3, name
    raise LookupError(f"Country not found by World Bank: {country_query}")


def fetch_world_bank_indicator(
    country_query: str, indicator: str
) -> Dict[str, object]:
    """Fetch the latest non-null World Bank value for a country and indicator."""
    country_code, country_name = resolve_country(country_query)
    url = WORLD_BANK_INDICATOR_URL.format(
        country=country_code, indicator=indicator
    )
    payload = _get_json(
        url,
        {"format": "json", "per_page": "100"},
    )
    rows = payload[1] if isinstance(payload, list) and len(payload) > 1 else []
    latest = next((row for row in rows if row.get("value") is not None), None)
    if latest is None:
        raise LookupError(
            f"No World Bank value found for {country_name} / {indicator}"
        )

    return {
        "country": country_name,
        "country_code": country_code,
        "value": float(latest["value"]),
        "source_year": str(latest["date"]),
        "source_name": "World Bank",
        "source_url": url,
        "retrieved_at": datetime.now(timezone.utc).date().isoformat(),
    }


def fetch_population(country_query: str) -> Dict[str, object]:
    return fetch_world_bank_indicator(country_query, "SP.POP.TOTL")


def fetch_gdp_per_capita(country_query: str) -> Dict[str, object]:
    return fetch_world_bank_indicator(country_query, "NY.GDP.PCAP.CD")


def _parse_pub_date(value: str) -> Optional[str]:
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _bing_search(query: str) -> List[Dict[str, str]]:
    url = "https://www.bing.com/search"
    response = requests.get(
        url,
        params={"format": "rss", "q": query},
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    results = []
    for item in root.findall(".//item"):
        title = item.findtext("title", default="")
        link = item.findtext("link", default="")
        description = item.findtext("description", default="")
        pub_date = item.findtext("pubDate", default="")
        if title and link:
            results.append(
                {
                    "title": title,
                    "url": link,
                    "snippet": description,
                    "source_date": _parse_pub_date(pub_date),
                    "retrieved_at": datetime.now(timezone.utc).date().isoformat(),
                }
            )
    return results


def _duckduckgo_search(query: str) -> List[Dict[str, str]]:
    url = "https://html.duckduckgo.com/html/"
    response = requests.get(
        url,
        params={"q": query},
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for result in soup.select(".result"):
        anchor = result.select_one(".result__a")
        snippet = result.select_one(".result__snippet")
        if anchor and anchor.get("href"):
            href = anchor["href"]
            parsed_href = urllib.parse.urlparse(href)
            if parsed_href.hostname == "duckduckgo.com":
                target = urllib.parse.parse_qs(parsed_href.query).get("uddg")
                if target:
                    href = target[0]
            results.append(
                {
                    "title": anchor.get_text(" ", strip=True),
                    "url": href,
                    "snippet": snippet.get_text(" ", strip=True) if snippet else "",
                    "source_date": None,
                    "retrieved_at": datetime.now(timezone.utc).date().isoformat(),
                }
            )
    return results


def _source_type(url: str) -> Tuple[str, int]:
    hostname = requests.utils.urlparse(url).hostname or ""
    domain = hostname.lower().removeprefix("www.")
    if domain in SOCIAL_MEDIA_DOMAINS:
        return "Excluded social media", -1
    if domain.endswith(".gov") or domain.endswith(".edu") or domain.endswith(".int"):
        return "Official/institutional", 3
    if domain.endswith(".org"):
        return "Institutional", 2
    return "General web", 1


def web_research(query: str, limit: int = 8) -> List[Dict[str, str]]:
    """Search public web sources, with explicit fallback and no fabricated dates."""
    try:
        results = _duckduckgo_search(query)
    except (requests.RequestException, ET.ParseError):
        results = _bing_search(query)

    deduplicated = {}
    for result in results:
        source_type, score = _source_type(result["url"])
        if score >= 0:
            result["source_type"] = source_type
            result["source_score"] = score
            deduplicated.setdefault(result["url"], result)
    ranked = sorted(
        deduplicated.values(),
        key=lambda item: item["source_score"],
        reverse=True,
    )
    return ranked[:limit]


def research_market(category: str, geography: str, segment: str) -> List[Dict[str, str]]:
    """Run several research queries and deduplicate the public-source results."""
    queries = [
        f"{category} {geography} {segment} annual spend statistics",
        f"{category} {geography} market size industry statistics",
        f"{category} {geography} official data annual consumption",
    ]
    combined = []
    seen = set()
    for query in queries:
        for result in web_research(query, limit=5):
            if result["url"] not in seen:
                seen.add(result["url"])
                combined.append(result)
    return combined[:15]
