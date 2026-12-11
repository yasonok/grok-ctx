"""Local corpus: demo data loading plus a simple keyword retriever.

The retriever is deliberately plain: token overlap, a boost for exact code or
model matches, and an optional field filter. No vector database, no embedding
model, no network access.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .demo_corpus import DEMO_CORPUS

# Document types that stay hidden unless the caller asks for them.
HIDDEN_DOC_TYPES = ("code", "fiction")

# Query words that mean "yes, show me code" / "yes, show me the story".
CODE_HINTS = re.compile(
    r"(code|script|function|class|bug|exception|traceback|api|deploy|compile|"
    r"程式|程式碼|代碼|腳本|原始碼|部署)",
    re.IGNORECASE,
)
FICTION_HINTS = re.compile(
    r"(story|novel|fiction|小說|故事|詩|篇章)", re.IGNORECASE
)

# Codes like HL-01, EQ-01, HLP-13.
CODE_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*[-_][A-Za-z0-9][A-Za-z0-9._-]*\b")

_ASCII_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9]*")
_CJK = re.compile(r"[\u4e00-\u9fff]{2,}")
_DIGITS = re.compile(r"\d{3,}")

# Words that carry no retrieval signal.
STOPWORDS = {
    "the", "and", "for", "with", "you", "can", "not", "all", "how", "what",
    "why", "this", "that", "from", "into", "have", "will", "are", "was",
    "請", "可以", "但是", "一下",
}


def as_int(value, default: int = 0) -> int:
    """Read a value as an integer, falling back to ``default``."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_corpus(path: Path | str | None = None) -> dict:
    """Read the bundled demo corpus, or a JSON file with the same shape."""
    if not path:
        return DEMO_CORPUS
    with open(Path(path), "r", encoding="utf-8") as handle:
        data = json.load(handle)
    data.setdefault("docs", [])
    data.setdefault("memories", [])
    return data


def tokens(text: str) -> set[str]:
    """Lowercase ASCII words plus CJK bigrams."""
    out: set[str] = set()
    for match in _ASCII_TOKEN.finditer(text or ""):
        word = match.group(0).lower()
        if len(word) >= 2 and word not in STOPWORDS:
            out.add(word)
    for match in _CJK.finditer(text or ""):
        run = match.group(0)
        for index in range(len(run) - 1):
            out.add(run[index:index + 2])
    return out


def code_keywords(query: str) -> list[str]:
    """Pull model / code style tokens out of a query."""
    found: list[str] = []
    for match in CODE_RE.finditer(query or ""):
        token = match.group(0).strip("-_.")
        if len(token) < 3 or token.lower() in STOPWORDS:
            continue
        if not any(ch.isdigit() for ch in token):
            continue
        if token not in found:
            found.append(token)
    for match in _DIGITS.finditer(query or ""):
        if match.group(0) not in found:
            found.append(match.group(0))
    return found


def _overlap(query_tokens: set[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    haystack = tokens(text)
    if not haystack:
        return 0.0
    hits = len(query_tokens & haystack)
    if not hits:
        return 0.0
    return hits / (len(query_tokens) ** 0.5)


def _exact_code_hit(codes: list[str], doc: dict) -> bool:
    """True when a code appears in an identity field of the document."""
    fields = " ".join(
        str(doc.get(field) or "")
        for field in ("doc_id", "title", "url", "text")
    ).lower()
    return any(code.lower() in fields for code in codes)


def _matches_filters(doc: dict, filters: dict | None) -> bool:
    for key, value in (filters or {}).items():
        if key not in ("source", "doc_type", "category"):
            continue
        actual = str(doc.get(key) or "")
        wanted = value if isinstance(value, (list, tuple, set)) else [value]
        if actual not in [str(item) for item in wanted]:
            return False
    return True


def search(query: str, k: int = 5, filters: dict | None = None,
           include_code: bool = False, include_fiction: bool = False,
           corpus: dict | None = None) -> list[dict]:
    """Return scored document chunks, best first.

    Every hit carries text, title, url and score, plus the reference id used
    by /expand.
    """
    data = corpus if corpus is not None else load_corpus()
    query = (query or "").strip()
    if not query:
        return []

    query_tokens = tokens(query)
    codes = code_keywords(query)
    want_code = include_code or bool(CODE_HINTS.search(query))
    want_fiction = include_fiction or bool(FICTION_HINTS.search(query))

    hits: list[dict] = []
    for doc in data.get("docs", []):
        doc_type = str(doc.get("doc_type") or "")
        if doc_type in HIDDEN_DOC_TYPES:
            if doc_type == "code" and not want_code:
                continue
            if doc_type == "fiction" and not want_fiction:
                continue
        if not _matches_filters(doc, filters):
            continue

        body = str(doc.get("text") or "")
        title = str(doc.get("title") or "")
        score = 1.4 * _overlap(query_tokens, title) + _overlap(query_tokens, body)
        exact = _exact_code_hit(codes, doc)
        if exact:
            score += 6.0
        if score <= 0:
            continue

        hit = dict(doc)
        hit["score"] = round(score, 4)
        hit["exact"] = exact
        hits.append(hit)

    hits.sort(key=lambda item: (-item["score"], str(item.get("doc_id"))))
    return hits[: max(0, int(k))]


def search_memories(query: str, limit: int = 8,
                    corpus: dict | None = None) -> list[dict]:
    """Return memory notes ranked by token overlap."""
    data = corpus if corpus is not None else load_corpus()
    query = (query or "").strip()
    if not query:
        return []
    query_tokens = tokens(query)
    codes = code_keywords(query)

    scored: list[dict] = []
    for memory in data.get("memories", []):
        text = str(memory.get("text") or "")
        score = _overlap(query_tokens, text)
        if codes and any(code.lower() in text.lower() for code in codes):
            score += 4.0
        if score <= 0:
            continue
        item = dict(memory)
        item["score"] = round(score, 4)
        scored.append(item)
    scored.sort(key=lambda item: -item["score"])
    return scored[: max(0, int(limit))]


def expand(ref: str, corpus: dict | None = None) -> str:
    """Return the full text behind a reference.

    Reference format: ``mem:<id>`` or ``rag:<doc_id>#<chunk_index>``.
    """
    data = corpus if corpus is not None else load_corpus()
    ref = (ref or "").strip()
    if not ref:
        return "empty reference"

    if ref.startswith("mem:"):
        mem_id = ref[4:].strip()
        for memory in data.get("memories", []):
            if str(memory.get("id")) == mem_id:
                return str(memory.get("text") or "")
        return f"memory not found: {mem_id}"

    if ref.startswith("rag:"):
        body = ref[4:]
        doc_id, _, index = body.rpartition("#")
        if not doc_id:
            return f"bad reference format: {ref}"
        chunk = as_int(index) if index else 0
        for doc in data.get("docs", []):
            if str(doc.get("doc_id")) == doc_id and \
                    as_int(doc.get("chunk_index")) == chunk:
                return str(doc.get("text") or "")
        return f"document chunk not found: {ref}"

    return f"unsupported reference format: {ref}"


def reference_for(doc: dict) -> str:
    """The /expand reference of a document chunk."""
    return "rag:%s#%s" % (doc.get("doc_id", ""), doc.get("chunk_index", 0))


def reference_for_memory(memory: dict) -> str:
    """The /expand reference of a memory note."""
    return "mem:%s" % memory.get("id", "")
