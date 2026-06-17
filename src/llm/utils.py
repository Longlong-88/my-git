"""共享 LLM 工具 — 从原始 LLM 响应中提取 JSON。"""

from __future__ import annotations

import json
from typing import Any


def parse_llm_response(text: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:]) if len(lines) > 1 else text
    if text.endswith("```"):
        text = text[:-3].strip()
    try:
        result: dict[str, Any] = json.loads(text)
        return result
    except json.JSONDecodeError:
        return {"error": "Failed to parse LLM response as JSON", "raw": text[:500]}
