"""Utilities for extracting structured data from model output."""

import json
import re


def extract_code_block(text: str, language: str = "python") -> str | None:
    """Extract the first fenced code block of the given language.

    Falls back to any fenced block, then to the raw text.
    """
    if not text:
        return None

    # Try language-specific fenced block
    pattern = rf"```{re.escape(language)}\s*\n(.*?)```"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Try any fenced block
    pattern = r"```\w*\s*\n(.*?)```"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Fall back to raw text (strip leading/trailing whitespace)
    return text.strip()


def extract_json(text: str) -> any:
    """Extract and parse JSON from text.

    Handles: raw JSON, fenced JSON blocks, JSON embedded in prose.
    """
    if not text:
        return None

    # Try parsing the whole text as JSON
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # Try extracting from fenced block
    match = re.search(r"```(?:json)?\s*\n(.*?)```", stripped, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Try finding JSON-like structure (object or array)
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start_idx = stripped.find(start_char)
        if start_idx == -1:
            continue
        # Find matching end by counting braces
        depth = 0
        for i in range(start_idx, len(stripped)):
            if stripped[i] == start_char:
                depth += 1
            elif stripped[i] == end_char:
                depth -= 1
            if depth == 0:
                try:
                    return json.loads(stripped[start_idx:i + 1])
                except json.JSONDecodeError:
                    break

    return None


def extract_field(obj: any, path: str) -> any:
    """Extract a field from a parsed JSON object using dot notation.

    e.g. extract_field({"a": {"b": 1}}, "a.b") -> 1
    """
    parts = path.split(".")
    current = obj
    for part in parts:
        if isinstance(current, dict):
            if part not in current:
                return None
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
                current = current[idx]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return current
