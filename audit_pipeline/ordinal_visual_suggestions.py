#!/usr/bin/env python3
"""Suggest visual-page links using proven paper order and numbered PDF marks."""

from collections import Counter, defaultdict
from pathlib import Path

from audit import ROOT, WORK, atomic_json, read_json
from source_verify import pdf_candidates


SPLIT = {
    "GATE_CS_2014_1", "GATE_CS_2014_2", "GATE_CS_2014_3",
    "GATE_CS_2015_1", "GATE_CS_2015_2", "GATE_CS_2015_3",
    "GATE_CS_2016_1", "GATE_CS_2016_B", "GATE_CS_2018_3",
    "GATE_CS_2019_2", "GATE_CS_2020", "GATE_CS_2021_1",
    "GATE_CS_2021_2",
}


def main() -> None:
    questions = read_json(ROOT / "Q.json")
    paths = read_json(Path(__file__).with_name("paper_sources.json"))
    visual = read_json(WORK / "visual_evidence_report.json")
    unresolved = {row["id"] for row in visual["records"]
                  if row["status"] == "page_locator_unresolved"}
    by_paper = defaultdict(list)
    for index, row in enumerate(questions):
        by_paper[row["paper_id"]].append((index, row))
    from audit import digest
    suggestions = []
    for paper_id, group in by_paper.items():
        pdf = ROOT / paths[paper_id]
        candidates = pdf_candidates(pdf)
        for ordinal, (index, row) in enumerate(group, 1):
            qid = f"q{index + 1:04d}_{digest([paper_id, row.get('question_text')])[:8]}"
            if qid not in unresolved:
                continue
            number = ordinal if paper_id not in SPLIT or ordinal <= 10 else ordinal - 10
            all_pages = sorted({page for page, body in candidates.get(number, [])
                                if len(body.strip()) > 30 and not body.strip().lower().startswith("carry ")})
            if paper_id in SPLIT and number <= 10 and all_pages:
                page = all_pages[0] if ordinal <= 10 else all_pages[-1]
                reason = "split_section_first_or_last_numbered_occurrence"
            elif len(all_pages) == 1:
                page = all_pages[0]
                reason = "unique_numbered_question_page"
            else:
                page = None
                reason = "no_unique_numbered_question_page"
            suggestions.append({"id": qid, "paper_id": paper_id,
                                "ordinal": ordinal, "expected_number": number,
                                "page_candidates": all_pages,
                                "suggested_page": page, "reason": reason,
                                "stem": row.get("question_text", "")[:140]})
    output = WORK / "ordinal_visual_suggestions.json"
    atomic_json(output, {"count": len(suggestions),
                         "reasons": dict(Counter(x["reason"] for x in suggestions)),
                         "records": suggestions})
    print(f"Saved {len(suggestions)} suggestions: {dict(Counter(x['reason'] for x in suggestions))}")
    print(output)


if __name__ == "__main__":
    main()
