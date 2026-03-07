from __future__ import annotations

import re
from typing import Tuple


_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPACE_COLLAPSE = re.compile(r"[ \t]{2,}")

_SQL_INJECTION_PATTERNS = [
    re.compile(
        r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION)\b)",
        re.I,
    ),
    re.compile(r"(--|#|\/\*|\*\/)", re.I),
    re.compile(r"(\bOR\b.*=.*\bOR\b)", re.I),
    re.compile(r"(\bAND\b.*=.*\bAND\b)", re.I),
    re.compile(r"(';|\";|')", re.I),
    re.compile(r"(\bUNION\s+ALL\s+SELECT\b)", re.I),
    re.compile(r"(\bSELECT\b[\s\S]{0,500}\bFROM\b\s+\w+)", re.I),
]

_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"(ignore\s+previous\s+instructions)", re.I),
    re.compile(r"(ignore\s+all\s+prior\s+requests?)", re.I),
    re.compile(r"(system\s*[:=])", re.I),
    re.compile(r"(you\s+are\s+a\s+new\s+assistant)", re.I),
    re.compile(r"(forget\s+everything)", re.I),
    re.compile(r"(disregard\s+.*instructions?)", re.I),
    re.compile(r"(new\s+system\s+prompt)", re.I),
    re.compile(r"(\[\s*INST\s*\])", re.I),
    re.compile(r"(\[\s*\/INST\s*\])", re.I),
    re.compile(r"(\<\|.*\|\>)", re.I),
]

_SCRIPT_INJECTION_PATTERNS = [
    re.compile(r"(<script[^>]*>.*?</script>)", re.I | re.S),
    re.compile(r"(javascript\s*:)", re.I),
    re.compile(r"(on\w+\s*=)", re.I),
    re.compile(r"(<iframe[^>]*>.*?</iframe>)", re.I | re.S),
    re.compile(r"(<object[^>]*>.*?</object>)", re.I | re.S),
    re.compile(r"(<embed[^>]*>)", re.I),
    re.compile(r"(<applet[^>]*>.*?</applet>)", re.I | re.S),
]

_MAX_MESSAGE_LENGTH = 10000


class ValidationError(Exception):
    def __init__(self, message: str, violation_type: str):
        super().__init__(message)
        self.violation_type = violation_type


def validate_message_content(message: str) -> Tuple[str, str | None]:
    if not isinstance(message, str):
        return "", "content_type"

    try:
        message.encode("utf-8")
    except UnicodeError:
        return "", "binary_content"

    if len(message) > _MAX_MESSAGE_LENGTH:
        return "", "max_length"

    return message, None


def sanitize_text(value: str, *, max_length: int) -> str:
    normalized = _CONTROL_CHARS.sub("", value)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _SPACE_COLLAPSE.sub(" ", normalized)
    normalized = normalized.strip()
    normalized = normalized.replace("<", "&lt;").replace(">", "&gt;")
    if len(normalized) > max_length:
        normalized = normalized[:max_length]
    return normalized


def sanitize_metadata(metadata: dict[str, str] | None) -> dict[str, str]:
    if not metadata:
        return {}

    cleaned: dict[str, str] = {}
    for raw_key, raw_value in metadata.items():
        key = sanitize_text(str(raw_key), max_length=64)
        value = sanitize_text(str(raw_value), max_length=256)
        if key and value:
            cleaned[key] = value
    return cleaned
