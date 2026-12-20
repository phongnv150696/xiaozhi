"""
model_quota.py - Quota and rate-limit tracking for LLM models.
Tracks exhausted models (e.g. 429 ResourceExhausted, daily quota reached)
and hides them from model lists until their cooldown expires.
"""

import time
import re
import logging
from typing import Dict, Set, List, Optional

logger = logging.getLogger("model_quota")

# Dictionary of model_id -> expire_timestamp (float)
_EXHAUSTED_MODELS: Dict[str, float] = {}

# Patterns that indicate quota or rate limit exceeded
QUOTA_ERROR_PATTERNS = [
    re.compile(r"resource.*?exhausted", re.IGNORECASE),
    re.compile(r"quota\s+exceeded", re.IGNORECASE),
    re.compile(r"rate.*?limit", re.IGNORECASE),
    re.compile(r"limit\s+exceeded", re.IGNORECASE),
    re.compile(r"\b429\b"),
    re.compile(r"free\s+tier.*?requests", re.IGNORECASE),
    re.compile(r"generativelanguage\.googleapis\.com", re.IGNORECASE),
    re.compile(r"aistudio\.google\.com", re.IGNORECASE),
    re.compile(r"too\s+many\s+requests", re.IGNORECASE),
]


def is_quota_error(error_str: str) -> bool:
    """Return True if error message indicates quota/rate limit error."""
    if not error_str:
        return False
    error_str = str(error_str)
    return any(p.search(error_str) for p in QUOTA_ERROR_PATTERNS)


def _normalize_model_keys(model_id: str) -> List[str]:
    """Generate normalized variations of model ID for consistent matching."""
    mid = (model_id or "").strip().lower()
    keys = {mid}
    if mid.startswith("google/"):
        keys.add(mid.replace("google/", ""))
    else:
        keys.add(f"google/{mid}")
    if mid.startswith("nvidia/"):
        keys.add(mid.replace("nvidia/", ""))
    if mid.startswith("groq/"):
        keys.add(mid.replace("groq/", ""))
    return list(keys)


def mark_model_exhausted(model_id: str, reason: str = "", duration_seconds: int = 43200):
    """
    Mark a model as exhausted for duration_seconds (default 12 hours).
    Hides the model from user selection and triggers fallback.
    """
    if not model_id:
        return
    now = time.time()
    expire_at = now + duration_seconds
    for k in _normalize_model_keys(model_id):
        _EXHAUSTED_MODELS[k] = expire_at
    logger.warning(f"🚫 Model '{model_id}' marked as EXHAUSTED (quota reached). Will be hidden for {duration_seconds//3600}h. Reason: {reason[:120]}")


def is_model_exhausted(model_id: str) -> bool:
    """Check if model is currently exhausted and in cooldown period."""
    if not model_id:
        return False
    now = time.time()
    for k in _normalize_model_keys(model_id):
        expire_at = _EXHAUSTED_MODELS.get(k)
        if expire_at:
            if now < expire_at:
                return True
            else:
                _EXHAUSTED_MODELS.pop(k, None)
    return False


def get_exhausted_models() -> Set[str]:
    """Return set of currently exhausted model IDs."""
    now = time.time()
    active = set()
    for k, expire_at in list(_EXHAUSTED_MODELS.items()):
        if now < expire_at:
            active.add(k)
        else:
            _EXHAUSTED_MODELS.pop(k, None)
    return active


def clean_suggestion_text(text: str) -> Optional[str]:
    """
    Sanitize suggestion question text. Returns None if text is an API error or invalid.
    """
    if not text or not isinstance(text, str):
        return None
    cleaned = text.strip().strip('"').strip("'").strip()
    if len(cleaned) < 8 or len(cleaned) > 200:
        return None
    if "http://" in cleaned or "https://" in cleaned or "www." in cleaned:
        return None
    if is_quota_error(cleaned):
        return None
    technical_words = ["googleapis", "aistudio", "json", "token", "metric", "violation", "cooldown", "limit"]
    if any(tw in cleaned.lower() for tw in technical_words):
        return None
    return cleaned


# Initial seed: gemini-2.5-flash has reached its daily free tier quota (20 req/day)
mark_model_exhausted("gemini-2.5-flash", reason="Google API Free Tier 20 requests/day exceeded", duration_seconds=65000)

