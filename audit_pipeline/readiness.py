#!/usr/bin/env python3
"""Read-only readiness summary; never guesses that a browser pilot passed."""

from collections import Counter

from audit import WORK, HERE, manifest, read_json


def main() -> None:
    data = manifest()
    rows = data["questions"]
    by_status = Counter()
    report_path = WORK / "taxonomy_review.json"
    if report_path.exists():
        for group in read_json(report_path).get("topics", []):
            by_status.update(item.get("status", "unknown") for item in group.get("concepts", []))
    historical = [row for row in rows if row["question"].get("paper_id") == "GATE_CS_2011"]
    blockers = Counter(flag for row in historical for flag in row["source_flags"])
    all_blockers = Counter(flag for row in rows for flag in row["source_flags"])
    ocr = Counter(row["reference"].get("ocr_evidence_status") for row in rows
                  if row["reference"].get("ocr_evidence_status"))
    labels = {item["subject"] for item in data["catalog"]}
    votes = WORK / "votes.jsonl"
    taxonomy_votes = WORK / "taxonomy_votes.jsonl"
    inventory_path = WORK / "paper_inventory.json"
    collisions = (read_json(inventory_path).get("dataset_paper_collisions", [])
                  if inventory_path.exists() else [])
    mapped_papers = set(read_json(HERE / "paper_sources.json"))
    represented_papers = {row["question"]["paper_id"] for row in rows}
    missing_papers = sorted(mapped_papers - represented_papers)
    visual_path = WORK / "visual_evidence_report.json"
    visual_unresolved = (read_json(visual_path).get("unresolved_page_locators", 0)
                         if visual_path.exists() else None)
    print(f"Dataset records: {len(rows)} (not the claimed 11,600+)")
    print(f"2011 CS records: {len(historical)}")
    print(f"2011 source blockers: {dict(blockers)}")
    print(f"All-paper source blockers: {dict(all_blockers)}")
    print(f"OCR page locators (not source verification): {dict(ocr)}")
    historical_labels = {"Information Systems and Software Engineering", "Web Technologies"}
    historical_topics = {(item["subject"], item["topic"]) for item in data["catalog"]}
    historical_ready = historical_labels <= labels and (
        "Engineering Mathematics", "Numerical Methods (Historical CS)") in historical_topics
    print(f"Historical subject/topic branches in candidate labels: {'yes' if historical_ready else 'NO'}")
    print(f"Candidate micro-topics needing review: {by_status.get('needs_review', 0)}")
    print(f"Saved syllabus votes: {len(taxonomy_votes.read_text(encoding='utf-8').splitlines()) if taxonomy_votes.exists() else 0}")
    print(f"Saved question votes: {len(votes.read_text(encoding='utf-8').splitlines()) if votes.exists() else 0}")
    print(f"Cross-paper dataset collisions (10+ identical questions): {len(collisions)}")
    print(f"Source papers entirely missing from Q.json: {missing_papers}")
    print(f"Visual-cue questions without a confident image-page link: {visual_unresolved}")
    if all_blockers or collisions or missing_papers or visual_unresolved is None \
            or visual_unresolved or not historical_ready or not report_path.exists() \
            or by_status.get("needs_review", 0):
        print("RESULT: NOT READY for a complete, defensible all-paper question audit.")
    else:
        print("RESULT: data gates passed; Chrome extension installation and live pilot still require checking.")


if __name__ == "__main__":
    main()
