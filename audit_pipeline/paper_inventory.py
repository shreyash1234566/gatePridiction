#!/usr/bin/env python3
"""Inspect candidate local paper files without treating filenames as proof."""

import hashlib
from itertools import combinations
from pathlib import Path

from audit import QUESTIONS, ROOT, WORK, atomic_json, read_json
from source_verify import pdf_candidates, select_source_match
from pypdf import PdfReader


SOURCES = Path(__file__).with_name("paper_sources.json")


def inventory() -> dict:
    questions = read_json(QUESTIONS)
    by_paper = {}
    for question in questions:
        by_paper.setdefault(question["paper_id"], []).append(question)
    paths = read_json(SOURCES)
    if set(by_paper) - set(paths):
        raise SystemExit(f"Papers in Q.json lack source mapping: {sorted(set(by_paper)-set(paths))}")
    text_sets = {paper_id: {question.get("question_text", "").strip()
                            for question in records if question.get("question_text", "").strip()}
                 for paper_id, records in by_paper.items()}
    collisions = [{"paper_ids": [left, right], "shared_question_texts": len(text_sets[left] & text_sets[right])}
                  for left, right in combinations(sorted(text_sets), 2)
                  if len(text_sets[left] & text_sets[right]) >= 10]
    rows = []
    for paper_id, relative in paths.items():
        pdf = (ROOT / relative).resolve()
        if not pdf.is_relative_to(ROOT.resolve()) or not pdf.is_file():
            raise SystemExit(f"Mapped PDF missing or outside workspace: {paper_id} / {relative}")
        reader = PdfReader(str(pdf))
        pages_with_text = sum(bool((page.extract_text() or "").strip()) for page in reader.pages)
        candidates = pdf_candidates(pdf)
        sample = by_paper.get(paper_id, [])[:10]
        scores = [select_source_match(question, candidates) for question in sample]
        matches = sum(score >= 0.95 and options for _, score, _, _, options in scores)
        if paper_id not in by_paper:
            status = "paper_present_but_all_65_questions_absent_from_dataset"
        elif not candidates:
            status = "requires_ocr_or_different_pdf"
        elif not matches:
            status = "possible_mapping_mismatch_or_text_extraction_failure"
        else:
            status = "candidate_requires_full_source_review"
        rows.append({
            "paper_id": paper_id,
            "local_pdf": str(pdf),
            "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            "pdf_pages": len(reader.pages),
            "extractable_text_pages": pages_with_text,
            "numbered_question_candidates": len(candidates),
            "dataset_records": len(by_paper.get(paper_id, [])),
            "sample_exactish_matches": matches,
            "sample_size": len(sample),
            "identity_status": status,
        })
    return {"papers": rows, "dataset_paper_collisions": collisions}


if __name__ == "__main__":
    result = inventory()
    atomic_json(WORK / "paper_inventory.json", result)
    for row in result["papers"]:
        print(f"{row['paper_id']}: {row['dataset_records']} rows; "
              f"{row['extractable_text_pages']}/{row['pdf_pages']} text pages; "
              f"{row['sample_exactish_matches']}/{row['sample_size']} sample matches")
    print(f"Cross-paper dataset collisions: {result['dataset_paper_collisions']}")
    print("Candidate only: no PDF identity or full question transcription is certified by this report.")
