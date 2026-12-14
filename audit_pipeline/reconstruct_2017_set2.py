#!/usr/bin/env python3
"""Create a 65-item image-authoritative draft for missing 2017 CS Session 2.

OCR is searchable help, not a certified transcription. This script never
inserts its draft into Q.json while original wording/choices remain unchecked.
"""

import hashlib
import re
import shutil
from collections import Counter
from pathlib import Path

from audit import ROOT, WORK, atomic_json, read_json


PAPER_ID = "GATE_CS_2017_2"
PDF = ROOT / "pdf" / "GATE2017-Set-2_compressed.pdf"
KEY = Path(__file__).with_name("answer_keys") / f"{PAPER_ID}.json"
MARKER = re.compile(r"^Question Number\s*:\s*(\d{1,2})$", re.I)
MARGIN = re.compile(r"^Correct\s*:\s*\d+\s+Wrong\s*:", re.I)


def reconstruct() -> Path:
    key = read_json(KEY)
    if len(key["answers"]) != 65:
        raise RuntimeError("2017 Set 2 key must contain exactly 65 entries")
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    ocr_dir = WORK / "ocr" / f"{PAPER_ID}_{sha[:12]}_180dpi"
    summary = read_json(ocr_dir / "ocr_summary.json")
    if summary["pages_ocr_complete"] != summary["pages_total"] or summary["pages_total"] != 25:
        raise RuntimeError("2017 Set 2 OCR is incomplete")
    sections = {}
    page_by_number = {}
    for item in summary["pages"]:
        page = item["page"]
        saved = read_json(Path(item["ocr_json"]))
        current = None
        for line in saved["reading_order_lines"]:
            content = line["text"].strip()
            match = MARKER.fullmatch(content)
            if match:
                number = int(match.group(1))
                if number in sections:
                    raise RuntimeError(f"Repeated paper question number {number}")
                sections[number] = []
                page_by_number[number] = page
                current = number
            elif current is not None and content and not MARGIN.match(content):
                sections[current].append(content)
    if set(sections) != set(range(1, 66)):
        raise RuntimeError(f"Paper OCR lacks unique 1–65 markers: {sorted(set(range(1,66))-set(sections))}")
    assets = ROOT / "assets" / "source_pages" / PAPER_ID / sha[:12]
    assets.mkdir(parents=True, exist_ok=True)
    for page in range(1, 26):
        source = ocr_dir / f"page_{page:03d}.png"
        target = assets / source.name
        if not source.is_file():
            raise RuntimeError(f"Missing rendered source page {source}")
        if target.exists():
            if hashlib.sha256(target.read_bytes()).digest() != hashlib.sha256(source.read_bytes()).digest():
                raise RuntimeError(f"Source image collision {target}")
        else:
            shutil.copy2(source, target)
    records = []
    for number in range(1, 66):
        key_value = key["answers"][number - 1]
        is_mcq = bool(re.fullmatch("[A-D]", key_value))
        section = "CS" if number <= 55 else "GA"
        marks = (1 if number <= 25 else 2) if section == "CS" else (1 if number <= 60 else 2)
        page = page_by_number[number]
        lines = sections[number]
        # Do not represent OCR's scrambled math/tables/options as ground truth.
        search_text = "\n".join(lines)
        records.append({
            "year": 2017, "file_name": PDF.name, "paper_id": PAPER_ID,
            "subject": None, "topic": None, "micro_topic": None,
            "source_section": section, "question_number": number,
            "question_text": f"Original GATE 2017 CS Set 2 question {number}; see the attached source image for exact wording and options.",
            "question_type": "MCQ" if is_mcq else "NAT", "choices": [],
            "answer": f"({key_value})" if is_mcq else key_value.replace(":", " to "),
            "answer_key_value": key_value, "answer_key_url": key["source_url"],
            "answer_key_status": key["source_status"], "marks": marks,
            "negative_marks": round(marks / 3, 2) if is_mcq else 0,
            "is_shared_question": False,
            "source_pdf_path": PDF.relative_to(ROOT).as_posix(),
            "source_pdf_sha256": sha, "source_page": page,
            "source_image_path": (assets / f"page_{page:03d}.png").relative_to(ROOT).as_posix(),
            "source_ocr_text": search_text,
            "source_evidence_status": "image_is_original_question_ocr_and_choices_need_transcription",
        })
    output = WORK / "reconstruction" / f"{PAPER_ID}_candidates.json"
    atomic_json(output, records)
    print(f"Saved {len(records)} image-authoritative draft records to {output}")
    print(f"Question types: {dict(Counter(row['question_type'] for row in records))}")
    print("Q.json unchanged; exact text/choices still require image-by-image transcription")
    return output


if __name__ == "__main__":
    reconstruct()
