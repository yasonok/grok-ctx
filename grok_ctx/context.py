"""Build one budgeted context block out of memory notes and document chunks.

Rules kept here on purpose:

* default budget is 600 characters;
* document chunks are laid out first, memory notes may use at most 45 percent
  of what is left;
* at most three chunks and three notes survive;
* every line carries its own reference so a reader can pull the full text;
* codes such as ``HL-01`` are matched exactly and sorted to the front;
* code and fiction chunks are hidden unless the query asks for them;
* the query is length limited and results are cached for a short while.
"""
from __future__ import annotations

import re
import time

from . import store

DEFAULT_BUDGET = 600
MIN_BUDGET = 80
MAX_BUDGET = 4000

MEM_TOP = 3
MEM_MAX_CHARS = 120
RAG_TOP = 3
RAG_MAX_CHARS = 250

MEM_MIN_SCORE = 0.15
MEM_BUDGET_SHARE = 0.45

CACHE_TTL = 600
MAX_QUERY_LEN = 400

MEM_SECTION = "[記憶]"
DOC_SECTION = "[文件]"

_REF_RE = re.compile(r"〔(rag|mem):([^〕]+)〕")

_CACHE: dict[str, tuple[float, str]] = {}


def _trunc(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def _fit(lines: list[str], limit: int) -> list[str]:
    """Keep lines while they still fit into the character budget."""
    kept: list[str] = []
    used = 0
    for line in lines:
        cost = len(line) + 1
        if used + cost > limit:
            break
        kept.append(line)
        used += cost
    return kept


def collect_references(text: str) -> list[str]:
    """Pull every reference marker out of a context block."""
    return ["%s:%s" % (kind, ref) for kind, ref in _REF_RE.findall(text or "")]


def _format(memory_items: list[dict], doc_items: list[dict],
            budget: int) -> str:
    doc_lines: list[str] = []
    overhead = 0
    for doc in doc_items:
        title = str(doc.get("title") or "")
        url = str(doc.get("url") or "")
        source = "%s｜%s" % (title, url) if url else title
        ref = store.reference_for(doc)
        overhead += len(source) + len(ref) + 6
        doc_lines.append((source, str(doc.get("text") or ""), ref))

    per_text = 40
    if doc_lines:
        per_text = max(40, (budget - overhead) // len(doc_lines))
    rendered: list[str] = []
    for source, text, ref in doc_lines:
        rendered.append("- %s：%s〔%s〕" % (
            source, _trunc(text, min(per_text, RAG_MAX_CHARS)), ref))

    doc_part = _fit(rendered, max(0, budget - 6))
    doc_used = sum(len(line) + 1 for line in doc_part)

    mem_lines: list[str] = []
    for memory in memory_items:
        mem_lines.append("- %s｜%s〔%s〕" % (
            _trunc(str(memory.get("text") or ""), MEM_MAX_CHARS),
            str(memory.get("agent") or "assistant"),
            store.reference_for_memory(memory),
        ))
    mem_limit = min(int(budget * MEM_BUDGET_SHARE),
                    max(0, budget - doc_used - 8))
    mem_part = _fit(mem_lines, mem_limit)

    blocks: list[str] = []
    if mem_part:
        blocks.append(MEM_SECTION)
        blocks.extend(mem_part)
    if doc_part:
        if blocks:
            blocks.append("")
        blocks.append(DOC_SECTION)
        blocks.extend(doc_part)

    out = "\n".join(blocks).strip()
    if len(out) > budget:
        out = out[: max(0, budget - 1)].rstrip() + "…"
    return out


def ctx(query: str, budget: int = DEFAULT_BUDGET,
        corpus: dict | None = None) -> str:
    """Return the merged context block, never longer than ``budget``."""
    query = (query or "").strip()[:MAX_QUERY_LEN]
    if not query:
        return ""
    budget = max(MIN_BUDGET, min(int(budget), MAX_BUDGET))
    key = "%s|%s" % (budget, query)
    hit = _CACHE.get(key)
    now = time.time()
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]

    data = corpus if corpus is not None else store.load_corpus()
    memory_items = [
        item for item in store.search_memories(query, limit=MEM_TOP * 2,
                                               corpus=data)
        if item.get("score", 0) >= MEM_MIN_SCORE
    ][:MEM_TOP]
    doc_items = store.search(query, k=RAG_TOP, corpus=data)

    text = _format(memory_items, doc_items, budget)
    _CACHE[key] = (now, text)
    return text


def expand(ref: str, corpus: dict | None = None) -> str:
    """Full text behind a reference, see :func:`store.expand`."""
    return store.expand(ref, corpus=corpus)


def sources_for(text: str, corpus: dict | None = None) -> list[dict]:
    """Turn the reference markers of a context block into source records."""
    data = corpus if corpus is not None else store.load_corpus()
    out: list[dict] = []
    for ref in collect_references(text):
        kind, _, value = ref.partition(":")
        if kind == "rag":
            doc_id, _, index = value.rpartition("#")
            wanted = store.as_int(index)
            for doc in data.get("docs", []):
                if str(doc.get("doc_id")) == doc_id and \
                        store.as_int(doc.get("chunk_index")) == wanted:
                    out.append({"ref": ref, "title": doc.get("title", ""),
                                "url": doc.get("url", "")})
                    break
        else:
            for memory in data.get("memories", []):
                if str(memory.get("id")) == value:
                    out.append({"ref": ref, "title": "memory",
                                "url": memory.get("agent", "")})
                    break
    return out


def clear_cache() -> None:
    """Drop the in-process cache (used by tests)."""
    _CACHE.clear()
