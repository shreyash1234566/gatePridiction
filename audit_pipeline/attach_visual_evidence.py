#!/usr/bin/env python3
"""Attach rendered source pages to visually dependent Q.json records.

Page matching is deliberately conservative. A doubtful locator goes into the
report, not Q.json; a wrong diagram is more harmful than an unresolved one.
"""

import hashlib
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from audit import (AUTO_REGISTRY, QUESTIONS, ROOT, WORK, VISUAL,
                   PLACEHOLDER, atomic_json, digest, read_json)
from pypdf import PdfReader


SOURCES = Path(__file__).with_name("paper_sources.json")
ASSETS = ROOT / "assets" / "source_pages"
REPORT = WORK / "visual_evidence_report.json"
MORE_VISUAL = re.compile(
    r"\b(?:diagram|figure|image|flowchart|waveform|circuit|shown below|"
    r"shown in the figure|following graph|graph shown|following table|"
    r"table shown|following matrix|matrix shown|ascii encoding|"
    r"Peterson graph|depicted below|depicted in|sketch|plot shown|"
    r"attached graph|following network)\b", re.I)


def visual(row: dict) -> bool:
    text = row.get("question_text", "") + "\n" + "\n".join(row.get("choices", []))
    return bool(VISUAL.search(text) or PLACEHOLDER.search(text) or MORE_VISUAL.search(text))


def evidence_image(paper_id: str, pdf: Path, sha: str, page: int) -> str:
    target = ASSETS / paper_id / sha[:12] / f"page_{page:03d}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        renderer = shutil.which("pdftoppm")
        if not renderer:
            raise RuntimeError("Poppler pdftoppm is required")
        subprocess.run([renderer, "-f", str(page), "-l", str(page),
                        "-png", "-singlefile", "-r", "160", str(pdf),
                        str(target.with_suffix(""))], check=True,
                       capture_output=True, timeout=90)
    if target.stat().st_size < 20_000:
        raise RuntimeError(f"Suspiciously small source image: {target}")
    return target.relative_to(ROOT).as_posix()


def attach() -> None:
    questions = read_json(QUESTIONS)
    automatic = read_json(AUTO_REGISTRY)
    sources = read_json(SOURCES)
    pdf_info = {}
    for paper_id, relative in sources.items():
        pdf = (ROOT / relative).resolve()
        if not pdf.is_relative_to(ROOT.resolve()) or not pdf.is_file():
            raise RuntimeError(f"Invalid PDF source: {paper_id}: {relative}")
        pdf_info[paper_id] = (pdf, hashlib.sha256(pdf.read_bytes()).hexdigest(),
                              len(PdfReader(str(pdf)).pages), relative)
    rows = []
    attached = 0
    unresolved = 0
    for index, question in enumerate(questions):
        if not visual(question):
            continue
        paper_id = question["paper_id"]
        pdf, sha, page_count, relative = pdf_info[paper_id]
        qid = f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"
        candidate = automatic.get(qid, {})
        previous_page = question.get("source_page")
        previous_image = question.get("source_image_path")
        if previous_image:
            if not (ROOT / previous_image).is_file():
                raise RuntimeError(f"Broken existing source-image path: {previous_image}")
            rows.append({"id": qid, "paper_id": paper_id,
                         "question_number": question.get("question_number"),
                         "status": "already_attached", "page": previous_page,
                         "image": previous_image})
            continue
        page = None
        status = "page_locator_unresolved"
        pdf_score = candidate.get("source_similarity", 0)
        ocr_score = candidate.get("ocr_candidate_prefix_score", 0)
        if candidate.get("source_text_verified") and pdf_score >= 0.95:
            page = candidate.get("source_page")
            status = "pdf_text_and_choices_matched"
        elif (candidate.get("ocr_evidence_status") == "unverified_ocr_locator"
              and ocr_score >= 0.85):
            page = candidate.get("ocr_candidate_page")
            status = "ocr_page_locator_high_similarity_not_text_verified"
        elif pdf_score >= 0.85 and candidate.get("source_choices_matched"):
            page = candidate.get("source_page")
            status = "pdf_page_locator_probable_not_text_verified"
        if not isinstance(page, int) or not 1 <= page <= page_count:
            page = None
            status = "page_locator_unresolved"
        if page is None:
            unresolved += 1
            rows.append({"id": qid, "paper_id": paper_id,
                         "question_number": question.get("question_number"),
                         "status": status, "pdf_score": pdf_score,
                         "ocr_score": ocr_score,
                         "stem": question.get("question_text", "")[:160]})
            continue
        image = evidence_image(paper_id, pdf, sha, page)
        question["source_pdf_path"] = relative
        question["source_pdf_sha256"] = sha
        question["source_page"] = page
        question["source_image_path"] = image
        question["source_image_status"] = status
        attached += 1
        rows.append({"id": qid, "paper_id": paper_id,
                     "question_number": question.get("question_number"),
                     "status": status, "page": page, "image": image,
                     "pdf_score": pdf_score, "ocr_score": ocr_score})
    checkpoint = WORK / "reconstruction" / f"Q_before_visual_attachment_{digest(questions)[:12]}.json"
    if checkpoint.exists() and read_json(checkpoint) != read_json(QUESTIONS):
        raise RuntimeError("Visual-evidence checkpoint differs from current Q.json")
    atomic_json(checkpoint, read_json(QUESTIONS))
    atomic_json(QUESTIONS, questions)
    atomic_json(REPORT, {"total_visual_cues": len(rows), "new_images_attached": attached,
                         "total_visual_images_present": len(rows) - unresolved,
                         "unresolved_page_locators": unresolved,
                         "statuses": dict(Counter(row["status"] for row in rows)),
                         "records": rows})
    print(f"Visual cues: {len(rows)}; newly attached: {attached}; unresolved: {unresolved}")
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    attach()
