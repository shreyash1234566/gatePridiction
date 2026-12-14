#!/usr/bin/env python3
"""Three blind model reviews of every taxonomy topic against official syllabi."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from audit import (CONFIG, WORK, append_jsonl, atomic_json, catalog_from_tree,
                   digest, normalized, preflight, read_json, request_json)

try:
    from pypdf import PdfReader
except ImportError as exc:
    raise SystemExit("Install pypdf or use Codex's bundled Python runtime") from exc


PDF_FILES = {
    "cs_2026": WORK / "sources" / "CS_2026_Syllabus.pdf",
    "ga_2026": WORK / "sources" / "GA_2026_Syllabus.pdf",
    "cs_2027": WORK / "sources" / "CS_2027_Syllabus.pdf",
    "ga_2027": WORK / "sources" / "GA_2027_Syllabus.pdf",
}
HISTORICAL_SCOPE = Path(__file__).with_name("historical_scope.json")
SECTION = {"Engineering Mathematics": 1, "Discrete Mathematics": 1,
           "Digital Logic": 2, "Computer Organization and Architecture": 3,
           "Programming and Data Structures": 4, "Algorithms": 5,
           "Theory of Computation": 6, "Compiler Design": 7,
           "Operating Systems": 8, "Databases": 9, "Computer Networks": 10}
VERDICTS = {"keep", "alias", "move", "remove", "unclear"}


def pdf_text(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"Missing official syllabus PDF: {path}")
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def syllabus_sections(text: str) -> dict[int, str]:
    markers = list(re.finditer(r"\bSection\s+(\d+):", text, re.I))
    return {int(match.group(1)): text[match.start():
            markers[index + 1].start() if index + 1 < len(markers) else len(text)].strip()
            for index, match in enumerate(markers)}


def references() -> tuple[dict[str, str], str]:
    texts = {name: pdf_text(path) for name, path in PDF_FILES.items()}
    fingerprint = digest({name: hashlib.sha256(path.read_bytes()).hexdigest()
                          for name, path in PDF_FILES.items()})
    return texts, fingerprint


def review_schema() -> dict[str, Any]:
    item = {"type": "object", "additionalProperties": False,
            "properties": {
                "concept_id": {"type": "string"},
                "verdict": {"type": "string", "enum": sorted(VERDICTS)},
                "alias_target_id": {"type": "string"},
                "reason": {"type": "string"}},
            "required": ["concept_id", "verdict", "alias_target_id", "reason"]}
    return {"type": "object", "additionalProperties": False,
            "properties": {
                "topic_verdict": {"type": "string", "enum": ["keep", "rename", "unclear"]},
                "topic_reason": {"type": "string"},
                "micro_decisions": {"type": "array", "items": item},
                "missing_microtopics": {"type": "array", "items": {"type": "string"}},
                "syllabus_2027_note": {"type": "string"}},
            "required": ["topic_verdict", "topic_reason", "micro_decisions",
                         "missing_microtopics", "syllabus_2027_note"]}


def validate(vote: dict[str, Any], concepts: list[dict[str, str]]) -> None:
    if not isinstance(vote, dict) or set(vote) != set(review_schema()["properties"]):
        raise ValueError("Taxonomy vote fields do not match schema")
    if vote["topic_verdict"] not in {"keep", "rename", "unclear"}:
        raise ValueError("Invalid topic verdict")
    if not isinstance(vote["topic_reason"], str) or not vote["topic_reason"].strip():
        raise ValueError("Missing topic reason")
    if not isinstance(vote["missing_microtopics"], list) or not all(
        isinstance(item, str) and item.strip() for item in vote["missing_microtopics"]):
        raise ValueError("Invalid missing microtopics")
    ids = {item["id"] for item in concepts}
    decisions = vote.get("micro_decisions")
    if not isinstance(decisions, list) or {item.get("concept_id") for item in decisions} != ids:
        raise ValueError("Taxonomy vote must address every concept ID exactly once")
    if len(decisions) != len(ids):
        raise ValueError("Duplicate concept decision")
    for item in decisions:
        if set(item) != {"concept_id", "verdict", "alias_target_id", "reason"}:
            raise ValueError("Invalid micro decision fields")
        if item.get("verdict") not in VERDICTS or not str(item.get("reason", "")).strip():
            raise ValueError("Invalid taxonomy verdict or missing reason")
        target = item.get("alias_target_id", "")
        if item["verdict"] == "alias" and (target not in ids or target == item["concept_id"]):
            raise ValueError("Alias must target another concept in the same topic")


def review_prompt(subject: str, topic: str, concepts: list[dict[str, str]],
                  texts: dict[str, str], role: str) -> tuple[str, str]:
    historical_key = (f"{subject} / {topic}" if subject == "Engineering Mathematics"
                      and topic == "Numerical Methods (Historical CS)" else subject)
    historical = read_json(HISTORICAL_SCOPE) if HISTORICAL_SCOPE.exists() else {}
    historical_section = historical.get("sections", {}).get(historical_key)
    if historical_section:
        current = ("This historical topic is not covered by the 2026 CS syllabus section. "
                   "Absence from the present syllabus does not erase questions from earlier papers.")
        future = "This historical topic is not covered by the 2027 CS syllabus section."
    elif subject == "General Aptitude":
        current, future = texts["ga_2026"], texts["ga_2027"]
    else:
        number = SECTION[subject]
        current = syllabus_sections(texts["cs_2026"])[number]
        future = syllabus_sections(texts["cs_2027"])[number]
    system = (
        "Audit a candidate GATE CS taxonomy topic. Return only JSON. Work independently. "
        "The official syllabus is broad: a micro-topic can be valid when it is reasonably implied, "
        "even when its exact phrase is absent. Do not call it unsupported solely because words differ. "
        "Use alias only for the SAME tested skill, never for merely similar names (e.g. LR vs LL parsing). "
        "Use move if the concept clearly belongs under another topic, remove only if it is semantically "
        "invalid for historical GATE CS/GA, and unclear when the evidence is insufficient. "
        "The 2027 syllabus is a separate relevance dimension; do not erase historical topics because of a 2027 change. "
        f"Your independent role is {role}."
    )
    payload = {"subject": subject, "topic": topic, "candidate_microtopics": concepts,
               "official_2026_syllabus_section": current,
               "official_2027_syllabus_section": future,
               "required_json_example": {"topic_verdict": "keep", "topic_reason": "...",
                                         "micro_decisions": [
                                             {"concept_id": concepts[0]["id"], "verdict": "keep",
                                              "alias_target_id": "", "reason": "..."}],
                                         "missing_microtopics": [],
                                         "syllabus_2027_note": "..."}}
    if historical_section:
        payload["historical_scope_evidence"] = {
            "source_url": historical["source_url"],
            "source_status": historical["source_status"],
            "question_basis": historical["question_basis"],
            **historical_section,
        }
    return system, json.dumps(payload, ensure_ascii=False)


def grouped_catalog() -> list[tuple[str, str, list[dict[str, str]]]]:
    tree = read_json(Path(__file__).resolve().parents[1] / "golden_taxonomy.json")
    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for item in catalog_from_tree(tree):
        grouped[item["subject"], item["topic"]].append(item)
    return [(subject, topic, items) for (subject, topic), items in grouped.items()]


def run(limit: int | None) -> None:
    raise SystemExit("API mode is disabled for this project. Use web_review.py for browser reviews.")
    config = read_json(CONFIG)
    if not preflight(config):
        raise SystemExit("Configure model API keys before taxonomy review")
    texts, reference_hash = references()
    groups = grouped_catalog()
    catalog_hash = digest(groups)
    path = WORK / "taxonomy_votes.jsonl"
    history = ({(entry["subject"], entry["topic"], entry["slot"]): entry
                for entry in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())}
               if path.exists() else {})
    for subject, topic, concepts in groups[:limit]:
        entries = []
        for slot in config["reviewers"]:
            identity = (subject, topic, slot["slot"])
            if identity in history:
                entry = history[identity]
                if entry["reference_hash"] != reference_hash or entry["catalog_hash"] != catalog_hash:
                    raise SystemExit("Taxonomy vote log input mismatch")
            else:
                system, user = review_prompt(subject, topic, concepts, texts, slot["slot"])
                response, model, provider = request_json(
                    slot, system, user, output_schema=review_schema(),
                    schema_name="gate_taxonomy_review", max_tokens=16384)
                validate(response, concepts)
                entry = {"subject": subject, "topic": topic, "slot": slot["slot"],
                         "provider": provider, "model": model,
                         "reference_hash": reference_hash, "catalog_hash": catalog_hash,
                         "prompt_hash": digest([system, user]), "vote": response}
                append_jsonl(path, entry)
                history[identity] = entry
            entries.append(entry)
            if len(entries) == 3:
                decisions = [[item["verdict"] + ":" + item["alias_target_id"]
                              for item in e["vote"]["micro_decisions"]] for e in entries]
                if decisions[0] == decisions[1] == decisions[2]:
                    break
        print(f"Reviewed {subject} / {topic} with {len(entries)} model votes", flush=True)
    report()


def report() -> None:
    groups = grouped_catalog()
    texts, reference_hash = references()
    catalog_hash = digest(groups)
    path = WORK / "taxonomy_votes.jsonl"
    votes = ([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
             if path.exists() else [])
    by_group: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    group_index = {(subject, topic): concepts for subject, topic, concepts in groups}
    for entry in votes:
        concepts = group_index.get((entry["subject"], entry["topic"]))
        if concepts is None:
            raise SystemExit("Taxonomy vote refers to a removed topic; archive and adjudicate it")
        system, user = review_prompt(entry["subject"], entry["topic"], concepts,
                                     texts, entry["slot"])
        # A catalog-wide correction does not invalidate a blind vote whose
        # *exact topic prompt* and official source PDF bytes are unchanged.
        if (entry["reference_hash"] != reference_hash or
                entry.get("prompt_hash") != digest([system, user])):
            raise SystemExit("Taxonomy vote prompt changed; preserve the log and adjudicate the stale vote")
        by_group[entry["subject"], entry["topic"]].append(entry)
    output = []
    for subject, topic, concepts in groups:
        entries = by_group.get((subject, topic), [])
        topic_votes = Counter(entry["vote"]["topic_verdict"] for entry in entries)
        topic_winner, topic_count = topic_votes.most_common(1)[0] if topic_votes else ("not_reviewed", 0)
        topic_status = ("consensus_" + topic_winner
                        if len(entries) >= 3 and topic_count >= 3 else "needs_review")
        gap_votes = Counter(normalized(name) for entry in entries
                            for name in set(entry["vote"]["missing_microtopics"]))
        gap_names = {normalized(name): name for entry in entries
                     for name in entry["vote"]["missing_microtopics"]}
        missing_proposals = [{"name": gap_names[key], "vote_count": count}
                             for key, count in gap_votes.most_common()]
        decisions = []
        for concept in concepts:
            values = []
            for entry in entries:
                item = next(x for x in entry["vote"]["micro_decisions"]
                            if x["concept_id"] == concept["id"])
                values.append((item["verdict"], item["alias_target_id"]))
            counts = Counter(values)
            best, count = counts.most_common(1)[0] if counts else (("not_reviewed", ""), 0)
            status = "consensus_" + best[0] if len(entries) >= 3 and count >= 3 else "needs_review"
            decisions.append({**concept, "status": status, "alias_target_id": best[1]
                              if status == "consensus_alias" else None,
                              "vote_count": len(entries), "agreement_count": count})
        output.append({"subject": subject, "topic": topic, "vote_count": len(entries),
                       "topic_status": topic_status,
                       "missing_microtopic_proposals": missing_proposals,
                       "concepts": decisions})
    atomic_json(WORK / "taxonomy_review.json", {
        "reference_hash": reference_hash, "catalog_hash": catalog_hash,
        "raw_catalog_hash": digest([item for _, _, concepts in groups for item in concepts]),
        "topics": output, "summary": dict(Counter(concept["status"]
                            for group in output for concept in group["concepts"]))})
    print("Taxonomy review: " + str(dict(Counter(concept["status"]
          for group in output for concept in group["concepts"]))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "report"])
    parser.add_argument("--limit", type=int, help="Review only the first N topics")
    args = parser.parse_args()
    if args.command == "run":
        run(args.limit)
    else:
        report()
