#!/usr/bin/env python3
"""Locate Q.json stems in saved OCR geometry; results remain unverified."""

import argparse
from difflib import SequenceMatcher
from pathlib import Path

from audit import AUTO_REGISTRY, QUESTIONS, atomic_json, digest, read_json
from source_verify import words


def best_page_match(stem: str, pages: list[dict]) -> dict:
    expected = words(stem)[:28]
    if not expected:
        return {"page": None, "score": 0.0, "line": None, "matched_text": ""}
    best = {"page": None, "score": 0.0, "line": None, "matched_text": ""}
    for page in pages:
        lines = page["reading_order_lines"]
        for index, line in enumerate(lines):
            segment = []
            for following in lines[index:index + 8]:
                segment.extend(words(following["text"]))
                if len(segment) >= len(expected):
                    break
            score = SequenceMatcher(None, expected, segment[:len(expected)],
                                    autojunk=False).ratio()
            if score > best["score"]:
                best = {"page": page["page"], "score": round(score, 4),
                        "line": index, "y": line["y"],
                        "matched_text": " ".join(next_line["text"]
                                                 for next_line in lines[index:index + 3])[:300]}
    return best


def match(paper_id: str, summary_path: Path) -> Path:
    summary = read_json(summary_path)
    if summary["paper_id"] != paper_id or summary["pages_ocr_complete"] != summary["pages_total"]:
        raise SystemExit("OCR summary is incomplete or belongs to another paper")
    pages = [read_json(Path(item["ocr_json"])) for item in summary["pages"]]
    questions = [(index, q) for index, q in enumerate(read_json(QUESTIONS))
                 if q["paper_id"] == paper_id]
    rows = []
    automatic = read_json(AUTO_REGISTRY) if AUTO_REGISTRY.exists() else {}
    for ordinal, (index, question) in enumerate(questions, 1):
        found = best_page_match(question.get("question_text", ""), pages)
        qid = f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"
        image = pages[found["page"] - 1]["image"] if found["page"] else None
        status = ("ocr_low_similarity" if found["score"] < 0.75
                  else "unverified_ocr_locator")
        if rows and found["page"] is not None and rows[-1]["page"] is not None \
                and found["page"] < rows[-1]["page"]:
            status = "ocr_page_order_conflict"
        automatic.setdefault(qid, {}).update({
            "ocr_candidate_page": found["page"],
            "ocr_candidate_prefix_score": found["score"],
            "ocr_candidate_image": image,
            "ocr_evidence_status": status,
        })
        rows.append({"dataset_ordinal": ordinal, "question_text_start": question.get("question_text", "")[:150],
                     "id": qid, **found, "status": status})
        print(f"{paper_id} row {ordinal}/{len(questions)}: page={found['page']} "
              f"prefix_score={found['score']}", flush=True)
    target = summary_path.with_name("ocr_question_locations.json")
    atomic_json(target, {"paper_id": paper_id, "pdf_sha256": summary["pdf_sha256"],
                         "status": "ocr_locator_only_not_verified", "records": rows})
    atomic_json(AUTO_REGISTRY, automatic)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-id", required=True)
    parser.add_argument("--summary", required=True, type=Path)
    args = parser.parse_args()
    print(match(args.paper_id, args.summary))
