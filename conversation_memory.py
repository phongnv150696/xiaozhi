import json
import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional


MEMORY_PATH = Path(__file__).resolve().parent / "data" / "tmp" / "conversation_memory.json"
MAX_RECENT_TURNS = 40
MAX_FACTS = 80


def _now() -> float:
    return time.time()


def _normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^\wÀ-ỹ]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _load_store() -> Dict:
    try:
        if MEMORY_PATH.exists():
            return json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"sessions": {}}


def _save_store(store: Dict) -> None:
    MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = MEMORY_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, MEMORY_PATH)


def _session_key(user_id: Optional[str] = None, session_id: Optional[str] = None) -> str:
    return (user_id or session_id or "default").strip() or "default"


def _extract_user_facts(text: str) -> List[str]:
    text = " ".join((text or "").split())
    if not text:
        return []

    patterns = [
        r"(?:tôi|mình|em|anh|chị)\s+(?:tên|là)\s+([^,.!?]{2,60})",
        r"(?:gọi|hãy gọi)\s+(?:tôi|mình|em|anh|chị)\s+(?:là|bằng)\s+([^,.!?]{2,60})",
        r"(?:tôi|mình|em|anh|chị)\s+(?:thích|muốn|ưu tiên|hay)\s+([^,.!?]{2,90})",
        r"(?:tôi|mình|em|anh|chị)\s+(?:không thích|không muốn)\s+([^,.!?]{2,90})",
        r"(?:giọng|cách trả lời|phong cách)\s+(?:tôi|mình|em|anh|chị)?\s*(?:muốn|thích|ưu tiên)?\s*([^,.!?]{2,90})",
    ]
    facts = []
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            value = match.group(0).strip(" .,!?:;")
            if len(value) >= 6:
                facts.append(value)
    return facts[:5]


def remember_turn(
    user_text: str,
    assistant_text: str = "",
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> None:
    key = _session_key(user_id, session_id)
    store = _load_store()
    session = store.setdefault("sessions", {}).setdefault(key, {"facts": [], "turns": []})

    facts = session.setdefault("facts", [])
    existing = {_normalize(fact) for fact in facts}
    for fact in _extract_user_facts(user_text):
        normalized = _normalize(fact)
        if normalized and normalized not in existing:
            facts.append(fact)
            existing.add(normalized)
    del facts[:-MAX_FACTS]

    turns = session.setdefault("turns", [])
    turns.append({
        "ts": _now(),
        "user": user_text,
        "assistant": assistant_text,
    })
    del turns[:-MAX_RECENT_TURNS]
    session["updated_at"] = _now()
    _save_store(store)


def _neutralize_legacy_assistant_name(text: str) -> str:
    """Replace the old assistant name only when returning memory to the model."""
    return re.sub(
        r"(?i)(?<![A-Za-z0-9_@])(?:xiaozhi|xiao\s+zhi)(?![A-Za-z0-9_@])",
        "Trợ lý giáo dục chính trị",
        str(text or ""),
    )


def get_memory_context(
    query: str,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    max_turns: int = 6,
) -> str:
    key = _session_key(user_id, session_id)
    store = _load_store()
    session = store.get("sessions", {}).get(key) or store.get("sessions", {}).get("default")
    if not session:
        return ""

    facts = session.get("facts", [])[-10:]
    turns = session.get("turns", [])[-MAX_RECENT_TURNS:]
    query_terms = {term for term in _normalize(query).split() if len(term) > 2}

    scored_turns = []
    for turn in turns:
        text = f"{turn.get('user', '')} {turn.get('assistant', '')}"
        terms = set(_normalize(text).split())
        overlap = len(query_terms.intersection(terms))
        recency = float(turn.get("ts", 0.0) or 0.0)
        scored_turns.append((overlap, recency, turn))
    scored_turns.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected_turns = [item[2] for item in scored_turns[:max_turns]]
    selected_turns.sort(key=lambda item: item.get("ts", 0.0))

    lines = []
    if facts:
        lines.append("Thông tin đã ghi nhớ về người dùng:")
        lines.extend(f"- {fact}" for fact in facts)
    if selected_turns:
        lines.append("Các lượt hội thoại liên quan gần đây:")
        for turn in selected_turns:
            if turn.get("user"):
                lines.append(f"- Người dùng: {turn['user']}")
            if turn.get("assistant"):
                assistant_text = _neutralize_legacy_assistant_name(turn["assistant"][:220])
                lines.append(f"  Trợ lý: {assistant_text}")
    return "\n".join(lines).strip()
