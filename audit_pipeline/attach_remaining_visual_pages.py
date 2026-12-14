#!/usr/bin/env python3
"""Attach the final manually checked/OCR-numbered source pages.

These are source-page links only. They do not certify all text or answers.
"""

import hashlib
from collections import Counter

from audit import QUESTIONS, ROOT, WORK, atomic_json, digest, read_json
from attach_visual_evidence import evidence_image


# Each locator is backed by a visible paper question marker or a directly
# inspected page. The stable ID protects against accidental row shifts.
PAGES = {
    "q0035_27895fe3": 9, "q0050_856fbed3": 14,
    "q0051_ab8115b6": 14, "q0052_fc55856e": 15,
    "q0250_10fa891c": 18, "q0295_6b6b995f": 11,
    "q0455_588a1acd": 22, "q0536_0e912664": 5,
    "q0564_8ab28f8c": 14, "q0580_7ffd3422": 19,
    "q0581_4b374d4c": 20, "q0818_9c4a291c": 10,
    "q0901_f513cf17": 38, "q1392_395213bd": 19,
    "q1406_87b88208": 26, "q1426_5487c290": 39,
    "q1427_8b814da4": 39,
}


def attach() -> None:
    questions = read_json(QUESTIONS)
    sources = read_json(ROOT / "audit_pipeline" / "paper_sources.json")
    report_path = WORK / "visual_evidence_report.json"
    report = read_json(report_path)
    by_id = {row["id"]: row for row in report["records"]}
    if {qid for qid, row in by_id.items() if row["status"] == "page_locator_unresolved"} != set(PAGES):
        raise RuntimeError("Remaining visual question IDs changed; re-audit before attaching")
    applied = set()
    for index, question in enumerate(questions):
        paper_id = question["paper_id"]
        qid = f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"
        if qid not in PAGES:
            continue
        if question.get("source_image_path"):
            raise RuntimeError(f"Image already attached: {qid}")
        pdf_relative = sources[paper_id]
        pdf = ROOT / pdf_relative
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        page = PAGES[qid]
        image = evidence_image(paper_id, pdf, sha, page)
        question.update({"source_pdf_path": pdf_relative, "source_pdf_sha256": sha,
                         "source_page": page, "source_image_path": image,
                         "source_image_status": "paper_question_number_or_direct_visual_check_text_not_fully_verified"})
        by_id[qid].update({"status": "numbered_or_visually_checked_page_attached",
                          "page": page, "image": image})
        applied.add(qid)
    if applied != set(PAGES):
        raise RuntimeError(f"Not all page images were attached: {set(PAGES)-applied}")
    backup = WORK / "reconstruction" / f"Q_before_remaining_visual_{digest(read_json(QUESTIONS))[:12]}.json"
    atomic_json(backup, read_json(QUESTIONS))
    atomic_json(QUESTIONS, questions)
    report["new_images_attached"] += len(applied)
    report["unresolved_page_locators"] = 0
    report["total_visual_images_present"] = report["total_visual_cues"]
    report["statuses"] = dict(Counter(row["status"] for row in report["records"]))
    atomic_json(report_path, report)
    print(f"Attached {len(applied)} remaining detected visual-cue source pages")
    print("All 126 detected visual-cue records now have an image path; text/answer audit is still open")


if __name__ == "__main__":
    attach()
