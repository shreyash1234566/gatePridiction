#!/usr/bin/env python3
"""Repair five source-paper omissions/mismatches without guessing labels.

2016 Set 1 is replaced by its own 65 source-PDF questions. Four omitted
questions are inserted at their paper positions. The original Q.json is
checkpointed before any write; source-page images are stable, hashed assets.
"""

import hashlib
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from audit import QUESTIONS, ROOT, WORK, atomic_json, read_json


RECONSTRUCTION = WORK / "reconstruction"
PAGE_ASSETS = ROOT / "assets" / "source_pages"
SET1 = "GATE_CS_2016_1"


def image_for(paper_id: str, filename: str, page: int) -> tuple[str, str]:
    pdf = ROOT / "pdf" / filename
    if not pdf.is_file():
        raise RuntimeError(f"Missing source PDF: {pdf}")
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    dest = PAGE_ASSETS / paper_id / sha[:12] / f"page_{page:03d}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        renderer = shutil.which("pdftoppm")
        if not renderer:
            raise RuntimeError("Poppler pdftoppm is required to save source-page evidence")
        subprocess.run([renderer, "-f", str(page), "-l", str(page), "-png",
                        "-singlefile", "-r", "160", str(pdf), str(dest.with_suffix(""))],
                       check=True, capture_output=True)
    if not dest.is_file() or dest.stat().st_size < 20_000:
        raise RuntimeError(f"Rendered source page is missing/too small: {dest}")
    return sha, dest.relative_to(ROOT).as_posix()


def missing(paper_id: str, filename: str, page: int, number: int,
            section: str, question: str, choices: list[str], answer: str,
            key_url: str, key_status: str, marks: int,
            question_type: str = "MCQ") -> dict:
    pdf_sha, image = image_for(paper_id, filename, page)
    if len(choices) != 4:
        raise RuntimeError(f"Expected four choices for {paper_id} Q{number}")
    return {
        "year": int(paper_id.split("_")[2]), "file_name": filename,
        "paper_id": paper_id, "subject": None, "topic": None,
        "micro_topic": None, "source_section": section,
        "question_number": number, "question_text": question,
        "question_type": question_type, "choices": choices, "answer": answer,
        "answer_key_url": key_url, "answer_key_status": key_status,
        "marks": marks, "negative_marks": round(marks / 3, 2),
        "is_shared_question": False,
        "source_pdf_path": f"pdf/{filename}", "source_pdf_sha256": pdf_sha,
        "source_page": page, "source_image_path": image,
        "source_evidence_status": "page_image_transcribed_and_key_checked",
    }


