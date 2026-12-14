#!/usr/bin/env python3
"""Inspect numbering and OCR suggestions for visual questions still unlinked."""

import re
from collections import defaultdict

from audit import QUESTIONS, WORK, read_json


NUMBER = re.compile(r"(?:Q\.\s*(?:NO\.)?|Question Number\s*:)\s*(\d{1,2})", re.I)
SPLIT = {"GATE_CS_2015_1", "GATE_CS_2015_2", "GATE_CS_2015_3",
         "GATE_CS_2020", "GATE_CS_2021_1", "GATE_CS_2021_2"}


def main() -> None:
    report = read_json(WORK / "visual_evidence_report.json")
    questions = read_json(QUESTIONS)
    groups = defaultdict(list)
    for index, row in enumerate(questions):
        groups[row["paper_id"]].append(index)
    for row in report["records"]:
        if row["status"] != "page_locator_unresolved":
            continue
        index = int(row["id"][1:5]) - 1
        question = questions[index]
        paper_id = question["paper_id"]
        ordinal = groups[paper_id].index(index) + 1
        number = ordinal if paper_id not in SPLIT or ordinal <= 10 else ordinal - 10
        markers = []
        for summary_path in (WORK / "ocr").glob(f"{paper_id}_*/ocr_summary.json"):
            summary = read_json(summary_path)
            for page in summary["pages"]:
                if number in [int(match.group(1)) for text in page["question_markers"]
                              if (match := NUMBER.search(text))]:
                    markers.append(page["page"])
        print(f"{row['id']} {paper_id} ordinal={ordinal} number={number} "
              f"ocr_markers={markers} ocr_score={row.get('ocr_score')}")


if __name__ == "__main__":
    main()
