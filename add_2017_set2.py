#!/usr/bin/env python3
"""Safely insert GATE 2017 CS Set 2 (65 questions) into e:/GATE PRIDICTION/Q.json.

Idempotent and atomic:
1. Backs up Q.json (1625 records) -> Q_before_2017_set2_backup.json before first insert.
2. Verifies every GATE_CS_2017_2 candidate's PNG source_image_path exists on disk.
3. Pre-cleans source_ocr_text into question_text (+ choices when (A)..(D) parse cleanly),
   and flags partial-OCR MCQs and NATs with "needs_vision_transcription" so the v3 agent's
   vision pass produces faithful wording and options from the official PNGs.
4. Inserts immediately after GATE_CS_2017_1 and writes Q.json atomically.
5. Saves Q_v1_labels_1690_backup.json as the pre-v3-relabeling 1,690-question baseline.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
Q_PATH = ROOT / "Q.json"
BACKUP_BEFORE = ROOT / "Q_before_2017_set2_backup.json"
BACKUP_1690 = ROOT / "Q_v1_labels_1690_backup.json"
CANDIDATES_PATH = ROOT / "audit_pipeline" / "work" / "reconstruction" / "GATE_CS_2017_2_candidates.json"

NOISY_LINE_RE = re.compile(
    r"^(?:GATE\s*2017\b.*|CS\s*[-–]?\s*2\s*$|Correct\s*:\s*\d+\s+Wrong\s*:.*|Page\s+\d+\s+of\s+\d+)$",
    re.I,
)
# Match (A), (B), (C), (D) at line start or separated by whitespace
OPTION_RE = re.compile(r"(?:^|\s)\(([A-D])\)\s+")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def clean_ocr_text(raw: str) -> str:
    lines = []
    for raw_line in (raw or "").splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line or NOISY_LINE_RE.match(line):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def split_mcq_from_ocr(cleaned: str) -> tuple[str, list[str], bool]:
    """Attempt to extract stem + ordered (A)..(D) choices from cleaned OCR text."""
    # Find ordered first occurrences of (A), (B), (C), (D)
    positions: list[tuple[str, int]] = []
    search_start = 0
    for letter in ("A", "B", "C", "D"):
        pat = re.compile(rf"(?:^|(?<=[\s\n]))\({letter}\)(?:\s|$)")
        m = pat.search(cleaned, search_start)
        if not m:
            return cleaned, [], False
        positions.append((letter, m.start()))
        search_start = m.end()

    stem = cleaned[: positions[0][1]].strip()
    if len(stem) < 10:
        return cleaned, [], False

    choices: list[str] = []
    for idx, (_letter, start_pos) in enumerate(positions):
        end_pos = positions[idx + 1][1] if idx + 1 < len(positions) else len(cleaned)
        chunk = re.sub(r"\s+", " ", cleaned[start_pos:end_pos]).strip()
        choices.append(chunk)
    return stem, choices, True


def prepare_2017_set2_records() -> tuple[list[dict[str, Any]], dict[str, int]]:
    candidates = read_json(CANDIDATES_PATH)
    if len(candidates) != 65:
        raise RuntimeError(f"Expected 65 candidates in {CANDIDATES_PATH}, found {len(candidates)}")

    stats = Counter()
    prepared: list[dict[str, Any]] = []
    for rec in candidates:
        row = dict(rec)
        img_rel = row.get("source_image_path") or ""
        img_abs = ROOT / img_rel
        if not img_rel or not img_abs.is_file():
            raise RuntimeError(f"Missing source PNG for Q{row.get('question_number')}: {img_abs}")

        cleaned = clean_ocr_text(row.get("source_ocr_text") or "")
        flags = list(row.get("source_extraction_flags") or [])
        row["subject"] = None
        row["topic"] = None
        row["micro_topic"] = None

        if row.get("question_type") == "MCQ":
            stem, choices, ok = split_mcq_from_ocr(cleaned)
            if ok:
                row["question_text"] = stem
                row["choices"] = choices
                key_val = str(row.get("answer_key_value") or "").strip()
                matched_ans = next((c for c in choices if c.startswith(f"({key_val})")), None)
                if matched_ans:
                    row["answer"] = matched_ans
                stats["mcq_ocr_split_ok"] += 1
            else:
                row["question_text"] = cleaned or f"GATE 2017 CS Set 2 Q{row.get('question_number')}"
                row["choices"] = []
                if "needs_vision_transcription" not in flags:
                    flags.append("needs_vision_transcription")
                stats["mcq_needs_vision"] += 1
        else:
            row["question_text"] = cleaned or f"GATE 2017 CS Set 2 Q{row.get('question_number')}"
            row["choices"] = []
            if "needs_vision_transcription" not in flags:
                flags.append("needs_vision_transcription")
            stats["nat_needs_vision"] += 1

        row["source_extraction_flags"] = flags
        prepared.append(row)

    prepared.sort(key=lambda r: int(r.get("question_number", 0)))
    return prepared, dict(stats)


def check_collisions(questions: list[dict[str, Any]], minimum: int = 10) -> list[dict[str, Any]]:
    texts: dict[str, set[str]] = defaultdict(set)
    for q in questions:
        val = str(q.get("question_text", "")).strip()
        if val:
            texts[str(q.get("paper_id", ""))].add(val)
    return [
        {"paper_ids": [a, b], "shared_question_texts": c}
        for a, b in combinations(sorted(texts), 2)
        if (c := len(texts[a] & texts[b])) >= minimum
    ]


def main() -> None:
    if not Q_PATH.is_file():
        raise SystemExit(f"Missing {Q_PATH}")
    current = read_json(Q_PATH)
    existing_2017_2 = [q for q in current if q.get("paper_id") == "GATE_CS_2017_2"]

    if not existing_2017_2:
        if len(current) != 1625:
            raise SystemExit(f"Expected 1625 records before insertion, found {len(current)}")
        if not BACKUP_BEFORE.exists():
            atomic_json(BACKUP_BEFORE, current)
            print(f"Created backup: {BACKUP_BEFORE.name} ({len(current)} records)")
    else:
        print(f"GATE_CS_2017_2 already present ({len(existing_2017_2)} records); updating in-place idempotently.")

    prepared_2017_2, stats = prepare_2017_set2_records()

    # Preserve existing paper order; insert immediately after last GATE_CS_2017_1
    without_2017_2 = [q for q in current if q.get("paper_id") != "GATE_CS_2017_2"]
    insert_idx = None
    for idx, q in enumerate(without_2017_2):
        if q.get("paper_id") == "GATE_CS_2017_1":
            insert_idx = idx + 1
    if insert_idx is None:
        insert_idx = len(without_2017_2)

    updated = without_2017_2[:insert_idx] + prepared_2017_2 + without_2017_2[insert_idx:]

    # Assertions before writing
    assert len(updated) == 1690, f"Expected 1690 total records, got {len(updated)}"
    paper_counts = Counter(q.get("paper_id") for q in updated)
    assert len(paper_counts) == 26, f"Expected 26 distinct papers, got {len(paper_counts)}"
    bad_counts = {p: c for p, c in paper_counts.items() if c != 65}
    assert not bad_counts, f"Papers without 65 questions: {bad_counts}"
    collisions = check_collisions(updated)
    assert not collisions, f"Cross-paper collisions detected: {collisions}"

    atomic_json(Q_PATH, updated)
    if not BACKUP_1690.exists():
        atomic_json(BACKUP_1690, updated)
        print(f"Created 1690-question baseline backup: {BACKUP_1690.name}")

    print(f"Updated Q.json successfully: {len(updated)} questions across {len(paper_counts)} papers (65 each).")
    print(f"GATE_CS_2017_2 parse stats: {stats}")
    print(f"Cross-paper collisions: {len(collisions)}")


if __name__ == "__main__":
    main()
