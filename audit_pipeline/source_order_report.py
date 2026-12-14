#!/usr/bin/env python3
"""Report whether paper-order numbering agrees with high-confidence PDF links."""

from collections import Counter

from audit import AUTO_REGISTRY, QUESTIONS, digest, read_json


def main() -> None:
    questions = read_json(QUESTIONS)
    automatic = read_json(AUTO_REGISTRY)
    groups = {}
    for index, row in enumerate(questions):
        groups.setdefault(row["paper_id"], []).append((index, row))
    print("paper_id | anchors | global matches | split matches | page reversals")
    for paper_id, rows in groups.items():
        anchors = []
        for ordinal, (index, row) in enumerate(rows, 1):
            qid = f"q{index + 1:04d}_{digest([paper_id, row.get('question_text')])[:8]}"
            source = automatic.get(qid, {})
            if source.get("source_text_verified") and source.get("source_similarity", 0) >= 0.95:
                anchors.append((ordinal, source.get("question_number"), source.get("source_page")))
        global_matches = sum(number == ordinal for ordinal, number, page in anchors)
        split_matches = sum(number == (ordinal if ordinal <= 10 else ordinal - 10)
                            for ordinal, number, page in anchors)
        reversals = sum(b[2] < a[2] for a, b in zip(anchors, anchors[1:])
                        if a[2] is not None and b[2] is not None)
        print(f"{paper_id} | {len(anchors)} | {global_matches} | {split_matches} | {reversals}")


if __name__ == "__main__":
    main()
