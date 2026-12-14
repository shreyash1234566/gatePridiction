#!/usr/bin/env python3
"""Checkpoint source-text checks paper by paper; stop on first hard error."""

import argparse
from pathlib import Path

from audit import QUESTIONS, ROOT, read_json
from source_verify import verify


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-id", help="Check only this paper ID")
    args = parser.parse_args()
    paths = read_json(Path(__file__).with_name("paper_sources.json"))
    present = {row["paper_id"] for row in read_json(QUESTIONS)}
    if args.paper_id and args.paper_id not in paths:
        parser.error(f"Unknown paper ID: {args.paper_id}")
    for paper_id, relative in paths.items():
        if args.paper_id and paper_id != args.paper_id:
            continue
        if paper_id not in present:
            print(f"MISSING PAPER GROUP: {paper_id}: {relative}; no Q.json records to verify", flush=True)
            continue
        pdf = (ROOT / relative).resolve()
        if not pdf.is_relative_to(ROOT.resolve()):
            raise SystemExit(f"PDF path escapes workspace: {relative}")
        print(f"Checking {paper_id}: {relative}", flush=True)
        verify(paper_id, pdf, 0.95)


if __name__ == "__main__":
    main()