def additions() -> list[dict]:
    return [
        missing(
            "GATE_CS_2012_A", "GATE2012.pdf", 16, 60, "GA",
            "Choose the most appropriate alternative from the options given below to complete the following sentence:\n\n"
            "Suresh’s dog is the one _________ was hurt in the stampede.",
            ["(A) that", "(B) which", "(C) who", "(D) whom"],
            "Marks to All",
            "https://gatecse.in/w/images/b/b5/Key_CS_2012.pdf",
            "Published GATE 2012 CS key, booklet Code A: Marks to All; mirror copy",
            1,
        ),
        missing(
            "GATE_CS_2014_1", "GATE2014-Set-1.pdf", 11, 20, "CS",
            "Which one of the following is FALSE?",
            ["(A) User level threads are not scheduled by the kernel.",
             "(B) When a user level thread is blocked, all other threads of its process are blocked.",
             "(C) Context switching between user level threads is faster than context switching between kernel level threads.",
             "(D) Kernel level threads cannot share the code segment."],
            "(D)",
            "https://www.iitiansgateclasses.com/Document/cs_2014.pdf",
            "Published GATE 2014 CS Set 1 key: D; mirror copy",
            1,
        ),
        missing(
            "GATE_CS_2022_1", "GATE-2022-part-1.pdf", 28, 43, "CS",
            "What is printed by the following ANSI C program?\n"
            "#include<stdio.h>\n"
            "int main(int argc, char *argv[])\n"
            "{\n"
            "  int a[3][3][3] =\n"
            "    {{1, 2, 3, 4, 5, 6, 7, 8, 9},\n"
            "     {10, 11, 12, 13, 14, 15, 16, 17, 18},\n"
            "     {19, 20, 21, 22, 23, 24, 25, 26, 27}};\n"
            "  int i = 0, j = 0, k = 0;\n"
            "  for( i = 0; i < 3; i++ ){\n"
            "    for(k = 0; k < 3; k++ )\n"
            "      printf(\"%d \", a[i][j][k]);\n"
            "    printf(\"\\n\");\n"
            "  }\n"
            "  return 0;\n"
            "}",
            ["(A) 1 2 3 / 10 11 12 / 19 20 21",
             "(B) 1 4 7 / 10 13 16 / 19 22 25",
             "(C) 1 2 3 / 4 5 6 / 7 8 9",
             "(D) 1 2 3 / 13 14 15 / 25 26 27"],
            "(A)",
            "https://gate2026.iitg.ac.in/doc/download/Answer_keys2022/cs_2022.pdf",
            "Official GATE 2022 key: Q43 A, 2 marks",
            2,
        ),
        missing(
            "GATE_CS_2022_1", "GATE-2022-part-1.pdf", 29, 44, "CS",
            "What is printed by the following ANSI C program?\n"
            "#include<stdio.h>\n"
            "int main(int argc, char *argv[]){\n"
            "  char a = 'P';\n"
            "  char b = 'x';\n"
            "  char c = (a & b) + '*';\n"
            "  char d = (a | b) - '-';\n"
            "  char e = (a ^ b) + '+';\n"
            "  printf(\"%c %c %c\\n\", c, d, e);\n"
            "  return 0;\n"
            "}\n"
            "ASCII encoding for relevant characters is given in the source image.",
            ["(A) z K S", "(B) 122 75 83", "(C) * - +", "(D) P x +"],
            "(A)",
            "https://gate2026.iitg.ac.in/doc/download/Answer_keys2022/cs_2022.pdf",
            "Official GATE 2022 key: Q44 A, 2 marks",
            2,
        ),
    ]


def repair() -> None:
    original = read_json(QUESTIONS)
    if len(original) != 1621:
        raise RuntimeError(f"Expected 1621 source records before repair, got {len(original)}")
    set1 = read_json(RECONSTRUCTION / f"{SET1}_candidates.json")
    if len(set1) != 65 or Counter(row["source_section"] for row in set1) != {"GA": 10, "CS": 55}:
        raise RuntimeError("2016 Set 1 source reconstruction is incomplete")
    added = additions()
    anchors = {
        ("GATE_CS_2012_A", 60): "Wanted Temporary, Part-time persons",
        ("GATE_CS_2014_1", 20): "Consider the relation scheme R =",
        ("GATE_CS_2022_1", 43): "Consider solving the following system",
        ("GATE_CS_2022_1", 44): "Consider solving the following system",
    }
    result = []
    inserted = set()
    replaced = False
    for row in original:
        paper = row["paper_id"]
        if paper == SET1:
            if not replaced:
                result.extend(set1)
                replaced = True
            continue
        for extra in added:
            key = (extra["paper_id"], extra["question_number"])
            if key not in inserted and paper == key[0] and row["question_text"].startswith(anchors[key]):
                result.append(extra)
                inserted.add(key)
        result.append(row)
    if len(inserted) != 4 or not replaced or len(result) != 1625:
        raise RuntimeError(f"Repair incomplete: inserted={inserted}, replaced={replaced}, rows={len(result)}")
    counts = Counter(row["paper_id"] for row in result)
    if len(counts) != 25 or set(counts.values()) != {65}:
        raise RuntimeError(f"Expected 25 papers with 65 entries each: {counts}")
    for row in added + set1:
        if not (ROOT / row["source_image_path"]).is_file():
            raise RuntimeError(f"Source image missing for repaired question: {row['source_image_path']}")
    backup = RECONSTRUCTION / "Q_before_source_repair.json"
    if backup.exists() and read_json(backup) != original:
        raise RuntimeError("Pre-repair checkpoint differs from Q.json; refusing to overwrite it")
    atomic_json(backup, original)
    atomic_json(QUESTIONS, result)
    print(f"Repaired Q.json: {len(original)} -> {len(result)} questions; 25 paper groups, 65 each")
    print("2016 Set 1 replaced from its own paper; four absent questions inserted")
    print(f"Original checkpoint: {backup}")


if __name__ == "__main__":
    repair()
