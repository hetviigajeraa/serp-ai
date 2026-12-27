"""python -m app.knowledge.cli ingest | eval [--db] [--k 5] | search "query" """
from __future__ import annotations

import argparse
import json

from app.knowledge.service import get_knowledge


def main() -> None:
    ap = argparse.ArgumentParser(prog="app.knowledge.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ingest")
    e = sub.add_parser("eval")
    e.add_argument("--db", action="store_true", help="evaluate against pgvector instead of the in-memory index")
    e.add_argument("--k", type=int, default=5)
    e.add_argument("--embedder", choices=["minilm", "hashing"], default=None)
    s = sub.add_parser("search")
    s.add_argument("query")
    a = ap.parse_args()
    kb = get_knowledge()
    if a.cmd == "ingest":
        print(json.dumps(kb.ingest(), indent=2))
    elif a.cmd == "eval":
        print(json.dumps(kb.evaluate(a.k, a.embedder, a.db), indent=2))
    else:
        print(json.dumps(kb.search(a.query), indent=2))


if __name__ == "__main__":
    main()
