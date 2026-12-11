"""Answer a question with the local corpus as the only source of truth."""
from __future__ import annotations

from . import context, grok

NOT_FOUND = "The local corpus has no material about this topic."

SYSTEM_PROMPT = (
    "You answer questions using only the CONTEXT block below.\n"
    "Rules:\n"
    "- If the context does not contain the answer, say plainly that the "
    "material was not found. Do not guess.\n"
    "- Keep every number, condition and code exactly as the context states it.\n"
    "- End the answer with the reference ids you used, for example [rag:...]."
)


def answer(query: str, budget: int = context.DEFAULT_BUDGET,
           chat_fn=None, corpus: dict | None = None) -> dict:
    """Build a context block and let the model answer from it."""
    text = context.ctx(query, budget, corpus=corpus)
    sources = context.sources_for(text, corpus=corpus)
    if not sources:
        return {"answer": NOT_FOUND, "context": text, "sources": [],
                "used_api": False}

    if chat_fn is None:
        chat_fn = grok.chat
    prompt = "CONTEXT:\n%s\n\nQUESTION: %s" % (text, query)
    reply = chat_fn([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ])
    return {"answer": reply, "context": text, "sources": sources,
            "used_api": True}
