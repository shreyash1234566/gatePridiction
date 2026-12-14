#!/usr/bin/env python3
"""Conservatively link question text to a candidate local paper copy.

Requires pypdf (available in Codex's bundled Python runtime). Low-scoring
questions remain unverified; PDF figures still require a vision-capable pass.
"""

import argparse
import hashlib
import re
import shutil
import subprocess
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from audit import (AUTO_REGISTRY, QUESTIONS, REGISTRY, VISUAL, PLACEHOLDER,
                   MISSING_VISUAL_MARKER,
                   WORK, atomic_json, digest, read_json)

try:
    from pypdf import PdfReader
except ImportError as exc:
    raise SystemExit("Install pypdf or use the Codex bundled Python runtime") from exc


QUESTION_MARK = re.compile(r"(?<!\w)Q\.\s*(\d{1,3})(?!\d)")
WORD = re.compile(r"[a-z0-9]+")


def words(value: str) -> list[str]:
    return WORD.findall(value.lower())


def pdf_candidates(pdf: Path) -> dict[int, list[tuple[int, str]]]:
    reader = PdfReader(str(pdf))
    pages = [(page.extract_text() or "") for page in reader.pages]
    text = "\n".join(pages)
    offsets = []
    position = 0
    for page in pages:
        offsets.append(position)
        position += len(page) + 1
    matches = list(QUESTION_MARK.finditer(text))
    found = defaultdict(list)
    for i, match in enumerate(matches):
        number = int(match.group(1))
        if not 1 <= number <= 65:
            continue
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        page_number = 1 + max(j for j, offset in enumerate(offsets) if offset <= match.start())
        found[number].append((page_number, text[match.end():end]))
    return found


def similarity(question_text: str, extracted: str) -> float:
    left = words(question_text)
    right = words(extracted)
    if not left or not right:
        return 0.0
    # Options and headers follow the question in the PDF. Compare a moving
    # window of question length so short stems are not penalized by options.
    candidates = [right[offset: offset + len(left)] for offset in range(min(8, len(right)))]
    ratio = max(SequenceMatcher(None, left, part, autojunk=False).ratio()
                for part in candidates)
    overlap = max(len(set(left) & set(part)) / len(set(left)) for part in candidates)
    return round(0.85 * ratio + 0.15 * overlap, 4)


def choices_present(choices: list[str], extracted: str) -> bool:
    source = words(extracted)
    for choice in choices:
        expected = words(str(choice))
        if not expected:
            return False
        if not any(source[i:i + len(expected)] == expected
                   for i in range(len(source) - len(expected) + 1)):
            return False
    return True


def select_source_match(question: dict, candidates: dict[int, list[tuple[int, str]]]) -> tuple[int | None, float, int | None, str, bool]:
    """Find the actual PDF question, even when the dataset omits an item."""
    explicit_number = question.get("question_number")
    numbers = [int(explicit_number)] if explicit_number is not None else sorted(candidates)
    matches = []
    for number in numbers:
        for page, extracted in candidates.get(number, []):
            score = similarity(question.get("question_text", ""), extracted)
            options_match = choices_present(question.get("choices", []), extracted)
            matches.append((options_match, score, number, page, extracted))
    if not matches:
        return None, 0.0, None, "", False
    options_match, score, number, page, extracted = max(matches)
    return number, score, page, extracted, options_match


def verify(paper_id: str, pdf: Path, minimum: float) -> None:
    if not pdf.is_file() or pdf.stat().st_size < 1000:
        raise SystemExit(f"PDF absent or too small: {pdf}")
    registry = read_json(REGISTRY)
    # A user-supplied copy can provide useful transcription evidence even when
    # its official provenance is not yet linked. source_flags keeps the latter
    # as a separate blocking condition; never invent an official URL here.
    official_url = registry.get(paper_id, {}).get("official_paper_url")
    questions = read_json(QUESTIONS)
    candidates = pdf_candidates(pdf)
    selected = [(i, q) for i, q in enumerate(questions) if q.get("paper_id") == paper_id]
    if not selected:
        raise SystemExit(f"No questions for {paper_id}")
    if len(candidates) == 65 and len(selected) != 65:
        print(f"COMPLETENESS WARNING: PDF has 65 numbered questions; dataset has {len(selected)} records")
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    automatic = read_json(AUTO_REGISTRY) if AUTO_REGISTRY.exists() else {}
    scores = []
    rendered: dict[int, Path] = {}
    renderer = shutil.which("pdftoppm")
    linked_numbers = defaultdict(list)
    for index, question in selected:
        number, score, page, extracted, options_match = select_source_match(question, candidates)
        qid = f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"
        visual = bool(VISUAL.search(question.get("question_text", "")) or
                      PLACEHOLDER.search(question.get("question_text", "")) or
                      MISSING_VISUAL_MARKER.search(question.get("question_text", "")))
        image = None
        if visual and page and renderer and score >= minimum and options_match:
            if page not in rendered:
                prefix = WORK / "sources" / f"{paper_id}_page{page}"
                subprocess.run([renderer, "-f", str(page), "-l", str(page),
                                "-png", "-singlefile", "-r", "120",
                                str(pdf), str(prefix)], check=True, capture_output=True)
                rendered[page] = prefix.with_suffix(".png")
            image = rendered[page]
        source = {"question_number": number, "source_similarity": score,
                  "source_choices_matched": options_match,
                  "source_page": page, "official_paper_url": official_url,
                  "source_pdf_sha256": pdf_hash, "source_pdf_local": str(pdf.resolve()),
                  "source_pdf_origin": "local_copy_requires_provenance_check",
                  "source_text_verified": score >= minimum and options_match,
                  "source_image": str(image.resolve()) if image and image.exists() else None,
                  "assets_verified": bool(image and image.exists()) if visual else True}
        automatic[qid] = source
        if source["source_text_verified"]:
            linked_numbers[number].append(qid)
        scores.append(score)
    for number, qids in linked_numbers.items():
        if len(qids) > 1:
            for qid in qids:
                automatic[qid]["source_text_verified"] = False
                automatic[qid]["duplicate_source_question_number"] = number
    atomic_json(AUTO_REGISTRY, automatic)
    verified = sum(automatic[f"q{index + 1:04d}_{digest([paper_id, question.get('question_text')])[:8]}"]["source_text_verified"]
                   for index, question in selected)
    print(f"{paper_id}: question and choices matched {verified}/{len(scores)} at threshold {minimum}")
    print(f"Low matches: {[(n, score) for n, score in enumerate(scores, 1) if score < minimum][:20]}")
    print(f"Rendered {len(rendered)} pages needed for visual questions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper-id", required=True)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--min-score", type=float, default=0.95)
    args = parser.parse_args()
    if not 0 < args.min_score <= 1:
        parser.error("--min-score must be in (0,1]")
    verify(args.paper_id, args.pdf, args.min_score)
