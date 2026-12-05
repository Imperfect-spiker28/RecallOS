"""Command-line interface for RecallOS."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .index import RecallIndex


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recallos",
        description="Local document ingestion, BM25 ranked search, and exact line-level source citations.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ing = sub.add_parser("ingest", help="Ingest a file or directory into the local SQLite index")
    p_ing.add_argument("path", help="File or directory to index")
    p_ing.add_argument("--db", default="recallos.db", help="SQLite index path (default: recallos.db)")
    p_ing.add_argument("--json", action="store_true", help="Emit JSON summary")

    p_q = sub.add_parser("query", help="Search indexed documents with source citations")
    p_q.add_argument("question", help="Search query")
    p_q.add_argument("--db", default="recallos.db", help="SQLite index path")
    p_q.add_argument("--top-k", type=int, default=5, help="Maximum number of cited hits (default: 5)")
    p_q.add_argument("--json", action="store_true", help="Emit JSON results")

    p_st = sub.add_parser("stats", help="Show index statistics")
    p_st.add_argument("--db", default="recallos.db", help="SQLite index path")
    p_st.add_argument("--json", action="store_true", help="Emit JSON stats")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    idx = RecallIndex(args.db)

    try:
        if args.command == "ingest":
            res = idx.ingest_path(args.path)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(
                    f"Indexed {res['files_indexed']} file(s), "
                    f"skipped {res['files_skipped']} unchanged, wrote {res['chunks_written']} chunk(s)."
                )
            return 0

        if args.command == "query":
            hits = idx.query(args.question, top_k=args.top_k)
            if args.json:
                print(
                    json.dumps(
                        {
                            "query": args.question,
                            "hits": [
                                {
                                    "score": h.score,
                                    "citation": h.citation,
                                    "source": h.source,
                                    "start_line": h.start_line,
                                    "end_line": h.end_line,
                                    "snippet": h.snippet,
                                }
                                for h in hits
                            ],
                        },
                        indent=2,
                    )
                )
            else:
                if not hits:
                    print("No matching citations found.")
                for i, h in enumerate(hits, start=1):
                    print(f"[{i}] score={h.score} source={h.citation}")
                    print(h.snippet)
                    print("-" * 40)
            return 0

        if args.command == "stats":
            st = idx.stats()
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                print(f"Documents: {st['documents']}, Chunks: {st['chunks']}, Unique terms: {st['unique_terms']}")
            return 0
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
