#!/usr/bin/env python3
"""No-API handoff and strict import for independent browser-based reviews.

This program never contacts an AI provider. A browser operator must send the
generated prompt to the named site and save the site's JSON answer to a file.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from audit import (WEB_CONFIG, WORK, append_jsonl, atomic_json, digest, load_jsonl, manifest,
                   normalized, prompt, read_json, taxonomy_blockers, taxonomy_gate,
                   validate_vote, vote_key)
from taxonomy_review import (grouped_catalog, references, report as taxonomy_report,
                             review_prompt, validate as validate_taxonomy)


def slots() -> list[dict[str, str]]:
    return read_json(WEB_CONFIG)["slots"]


def slot_index(name: str) -> int:
    names = [item["slot"] for item in slots()]
    if name not in names:
        raise SystemExit(f"Unknown web slot: {name}; choose one of {names}")
    return names.index(name)


def check_url(name: str, url: str) -> None:
    host = urlparse(url).hostname
    allowed = slots()[slot_index(name)]["site"]
    if urlparse(url).scheme != "https" or not host or not (
        host == allowed or host.endswith("." + allowed)
    ):
        raise SystemExit(f"Conversation URL must use https://{allowed}/")


def answer(path: Path) -> dict:
    body = path.read_text(encoding="utf-8-sig").strip()
    if body.startswith("```json") and body.endswith("```"):
        body = body[7:-3].strip()
    result = json.loads(body)
    if not isinstance(result, dict):
        raise SystemExit("Browser answer must be a JSON object")
    return result


def handoff(text: str, path: Path | None) -> None:
    if path is None:
        print(text)
        return
    resolved = path.resolve()
    if not resolved.is_relative_to(WORK.resolve()):
        raise SystemExit("Prompt output must be inside audit_pipeline/work")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(text, encoding="utf-8")
    print(f"Prompt saved to {resolved}")


def indexed_votes(path: Path, identity_fields: tuple[str, ...]) -> dict[tuple, dict]:
    output = {}
    for entry in load_jsonl(path):
        key = tuple(entry[field] for field in identity_fields)
        if key in output:
            raise SystemExit(f"Duplicate saved review: {key}")
        if entry.get("slot") not in {item["slot"] for item in slots()}:
            raise SystemExit("Found a non-web review in the vote log; refusing to mix methods")
        output[key] = entry
    return output


def checked_taxonomy_history(groups: list[tuple], texts: dict[str, str]) -> dict[tuple, dict]:
    history = indexed_votes(WORK / "taxonomy_votes.jsonl", ("subject", "topic", "slot"))
    group_index = {(subject, topic): concepts for subject, topic, concepts in groups}
    _, reference_hash = references()
    for (subject, topic, name), entry in history.items():
        concepts = group_index.get((subject, topic))
        if concepts is None:
            raise SystemExit("Saved taxonomy vote refers to a removed topic")
        system, user = review_prompt(subject, topic, concepts, texts, name)
        if (entry["reference_hash"] != reference_hash or
                entry.get("prompt_hash") != digest([system, user])):
            raise SystemExit("Saved taxonomy vote was made against a changed topic prompt")
    return history


def has_three_matching(keys: list[tuple]) -> bool:
    return bool(keys) and max(Counter(keys).values()) >= 3


def frozen_catalog(data: dict) -> tuple[list[dict], dict[str, str], str]:
    """Export one exact allowed label map, or stop before any question review."""
    historical_paths = {(item.get("subject"), item.get("topic")) for item in data["catalog"]}
    required = {
        ("Information Systems and Software Engineering", "Requirements and Feasibility Analysis"),
        ("Web Technologies", "HTML and Document Structure"),
        ("Engineering Mathematics", "Numerical Methods (Historical CS)"),
    }
    if any(row["question"].get("paper_id") == "GATE_CS_2011" for row in data["questions"]) \
            and not required <= historical_paths:
        raise SystemExit(
            "Question audit blocked: historical Software Engineering, Web Technologies, "
            "or Numerical Methods labels are missing. Add and review the historical map "
            "before freezing it."
        )
    review_path = WORK / "taxonomy_review.json"
    if not review_path.exists():
        raise SystemExit("Question audit blocked: taxonomy review has not been completed")
    review = read_json(review_path)
    if review.get("raw_catalog_hash") != data["catalog_hash"]:
        raise SystemExit("Question audit blocked: taxonomy review is stale")
    blockers = taxonomy_blockers(data, review)
    if blockers:
        raise SystemExit("Question audit blocked: taxonomy is not frozen: " +
                         "; ".join(blockers[:5]) +
                         (f"; and {len(blockers) - 5} more" if len(blockers) > 5 else ""))
    approved, aliases = taxonomy_gate(data)
    allowed = [item for item in data["catalog"] if item["id"] in approved]
    if not allowed:
        raise SystemExit("Question audit blocked: frozen label map is empty")
    label_map = {"version": 1, "raw_catalog_hash": data["catalog_hash"],
                 "taxonomy_review_hash": digest(review), "labels": allowed,
                 "aliases": dict(sorted(aliases.items()))}
    label_hash = digest(label_map)
    atomic_json(WORK / "frozen_labels.json", {**label_map, "label_map_hash": label_hash})
    return allowed, aliases, label_hash


def require_source_ready(row: dict) -> None:
    """Never ask a model to confidently classify an unverified transcription."""
    flags = row.get("source_flags", [])
    if flags:
        raise SystemExit(
            f"Question audit blocked at {row['id']}: source is not ready "
            f"({', '.join(flags)}). Verify its official paper, question number, "
            "text/options, and any required image before resuming."
        )


def question_ready(row: dict, name: str, history: dict, aliases: dict[str, str]) -> bool:
    index = slot_index(name)
    names = [item["slot"] for item in slots()]
    if (row["id"], name) in history:
        return False
    if not all((row["id"], earlier) in history for earlier in names[:index]):
        return False
    if index >= 3:
        earlier = [history[row["id"], slot] for slot in names[:index]]
        if has_three_matching([vote_key(item["vote"], aliases) for item in earlier]):
            return False
    return True


def question_next(name: str, output: Path | None) -> None:
    data = manifest()
    allowed, aliases, _ = frozen_catalog(data)
    history = indexed_votes(WORK / "votes.jsonl", ("id", "slot"))
    for row in data["questions"]:
        if question_ready(row, name, history, aliases):
            require_source_ready(row)
            system, user = prompt(row, allowed, name)
            handoff("SYSTEM INSTRUCTION\n" + system + "\n\nQUESTION AND ALLOWED TAXONOMY\n" + user +
                    "\n\nReturn only one JSON object, with no Markdown fences.", output)
            print(f"Question ID: {row['id']}; slot: {name}")
            return
    print(f"No pending question for {name}")


def question_submit(name: str, question_id: str, model: str, url: str, path: Path) -> None:
    check_url(name, url)
    if not model.strip():
        raise SystemExit("Record the actual model selected on the website")
    data = manifest()
    row = next((item for item in data["questions"] if item["id"] == question_id), None)
    if row is None:
        raise SystemExit(f"Unknown question ID: {question_id}")
    history = indexed_votes(WORK / "votes.jsonl", ("id", "slot"))
    allowed, aliases, label_hash = frozen_catalog(data)
    if not question_ready(row, name, history, aliases):
        raise SystemExit("Review is already saved, out of order, or unnecessary escalation vote")
    require_source_ready(row)
    vote = validate_vote(answer(path), row, {item["id"]: item for item in allowed})
    system, user = prompt(row, allowed, name)
    append_jsonl(WORK / "votes.jsonl", {
        "id": question_id, "slot": name, "provider": "web", "model": model.strip(),
        "conversation_url": url, "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "question_hash": row["question_hash"], "catalog_hash": data["catalog_hash"],
        "label_map_hash": label_hash,
        "prompt_hash": digest([system, user]), "vote": vote,
    })
    print(f"Saved independent web review for {question_id} / {name}")


def taxonomy_ready(group: tuple, name: str, history: dict) -> bool:
    subject, topic, _ = group
    index = slot_index(name)
    names = [item["slot"] for item in slots()]
    if (subject, topic, name) in history:
        return False
    if not all((subject, topic, earlier) in history for earlier in names[:index]):
        return False
    if index >= 3:
        first = [history[subject, topic, earlier]["vote"] for earlier in names[:index]]
        keys = [(tuple(sorted((item["concept_id"], item["verdict"], item["alias_target_id"])
                              for item in vote["micro_decisions"])),
                 tuple(sorted(normalized(item) for item in vote["missing_microtopics"])))
                for vote in first]
        topic_keys = [vote["topic_verdict"] for vote in first]
        if has_three_matching(list(zip(keys, topic_keys))):
            return False
    return True


def taxonomy_next(name: str, output: Path | None) -> None:
    groups = grouped_catalog()
    texts, _ = references()
    history = checked_taxonomy_history(groups, texts)
    for group in groups:
        if taxonomy_ready(group, name, history):
            subject, topic, concepts = group
            system, user = review_prompt(subject, topic, concepts, texts, name)
            handoff("SYSTEM INSTRUCTION\n" + system + "\n\nSYLLABUS AND CANDIDATE TAXONOMY\n" + user +
                    "\n\nReturn only one JSON object, with no Markdown fences.", output)
            print(f"Taxonomy topic: {subject} / {topic}; slot: {name}")
            return
    print(f"No pending taxonomy topic for {name}")


def taxonomy_submit(name: str, subject: str, topic: str, model: str,
                    url: str, path: Path) -> None:
    check_url(name, url)
    if not model.strip():
        raise SystemExit("Record the actual model selected on the website")
    groups = grouped_catalog()
    group = next((item for item in groups if item[:2] == (subject, topic)), None)
    if group is None:
        raise SystemExit("Unknown taxonomy topic")
    texts, reference_hash = references()
    history = checked_taxonomy_history(groups, texts)
    if not taxonomy_ready(group, name, history):
        raise SystemExit("Review is already saved, out of order, or unnecessary escalation vote")
    vote = answer(path)
    validate_taxonomy(vote, group[2])
    system, user = review_prompt(subject, topic, group[2], texts, name)
    append_jsonl(WORK / "taxonomy_votes.jsonl", {
        "subject": subject, "topic": topic, "slot": name, "provider": "web",
        "model": model.strip(), "conversation_url": url,
        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "reference_hash": reference_hash, "catalog_hash": digest(groups),
        "prompt_hash": digest([system, user]), "vote": vote,
    })
    print(f"Saved independent web taxonomy review for {subject} / {topic} / {name}")
    taxonomy_report()


def next_job(kind: str) -> dict | None:
    """Return one fully specified browser job in record/slot order."""
    names = [item["slot"] for item in slots()]
    if kind in ("taxonomy", "all"):
        groups = grouped_catalog()
        texts, _ = references()
        history = checked_taxonomy_history(groups, texts)
        for subject, topic, concepts in groups:
            for name in names:
                if taxonomy_ready((subject, topic, concepts), name, history):
                    system, user = review_prompt(subject, topic, concepts, texts, name)
                    return {"kind": "taxonomy", "subject": subject, "topic": topic,
                            "slot": name, "prompt_hash": digest([system, user]),
                            "prompt": "SYSTEM INSTRUCTION\n" + system +
                            "\n\nSYLLABUS AND CANDIDATE TAXONOMY\n" + user +
                            "\n\nReturn only one JSON object, with no Markdown fences."}
    if kind in ("question", "all"):
        data = manifest()
        allowed, aliases, label_hash = frozen_catalog(data)
        history = indexed_votes(WORK / "votes.jsonl", ("id", "slot"))
        for row in data["questions"]:
            for name in names:
                if question_ready(row, name, history, aliases):
                    require_source_ready(row)
                    system, user = prompt(row, allowed, name)
                    return {"kind": "question", "id": row["id"], "slot": name,
                            "question_hash": row["question_hash"],
                            "source_image": row.get("reference", {}).get("source_image"),
                            "label_map_hash": label_hash,
                            "prompt_hash": digest([system, user]),
                            "prompt": "SYSTEM INSTRUCTION\n" + system +
                            "\n\nQUESTION AND ALLOWED TAXONOMY\n" + user +
                            "\n\nReturn only one JSON object, with no Markdown fences."}
    return None


def progress() -> None:
    questions = indexed_votes(WORK / "votes.jsonl", ("id", "slot"))
    taxonomy = indexed_votes(WORK / "taxonomy_votes.jsonl", ("subject", "topic", "slot"))
    by_slot = defaultdict(int)
    for _, slot in questions:
        by_slot[slot] += 1
    print(f"Question web reviews: {len(questions)} across {len({qid for qid, _ in questions})} questions")
    print("By slot:", dict(by_slot))
    print(f"Taxonomy web reviews: {len(taxonomy)} across "
          f"{len({(subject, topic) for subject, topic, _ in taxonomy})} topics")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("question-next", "taxonomy-next"):
        item = sub.add_parser(command)
        item.add_argument("--slot", required=True)
        item.add_argument("--out", type=Path)
    for command in ("question-submit", "taxonomy-submit"):
        item = sub.add_parser(command)
        item.add_argument("--slot", required=True)
        item.add_argument("--model", required=True)
        item.add_argument("--url", required=True)
        item.add_argument("--file", required=True, type=Path)
        if command == "question-submit":
            item.add_argument("--id", required=True)
        else:
            item.add_argument("--subject", required=True)
            item.add_argument("--topic", required=True)
    sub.add_parser("progress")
    job = sub.add_parser("job-next")
    job.add_argument("--kind", choices=("taxonomy", "question", "all"), default="all")
    args = parser.parse_args()
    if args.command == "question-next":
        question_next(args.slot, args.out)
    elif args.command == "taxonomy-next":
        taxonomy_next(args.slot, args.out)
    elif args.command == "question-submit":
        question_submit(args.slot, args.id, args.model, args.url, args.file)
    elif args.command == "taxonomy-submit":
        taxonomy_submit(args.slot, args.subject, args.topic, args.model, args.url, args.file)
    elif args.command == "job-next":
        print(json.dumps(next_job(args.kind), ensure_ascii=False))
    else:
        progress()


if __name__ == "__main__":
    main()
