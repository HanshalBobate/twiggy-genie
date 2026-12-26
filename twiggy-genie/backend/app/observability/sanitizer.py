import hashlib
import re
from typing import Any

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(password|passwd|secret|token|authorization|api[-_]?key|cookie|credential|card|cvv|ssn)",
    re.IGNORECASE,
)
_BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
_GROQ_KEY_PATTERN = re.compile(r"gsk_[A-Za-z0-9]{10,}")
_MAX_STRING_LEN = 600


def pseudonymize_user_id(user_id: int) -> str:
    return hashlib.sha256(f"twiggy-obs:{user_id}".encode("utf-8")).hexdigest()[:16]


def sanitize_value(value: Any, depth: int = 0) -> Any:
    if depth > 5:
        return "[truncated]"
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if _SENSITIVE_KEY_PATTERN.search(key_str):
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = sanitize_value(v, depth + 1)
        return cleaned
    if isinstance(value, list):
        return [sanitize_value(item, depth + 1) for item in value[:50]]
    if isinstance(value, str):
        out = _BEARER_PATTERN.sub("Bearer [REDACTED]", value)
        out = _GROQ_KEY_PATTERN.sub("gsk_[REDACTED]", out)
        if len(out) > _MAX_STRING_LEN:
            return out[:_MAX_STRING_LEN] + "...[truncated]"
        return out
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return sanitize_value(str(value), depth + 1)


def sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    result = sanitize_value(metadata)
    return result if isinstance(result, dict) else {"value": result}
