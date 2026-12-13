"""Knowledge Base search, duplicate detection, and continuous learning tools."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.models import Case, KnowledgeEntry
from backend.tools.registry import ToolRegistry, ToolSpec

STOPWORDS = {
    "the", "is", "are", "not", "to", "a", "an", "of", "for", "and", "or",
    "in", "on", "we", "need", "very", "after", "please", "fix", "this", "showing",
}


def _tokens(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9_]+", text.lower()))
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def tool_search_kb(db: Session, query: str, **_: Any) -> dict[str, Any]:
    q_tokens = _tokens(query)
    entries = db.query(KnowledgeEntry).filter(KnowledgeEntry.is_active.is_(True)).all()
    scored = []
    for e in entries:
        tags = json.loads(e.tags_json or "[]")
        e_tokens = _tokens(f"{e.title} {e.summary} {e.content} {' '.join(tags)}")
        overlap = len(q_tokens & e_tokens)
        if overlap > 0:
            scored.append(
                {
                    "id": e.id,
                    "kind": e.kind,
                    "title": e.title,
                    "summary": e.summary,
                    "content": e.content[:400],
                    "conflict_note": e.conflict_note,
                    "score": overlap,
                }
            )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return {"ok": True, "hits": scored[:5]}


def tool_check_duplicates(db: Session, case_id: str | None, text: str, **_: Any) -> dict[str, Any]:
    q_tokens = _tokens(text)
    if not q_tokens:
        return {"ok": True, "candidates": []}
    cases = db.query(Case).filter(Case.id != (case_id or "")).all()
    candidates = []
    for c in cases:
        desc_tokens = _tokens(c.description)
        title_tokens = _tokens(c.title)
        j_desc = len(q_tokens & desc_tokens) / max(1, len(q_tokens | desc_tokens)) if desc_tokens else 0.0
        j_title = len(q_tokens & title_tokens) / max(1, len(q_tokens | title_tokens)) if title_tokens else 0.0
        jaccard = max(j_desc, j_title)
        if jaccard >= 0.42:
            candidates.append(
                {
                    "case_id": c.id,
                    "title": c.title,
                    "status": c.status,
                    "classification": c.classification,
                    "similarity": round(jaccard, 2),
                }
            )
    candidates.sort(key=lambda x: x["similarity"], reverse=True)
    return {"ok": True, "candidates": candidates[:3]}


def tool_record_learning(
    db: Session,
    case_id: str | None,
    kind: str,
    title: str,
    summary: str,
    content: str,
    tags: list[str] | None = None,
    **_: Any,
) -> dict[str, Any]:
    entry = KnowledgeEntry(
        id=f"KB-{uuid.uuid4().hex[:8].upper()}",
        kind=kind,
        title=title,
        summary=summary,
        content=content,
        tags_json=json.dumps(tags or []),
        source_case_id=case_id,
        is_active=True,
    )
    db.add(entry)
    db.commit()
    return {"ok": True, "kb_id": entry.id}


def register_knowledge_tools(registry: ToolRegistry) -> None:
    registry.register(
        ToolSpec(
            name="search_kb",
            description="Search historical PRDs, resolved bugs, org business/compliance rules, and AI feedback corrections.",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            permission="tool:search_kb",
            fn=tool_search_kb,
        )
    )
    registry.register(
        ToolSpec(
            name="check_duplicates",
            description="Check whether an incoming request duplicates an existing or previously resolved case.",
            parameters={
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
            permission="tool:check_duplicates",
            fn=tool_check_duplicates,
        )
    )
    registry.register(
        ToolSpec(
            name="record_learning",
            description="Persist a resolved bug root cause, decision, or rule into the Knowledge Base.",
            parameters={
                "type": "object",
                "properties": {
                    "kind": {"type": "string"},
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "content": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["kind", "title", "summary", "content"],
            },
            permission="tool:record_learning",
            fn=tool_record_learning,
        )
    )
