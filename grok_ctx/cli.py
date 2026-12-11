"""Command line for the local context service.

Examples:

    python -m grok_ctx.cli "HL-01 濾網多久要換"
    python -m grok_ctx.cli "HL-01 濾網多久要換" --budget 400 --json
    python -m grok_ctx.cli --expand rag:product:HL-01#1
    python -m grok_ctx.cli --search "配送" --json
    python -m grok_ctx.cli --ask "配送要多久"
"""
from __future__ import annotations

import argparse
import json
import sys

from . import answering, context, store


def _print_json(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="grok-ctx command line")
    parser.add_argument("query", nargs="?", default="", help="search phrase")
    parser.add_argument("--budget", type=int, default=context.DEFAULT_BUDGET,
                        help="character budget for the context block")
    parser.add_argument("--expand", metavar="REF", default="",
                        help="expand mem:<id> or rag:<doc_id>#<n>")
    parser.add_argument("--search", action="store_true",
                        help="show raw search hits instead of the context block")
    parser.add_argument("--ask", action="store_true",
                        help="ask the model using the local context")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    if args.expand:
        text = context.expand(args.expand)
        if args.json:
            _print_json({"ref": args.expand, "chars": len(text), "text": text})
        else:
            print(text)
        return 0

    if not args.query:
        parser.error("give a query, or use --expand")

    if args.search:
        hits = store.search(args.query, k=5)
        if args.json:
            _print_json({"query": args.query, "count": len(hits),
                         "results": hits})
        else:
            for hit in hits:
                print("- %s｜%s  score=%.3f" % (hit.get("title", ""),
                                                hit.get("url", ""),
                                                hit.get("score", 0.0)))
        return 0

    if args.ask:
        try:
            result = answering.answer(args.query, args.budget)
        except Exception as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 2
        if args.json:
            _print_json(result)
        else:
            print(result["answer"])
            for source in result["sources"]:
                print("source: %s  %s" % (source.get("ref", ""),
                                          source.get("url", "")))
        return 0

    text = context.ctx(args.query, args.budget)
    if args.json:
        _print_json({"query": args.query, "budget": args.budget,
                     "chars": len(text), "text": text})
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
