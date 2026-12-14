#!/usr/bin/env python3
"""Build a source-linked draft of 2016 CS Set 1; never overwrite Q.json."""

import hashlib
import re
import shutil
from collections import Counter
from pathlib import Path

from audit import ROOT, WORK, VISUAL, atomic_json, read_json
from source_verify import pdf_candidates


PAPER_ID = "GATE_CS_2016_1"
PDF = ROOT / "pdf" / "GATE2016-Set-1.pdf"
KEY = Path(__file__).with_name("answer_keys") / f"{PAPER_ID}.json"
OPTION = re.compile(r"(?<!\w)\(([A-D])\)")
TRAILER = re.compile(r"^(?:GATE\s*2016\b|CS\s*\(\s*Set\s*A\s*\)|END OF THE QUESTION PAPER)", re.I)
QUESTION_RANGE = re.compile(r"^Q\.\s*\d+\s*[–-]\s*Q\.\s*\d+\s+carry\b", re.I)


def clean(value: str) -> str:
    lines = []
    for raw in value.splitlines():
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if not line or TRAILER.match(line) or QUESTION_RANGE.match(line):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def parse_body(body: str, is_mcq: bool) -> tuple[str, list[str]]:
    body = clean(body)
    if not is_mcq:
        return body, []
    options = list(OPTION.finditer(body))
    if not options:
        return body, []
    stem = body[:options[0].start()].strip()
    choices = [body[match.start():options[index + 1].start() if index + 1 < len(options)
                    else len(body)].strip().replace("\n", " ")
               for index, match in enumerate(options)]
    return stem, choices


def reconstruct() -> Path:
    key = read_json(KEY)
    if len(key["ga"]) != 10 or len(key["cs"]) != 55:
        raise SystemExit("2016 Set 1 answer key must contain 10 GA and 55 CS entries")
    pdf_hash = hashlib.sha256(PDF.read_bytes()).hexdigest()
    candidates = pdf_candidates(PDF)
    ocr_images = WORK / "ocr" / f"{PAPER_ID}_{pdf_hash[:12]}_180dpi"
    if not ocr_images.is_dir():
        raise SystemExit("First run ocr_pdf.py for 2016 Set 1 to preserve all source pages")
    assets = ROOT / "assets" / "source_pages" / PAPER_ID / pdf_hash[:12]
    assets.mkdir(parents=True, exist_ok=True)
    for page in range(1, 21):
        source = ocr_images / f"page_{page:03d}.png"
        target = assets / source.name
        if not source.is_file():
            raise SystemExit(f"Missing rendered PDF page: {source}")
        if target.exists():
            if hashlib.sha256(target.read_bytes()).digest() != hashlib.sha256(source.read_bytes()).digest():
                raise SystemExit(f"Conflicting source-page image: {target}")
        else:
            shutil.copy2(source, target)
    records = []
    for section, count, limit, answers in (("GA", 10, 3, key["ga"]),
                                          ("CS", 55, 20, key["cs"])):
        for number in range(1, count + 1):
            valid = [(page, text) for page, text in candidates[number]
                     if (page <= limit if section == "GA" else page >= 4)]
            if not valid:
                raise SystemExit(f"Source question absent: {section} {number}")
            page, body = max(valid, key=lambda item: len(item[1]))
            key_value = answers[number - 1]
            is_mcq = bool(re.fullmatch(r"[A-D]", key_value))
            stem, choices = parse_body(body, is_mcq)
            letters = [match.group(1) for choice in choices
                       if (match := OPTION.match(choice))]
            extraction_flags = []
            if len(stem) < 15:
                extraction_flags.append("short_or_missing_stem")
            if is_mcq and letters != ["A", "B", "C", "D"]:
                extraction_flags.append("mcq_choices_need_visual_transcription")
            if VISUAL.search(stem) or re.search(r"\b(figure|diagram|graph|table|circuit|shown below)\b", stem, re.I):
                extraction_flags.append("visual_source_required")
            marks = 1 if number <= (5 if section == "GA" else 25) else 2
            image_path = (assets / f"page_{page:03d}.png").relative_to(ROOT).as_posix()
            answer = (next((choice for choice in choices if choice.startswith(f"({key_value})")),
                           f"({key_value})") if is_mcq else key_value.replace(":", " to "))
            records.append({
                "year": 2016, "file_name": PDF.name, "paper_id": PAPER_ID,
                "subject": None, "topic": None, "micro_topic": None,
                "source_section": section, "question_number": number,
                "question_text": stem, "question_type": "MCQ" if is_mcq else "NAT",
                "choices": choices, "answer": answer, "answer_key_value": key_value,
                "answer_key_url": key["source_url"], "answer_key_status": key["source_status"],
                "marks": marks, "negative_marks": round(marks / 3, 2) if is_mcq else 0,
                "is_shared_question": False,
                "source_pdf_path": PDF.relative_to(ROOT).as_posix(),
                "source_pdf_sha256": pdf_hash, "source_page": page,
                "source_image_path": image_path,
                "source_evidence_status": "candidate_pdf_extraction_not_finally_verified",
                "source_extraction_flags": extraction_flags,
            })
    output = WORK / "reconstruction" / f"{PAPER_ID}_candidates.json"
    atomic_json(output, records)
    print(f"Saved {len(records)} source-linked draft questions to {output}")
    print(f"Extraction flags: {dict(Counter(flag for row in records for flag in row['source_extraction_flags']))}")
    return output


if __name__ == "__main__":
    reconstruct()
