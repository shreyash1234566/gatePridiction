#!/usr/bin/env python3
"""Attach only PDF pages identified by the paper's actual question number."""

import hashlib

from audit import QUESTIONS, ROOT, WORK, atomic_json, digest, read_json
from attach_visual_evidence import evidence_image


def apply() -> None:
    questions = read_json(QUESTIONS)
    sources = read_json(ROOT / "audit_pipeline" / "paper_sources.json")
    suggestions = read_json(WORK / "ordinal_visual_suggestions.json")
    report_path = WORK / "visual_evidence_report.json"
    report = read_json(report_path)
    by_id = {row["id"]: row for row in suggestions["records"]}
    report_by_id = {row["id"]: row for row in report["records"]}
    applied = 0
    for index, question in enumerate(questions):
        paper_id = question["paper_id"]
        qid = f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"
        suggestion = by_id.get(qid)
        if not suggestion or suggestion["suggested_page"] is None:
            continue
        if question.get("source_image_path"):
            raise RuntimeError(f"Refusing to replace existing image for {qid}")
        pdf_relative = sources[paper_id]
        pdf = ROOT / pdf_relative
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        page = suggestion["suggested_page"]
        image = evidence_image(paper_id, pdf, sha, page)
        question["source_pdf_path"] = pdf_relative
        question["source_pdf_sha256"] = sha
        question["source_page"] = page
        question["source_image_path"] = image
        question["source_image_status"] = "numbered_pdf_page_matched_to_dataset_order_text_not_fully_verified"
        report_by_id[qid].update({"status": "numbered_pdf_page_attached",
                                 "page": page, "image": image,
                                 "numbering_reason": suggestion["reason"]})
        applied += 1
    if applied != 58:
        raise RuntimeError(f"Expected 58 unambiguous numbered-page links; found {applied}")
    backup = WORK / "reconstruction" / "Q_before_numbered_visual_pages.json"
    if backup.exists() and read_json(backup) != read_json(QUESTIONS):
        raise RuntimeError("Existing checkpoint differs from current Q.json")
    atomic_json(backup, read_json(QUESTIONS))
    atomic_json(QUESTIONS, questions)
    report["new_images_attached"] += applied
    report["unresolved_page_locators"] -= applied
    report["statuses"] = dict(__import__("collections").Counter(row["status"] for row in report["records"]))
    atomic_json(report_path, report)
    print(f"Attached {applied} numbered-paper source-page images; unresolved visual cues: {report['unresolved_page_locators']}")


if __name__ == "__main__":
    apply()
