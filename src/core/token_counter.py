import json
import re
from pathlib import Path

import tiktoken

ENCODING_NAME = "cl100k_base"
_encoder: tiktoken.Encoding | None = None


def get_encoder() -> tiktoken.Encoding:
    global _encoder
    if _encoder is None:
        _encoder = tiktoken.get_encoding(ENCODING_NAME)
    return _encoder


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(get_encoder().encode(text))


def count_tokens_json(obj) -> int:
    return count_tokens(json.dumps(obj, ensure_ascii=False))


def estimate_tool_tokens(tool_input: dict, tool_result: dict | None = None) -> dict:
    input_size = len(json.dumps(tool_input, ensure_ascii=False))
    estimated_input = count_tokens_json(tool_input)

    result = {
        "tool_input_size": input_size,
        "estimated_input_tokens": estimated_input,
        "tool_result_size": 0,
        "estimated_result_tokens": 0,
    }

    if tool_result is not None:
        result_str = json.dumps(tool_result, ensure_ascii=False)
        result["tool_result_size"] = len(result_str)
        result["estimated_result_tokens"] = count_tokens(result_str)

    return result


def parse_transcript(transcript_path: str) -> dict:
    """Parse a Claude Code transcript file to estimate token usage.

    Returns:
        dict with input_tokens, output_tokens, and metadata
    """
    path = Path(transcript_path)
    if not path.exists():
        return {"input_tokens": 0, "output_tokens": 0, "error": "Transcript not found"}

    content = path.read_text(encoding="utf-8", errors="replace")

    input_text = ""
    output_text = ""

    # Try to extract ground-truth token counts from API response metadata
    usage_pattern = re.compile(
        r'"usage"\s*:\s*\{[^}]*"input_tokens"\s*:\s*(\d+)[^}]*"output_tokens"\s*:\s*(\d+)',
        re.DOTALL
    )
    matches = usage_pattern.findall(content)
    if matches:
        total_input = sum(int(m[0]) for m in matches)
        total_output = sum(int(m[1]) for m in matches)
        return {
            "input_tokens": total_input,
            "output_tokens": total_output,
            "estimated": False,
            "source": "api_metadata",
        }

    # Fallback: parse User/Claude message boundaries
    # Claude Code transcript format uses specific markers
    user_markers = re.findall(r'(?:User:|Human:|\n> )\s*(.+?)(?=\n(?:Claude|Assistant|$))',
                              content, re.DOTALL)
    for marker in user_markers:
        input_text += marker.strip() + "\n"

    claude_markers = re.findall(r'(?:Claude:|Assistant:)\s*(.+?)(?=\n(?:User|Human|$))',
                                content, re.DOTALL)
    for marker in claude_markers:
        output_text += marker.strip() + "\n"

    if not input_text and not output_text:
        # Coarse fallback: split the transcript roughly in half
        half = len(content) // 2
        input_text = content[:half]
        output_text = content[half:]

    return {
        "input_tokens": count_tokens(input_text) if input_text else 0,
        "output_tokens": count_tokens(output_text) if output_text else 0,
        "estimated": True,
        "source": "transcript_parse",
        "input_chars": len(input_text),
        "output_chars": len(output_text),
    }


def estimate_session_tokens(transcript_path: str,
                            tool_events_count: int = 0) -> dict:
    """Estimate total token usage for a session.

    Combines transcript analysis with tool event estimates.
    """
    result = parse_transcript(transcript_path)

    # Cross-validate with tool event count
    if tool_events_count > 0:
        result["tool_events_count"] = tool_events_count
        # Rough heuristic: each tool event adds ~500-2000 tokens of overhead
        # This is a coarse estimate, refined over time
        overhead_per_tool = 800
        estimated_tool_overhead = tool_events_count * overhead_per_tool
        result["estimated_tool_overhead"] = estimated_tool_overhead
        result["input_tokens"] += estimated_tool_overhead

    return result
