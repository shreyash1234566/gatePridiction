#!/usr/bin/env python3
"""OCR image-based PDF pages locally with Windows OCR; never certify its text."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from pypdf import PdfReader

from audit import ROOT, WORK, atomic_json, read_json


SOURCES = Path(__file__).with_name("paper_sources.json")
OCR_PAGE = Path(__file__).with_name("ocr_page.ps1")
QUESTION_LINE = re.compile(
    r"^(?:Q(?:\.?\s*NO)?\.\s*(\d{1,2}|[Il])|Question Number\s*:\s*\d{1,2})$", re.I)


def ordered(lines: list[dict]) -> list[dict]:
    # Windows OCR often emits the left question-number strip before the body.
    # Reorder by visual row, then x-position; keep original geometry as evidence.
    return sorted(lines, key=lambda line: (round(float(line["y"]) / 12),
                                           float(line["x"]), float(line["y"])))


def scan(paper_id: str, dpi: int, max_pages: int | None = None) -> Path:
    paths = read_json(SOURCES)
    if paper_id not in paths:
        raise SystemExit(f"Unknown paper ID: {paper_id}")
    pdf = (ROOT / paths[paper_id]).resolve()
    if not pdf.is_relative_to(ROOT.resolve()) or not pdf.is_file():
        raise SystemExit(f"Mapped PDF missing or outside workspace: {pdf}")
    renderer = shutil.which("pdftoppm")
    powershell = shutil.which("powershell.exe")
    if not renderer or not powershell:
        raise SystemExit("Local PDF renderer or Windows OCR runtime is unavailable")
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    target = WORK / "ocr" / f"{paper_id}_{pdf_hash[:12]}_{dpi}dpi"
    target.mkdir(parents=True, exist_ok=True)
    page_count = len(PdfReader(str(pdf)).pages)
    page_limit = min(page_count, max_pages) if max_pages else page_count
    pages = []
    text_pages = [f"UNVERIFIED OCR TRANSCRIPTION | {paper_id} | PDF SHA256 {pdf_hash}"]
    for page in range(1, page_limit + 1):
        image = target / f"page_{page:03d}.png"
        result = target / f"page_{page:03d}.json"
        if result.exists():
            saved = read_json(result)
            if saved.get("pdf_sha256") != pdf_hash or saved.get("dpi") != dpi:
                raise SystemExit(f"OCR checkpoint mismatch: {result}")
        else:
            if not image.exists():
                subprocess.run([renderer, "-f", str(page), "-l", str(page), "-r", str(dpi),
                                "-png", "-singlefile", str(pdf), str(image.with_suffix(""))],
                               check=True, capture_output=True, timeout=90)
            completed = subprocess.run([powershell, "-NoProfile", "-ExecutionPolicy", "Bypass",
                                        "-File", str(OCR_PAGE), "-Image", str(image), "-Json"],
                                       check=True, capture_output=True, timeout=90)
            lines = json.loads(completed.stdout.decode("utf-8-sig"))
            if isinstance(lines, dict):
                lines = [lines]
            saved = {"paper_id": paper_id, "page": page, "pdf_sha256": pdf_hash,
                     "dpi": dpi, "image": str(image.resolve()), "lines": lines,
                     "reading_order_lines": ordered(lines)}
            atomic_json(result, saved)
        question_markers = [line["text"] for line in saved["reading_order_lines"]
                            if QUESTION_LINE.fullmatch(line["text"].strip())]
        text_pages.append(f"\n===== PDF PAGE {page} =====\n" +
                          "\n".join(line["text"] for line in saved["reading_order_lines"]))
        pages.append({"page": page, "ocr_json": str(result.resolve()),
                      "question_markers": question_markers,
                      "line_count": len(saved["lines"])})
        print(f"{paper_id} page {page}/{page_limit}: "
              f"{len(saved['lines'])} lines; markers={question_markers}", flush=True)
    summary = target / "ocr_summary.json"
    text_path = target / "ocr_text.txt"
    text_temp = text_path.with_suffix(".txt.tmp")
    text_temp.write_text("\n".join(text_pages) + "\n", encoding="utf-8")
    os.replace(text_temp, text_path)
    atomic_json(summary, {"paper_id": paper_id, "pdf_sha256": pdf_hash,
                          "pages_total": page_count, "pages_ocr_complete": page_limit,
                          "dpi": dpi, "status": "ocr_transcription_unverified",
                          "ocr_text": str(text_path.resolve()), "pages": pages})
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-id", required=True)
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--max-pages", type=int)
    parser.add_argument("--locate", action="store_true",
                        help="Also save tentative Q.json-to-page locations after all pages are OCRed")
    args = parser.parse_args()
    if not 100 <= args.dpi <= 300:
        parser.error("--dpi must be between 100 and 300")
    if args.max_pages is not None and args.max_pages < 1:
        parser.error("--max-pages must be positive")
    summary = scan(args.paper_id, args.dpi, args.max_pages)
    print(summary)
    if args.locate:
        from ocr_match import match
        print(match(args.paper_id, summary))
