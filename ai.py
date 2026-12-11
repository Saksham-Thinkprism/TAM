"""Optional LLM-assisted parsing and explanation."""

import json
import re
from typing import Dict, Optional

import requests


def parse_broad_query(prompt: str) -> Dict[str, object]:
    """Deterministic fallback parser for a broad TAM question."""
    text = prompt.strip()
    year_match = re.search(r"\b(20\d{2})\b", text)
    geography_match = re.search(
        r"\b(?:in|for)\s+(USA|US|United States|UK|India|Canada|Australia|"
        r"Germany|France|Japan|Singapore)\b",
        text,
        re.I,
    )
    category_match = re.search(
        r"(?:for|of)\s+(.+?)\s+(?:in|for)\s+", text, re.I
    )
    segment_match = re.search(r"(?:target(?:ing)?|segment)\s+(.+?)(?:\s+in|\s*$)", text, re.I)

    return {
        "category": category_match.group(1).strip() if category_match else "",
        "geography": geography_match.group(1).strip() if geography_match else "",
        "segment": segment_match.group(1).strip() if segment_match else "All consumers",
        "base_year": int(year_match.group(1)) if year_match else 2025,
    }


def extract_inputs(prompt: str, api_key: Optional[str], model: str) -> Dict[str, object]:
    """Use an LLM to extract structured inputs, or return a deterministic fallback."""
    if not api_key:
        return parse_broad_query(prompt)

    system = (
        "Extract service category, geography, target customer segment, and base year "
        "from the user's TAM question. Return JSON only. Use null for missing values."
    )
    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=30,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    return {
        "category": parsed.get("category") or "",
        "geography": parsed.get("geography") or "",
        "segment": parsed.get("segment") or "All consumers",
        "base_year": int(parsed.get("base_year") or 2025),
    }


def explain_estimate(
    api_key: Optional[str],
    model: str,
    category: str,
    geography: str,
    assumptions: Dict[str, object],
) -> str:
    """Generate a short explanation; deterministic fallback remains fully usable."""
    if not api_key:
        return (
            "This estimate uses a reproducible top-down proxy. "
            "Population is sourced from the World Bank; spend, segment, category, "
            "and addressable-share values are explicit assumptions."
        )

    prompt = (
        f"Explain this TAM estimate in 4 bullets. Category: {category}. "
        f"Geography: {geography}. Assumptions: {json.dumps(assumptions)}. "
        "Do not invent data. Clearly label assumptions and uncertainty."
    )
    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.2,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
