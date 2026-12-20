import json
import os
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import networkx as nx


GRAPH_PATH = Path(__file__).resolve().parent / "data" / "tmp" / "property_graph_context.json"
DATAHOC_DIRS = [Path(__file__).resolve().parent / "data" / "datahoc", Path("datahoc")]
ROOT_DOCS = ["chinh_tri.md", "quan_su.md", "to_chuc_don_vi.md", "hau_can.md", "ky_thuat.md"]


def _normalize(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^\wÀ-ỹ]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _split_sections(text: str) -> Iterable[Tuple[str, str]]:
    current_title = "Tài liệu"
    buffer: List[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            if buffer:
                yield current_title, "\n".join(buffer).strip()
                buffer = []
            current_title = line.strip("# ").strip() or current_title
        else:
            buffer.append(line)
    if buffer:
        yield current_title, "\n".join(buffer).strip()


def _extract_entities(text: str) -> List[str]:
    candidates = set()
    patterns = [
        r"\b\d+\s*(?:thực chất|kiên định|đẩy mạnh|ngăn ngừa|chế độ|tiêu chuẩn|lời thề|nhiệm vụ)\b",
        r"\b(?:phong trào|chủ đề|huấn luyện|hạ sĩ quan|binh sĩ|báo chí|xem phim|quyết thắng)[\wÀ-ỹ\s]{0,45}",
        r"\b[A-ZÀ-Ỹ][\wÀ-ỹ]+(?:\s+[A-ZÀ-Ỹ][\wÀ-ỹ]+){1,5}\b",
        r"['\"]([^'\"]{4,90})['\"]",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.UNICODE):
            value = match.group(1) if match.lastindex else match.group(0)
            value = " ".join(value.split()).strip(" .,:;|")
            normalized = _normalize(value)
            if 4 <= len(value) <= 90 and len(normalized.split()) <= 10:
                candidates.add(value)
    return sorted(candidates, key=lambda item: (-len(item), item))[:20]


def _iter_documents() -> Iterable[Tuple[str, str]]:
    for filename in ROOT_DOCS:
        path = Path(filename)
        if path.exists():
            yield path.name, path.read_text(encoding="utf-8", errors="ignore")
    for datahoc_dir in DATAHOC_DIRS:
        if datahoc_dir.exists():
            for path in datahoc_dir.rglob("*.md"):
                yield str(path.relative_to(datahoc_dir)), path.read_text(encoding="utf-8", errors="ignore")


def build_property_graph(force: bool = False) -> Dict:
    if GRAPH_PATH.exists() and not force:
        try:
            return json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass

    graph = nx.Graph()
    section_count = 0
    for source, text in _iter_documents():
        for title, content in _split_sections(text):
            content = content.strip()
            if len(content) < 40:
                continue
            section_count += 1
            section_id = f"section:{section_count}"
            graph.add_node(section_id, type="section", title=title, source=source, content=content[:1800])
            graph.add_node(f"doc:{source}", type="document", title=source)
            graph.add_edge(section_id, f"doc:{source}", relation="IN_DOCUMENT")

            entities = _extract_entities(f"{title}\n{content}")
            for entity in entities:
                entity_id = f"entity:{_normalize(entity)}"
                graph.add_node(entity_id, type="entity", title=entity)
                graph.add_edge(section_id, entity_id, relation="MENTIONS")
            for left in entities[:12]:
                for right in entities[:12]:
                    if left >= right:
                        continue
                    graph.add_edge(f"entity:{_normalize(left)}", f"entity:{_normalize(right)}", relation="CO_OCCURS")

    data = nx.node_link_data(graph)
    GRAPH_PATH.parent.mkdir(parents=True, exist_ok=True)
    GRAPH_PATH.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def _load_graph() -> nx.Graph:
    data = build_property_graph(force=False)
    return nx.node_link_graph(data)


def get_graph_context(query: str, matches: Optional[List[dict]] = None, max_sections: int = 3) -> str:
    try:
        graph = _load_graph()
    except Exception:
        return ""

    query_norm = _normalize(query)
    if not query_norm:
        return ""

    seed_entities = []
    for node_id, attrs in graph.nodes(data=True):
        if attrs.get("type") != "entity":
            continue
        title = attrs.get("title", "")
        norm_title = _normalize(title)
        if norm_title and (norm_title in query_norm or any(term in norm_title for term in query_norm.split() if len(term) > 3)):
            seed_entities.append(node_id)

    if matches:
        match_text = _normalize(" ".join(f"{m.get('title', '')} {m.get('content', '')[:500]}" for m in matches[:3]))
        for node_id, attrs in graph.nodes(data=True):
            if attrs.get("type") == "entity" and _normalize(attrs.get("title", "")) in match_text:
                seed_entities.append(node_id)

    seen = set()
    ranked_sections = []
    for entity_id in seed_entities[:12]:
        if entity_id not in graph:
            continue
        for neighbor in graph.neighbors(entity_id):
            attrs = graph.nodes[neighbor]
            if attrs.get("type") != "section" or neighbor in seen:
                continue
            seen.add(neighbor)
            content = attrs.get("content", "")
            score = sum(1 for term in query_norm.split() if len(term) > 2 and term in _normalize(content))
            ranked_sections.append((score, attrs))

    ranked_sections.sort(key=lambda item: item[0], reverse=True)
    selected = [attrs for _, attrs in ranked_sections[:max_sections]]
    if not selected:
        return ""

    parts = ["## Ngữ cảnh Property Graph"]
    for attrs in selected:
        parts.append(f"### {attrs.get('title', 'Mục liên quan')} ({attrs.get('source', '')})\n{attrs.get('content', '')[:900]}")
    return "\n\n".join(parts).strip()
