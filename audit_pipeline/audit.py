#!/usr/bin/env python3
"""Source-aware, multi-model audit of the GATE question bank.

This tool never edits Q.json or golden_taxonomy.json. Runtime files live in
audit_pipeline/work and are resumable. A model vote is evidence, not proof.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
QUESTIONS = ROOT / "Q.json"
TAXONOMY = ROOT / "golden_taxonomy.json"
CONFIG = HERE / "config.json"
WEB_CONFIG = HERE / "web_config.json"
REGISTRY = HERE / "source_registry.json"
AUTO_REGISTRY = WORK / "source_registry_auto.json"
SOURCE_FLAG_VERSION = 2
VOTE_FIELDS = (
    "status", "concept_id", "tested_skill", "solution_outline", "evidence_quotes",
    "explanation", "confidence", "proposed_subject", "proposed_topic",
    "proposed_micro_topic",
)
STATUSES = {"accepted", "taxonomy_gap", "evidence_unavailable", "ambiguous"}
VISUAL = re.compile(
    r"\b(figure|figures|diagram|panel|panels|shown below|shown in the figure|"
    r"following circuit|same circuit|expression tree|graphs? with the following structures)\b",
    re.I,
)
PLACEHOLDER = re.compile(
    r"\[[^\]]*(?:figure|diagram|image|graph|pseudocode|omitted|table of)[^\]]*\]",
    re.I,
)
MISSING_VISUAL_MARKER = re.compile(r"(?:\.\s*){2,}(?=Which|If|Consider|$)", re.I)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def append_jsonl(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def dotenv_keys() -> set[str]:
    """Inspect key names only; never print or copy secret values."""
    found = {key for key, value in os.environ.items() if value}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip().startswith("#") and "=" in line:
                name, value = line.split("=", 1)
                if value.strip():
                    found.add(name.strip())
    return found


def secret(name: str) -> str:
    if os.getenv(name):
        return os.environ[name]
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                if key.strip() == name:
                    return value.strip().strip('"').strip("'")
    return ""


def catalog_from_tree(tree: dict[str, Any]) -> list[dict[str, str]]:
    result = []
    for subject, topics in tree.items():
        for topic, data in topics.items():
            for micro in data.get("micro_topics", []):
                path = [subject, topic, micro]
                result.append({
                    "id": "mt_" + digest(path)[:16],
                    "subject": subject,
                    "topic": topic,
                    "micro_topic": micro,
                })
    return result


def compact_catalog(catalog: list[dict[str, str]]) -> str:
    """Group paths to avoid repeating subject/topic JSON keys 614 times."""
    lines = []
    current_subject = None
    current_topic = None
    for item in catalog:
        if item["subject"] != current_subject:
            current_subject = item["subject"]
            current_topic = None
            lines.append("SUBJECT: " + current_subject)
        if item["topic"] != current_topic:
            current_topic = item["topic"]
            lines.append("  TOPIC: " + current_topic)
        lines.append(f"    {item['id']} | {item['micro_topic']}")
    return "\n".join(lines)


def normalized(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def taxonomy_issues(catalog: list[dict[str, str]]) -> list[dict[str, Any]]:
    by_topic: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for item in catalog:
        by_topic[item["subject"], item["topic"]].append(item)
    issues = []
    for (subject, topic), entries in by_topic.items():
        for i, left in enumerate(entries):
            for right in entries[i + 1:]:
                a, b = left["micro_topic"], right["micro_topic"]
                similarity = SequenceMatcher(None, normalized(a), normalized(b)).ratio()
                if similarity >= 0.87:
                    issues.append({"subject": subject, "topic": topic,
                                   "concept_ids": [left["id"], right["id"]],
                                   "names": [a, b], "similarity": round(similarity, 3),
                                   "status": "candidate_duplicate"})
    return issues


def cross_paper_collisions(questions: list[dict[str, Any]], minimum: int = 10) -> list[dict[str, Any]]:
    """Identify near-copied paper groups; never merge them automatically."""
    texts: dict[str, set[str]] = defaultdict(set)
    for question in questions:
        value = str(question.get("question_text", "")).strip()
        if value:
            texts[str(question.get("paper_id", ""))].add(value)
    return [{"paper_ids": [left, right], "shared_question_texts": count}
            for left, right in combinations(sorted(texts), 2)
            if (count := len(texts[left] & texts[right])) >= minimum]


def source_flags(question: dict[str, Any], reference: dict[str, Any]) -> list[str]:
    flags = []
    text = str(question.get("question_text", ""))
    if not text.strip():
        flags.append("missing_question_text")
    if question.get("question_number") is None and reference.get("question_number") is None:
        flags.append("question_number_unlinked")
    if not reference.get("official_paper_url"):
        flags.append("official_paper_unlinked")
    if not reference.get("source_text_verified"):
        flags.append("source_text_unverified")
    if (VISUAL.search(text) or PLACEHOLDER.search(text) or MISSING_VISUAL_MARKER.search(text)) \
            and not reference.get("assets_verified"):
        flags.append("possible_missing_figure_or_code")
    return flags


def prepare() -> None:
    questions = read_json(QUESTIONS)
    tree = read_json(TAXONOMY)
    registry = read_json(REGISTRY) if REGISTRY.exists() else {}
    automatic = read_json(AUTO_REGISTRY) if AUTO_REGISTRY.exists() else {}
    catalog = catalog_from_tree(tree)
    existing = WORK / "manifest.json"
    source_hash, taxonomy_hash = digest(questions), digest(tree)
    registry_hash = digest([registry, automatic])
    if existing.exists():
        old = read_json(existing)
        changed = (old["source_hash"] != source_hash or old["taxonomy_hash"] != taxonomy_hash
                   or old.get("registry_hash") != registry_hash
                   or "paper_collisions" not in old
                   or old.get("source_flag_version") != SOURCE_FLAG_VERSION)
        if changed and (WORK / "votes.jsonl").exists():
            raise SystemExit("An input changed. Archive the work directory before preparing a new run; old votes cannot be reused.")
        if not changed:
            print(f"Already prepared: {len(old['questions'])} questions, {len(old['catalog'])} concepts")
            return
    records = []
    seen = set()
    for index, question in enumerate(questions):
        qid = f"q{index + 1:04d}_{digest([question.get('paper_id'), question.get('question_text')])[:8]}"
        if qid in seen:
            raise SystemExit(f"Duplicate generated question ID: {qid}")
        seen.add(qid)
        reference = dict(registry.get(question.get("paper_id", ""), {}))
        reference.update(registry.get(qid, {}))
        reference.update(automatic.get(qid, {}))
        records.append({"id": qid, "index": index,
                        "question_hash": digest(question), "question": question,
                        "reference": reference, "source_flags": source_flags(question, reference)})
    manifest = {"version": 1, "source_flag_version": SOURCE_FLAG_VERSION,
                "source_hash": source_hash, "taxonomy_hash": taxonomy_hash,
                "registry_hash": registry_hash,
                "catalog_hash": digest(catalog), "questions": records, "catalog": catalog,
                "paper_collisions": cross_paper_collisions(questions),
                "taxonomy_issues": taxonomy_issues(catalog)}
    atomic_json(existing, manifest)
    print(f"Prepared {len(records)} questions and {len(catalog)} candidate concepts")
    print(f"Potential duplicate concept pairs: {len(manifest['taxonomy_issues'])}")
    print(f"Cross-paper dataset collisions: {len(manifest['paper_collisions'])}")
    print(f"Source flags: {dict(Counter(flag for row in records for flag in row['source_flags']))}")


def manifest() -> dict[str, Any]:
    if not (WORK / "manifest.json").exists():
        raise SystemExit("Run 'prepare' first")
    result = read_json(WORK / "manifest.json")
    current_registry = read_json(REGISTRY) if REGISTRY.exists() else {}
    automatic = read_json(AUTO_REGISTRY) if AUTO_REGISTRY.exists() else {}
    if (result["source_hash"] != digest(read_json(QUESTIONS))
            or result["taxonomy_hash"] != digest(read_json(TAXONOMY))
            or result.get("registry_hash") != digest([current_registry, automatic])
            or result.get("source_flag_version") != SOURCE_FLAG_VERSION):
        raise SystemExit("Input changed since prepare; refusing to combine incompatible votes")
    return result


def preflight(config: dict[str, Any]) -> bool:
    names = dotenv_keys()
    required = {slot["key_env"] for slot in config["reviewers"]}
    required.update(slot["vision_key_env"] for slot in config["reviewers"]
                    if slot.get("vision_key_env"))
    missing = sorted(required - names)
    for slot in config["reviewers"]:
        print(f"{slot['slot']}: {slot['provider']} / {slot['model']} / key {'available' if slot['key_env'] in names else 'missing'}")
        if slot.get("vision_model"):
            print(f"  visual: {slot.get('vision_provider', slot['provider'])} / {slot['vision_model']}")
    if missing:
        print("Missing environment keys: " + ", ".join(missing))
    print("Browser tabs are not used by this resumable API workflow.")
    return not missing


def schema() -> dict[str, Any]:
    properties: dict[str, Any] = {
        "status": {"type": "string", "enum": sorted(STATUSES)},
        "concept_id": {"type": "string"},
        "tested_skill": {"type": "string"},
        "solution_outline": {"type": "string"},
        "evidence_quotes": {"type": "array", "items": {"type": "string"}},
        "explanation": {"type": "string"},
        "confidence": {"type": "number"},
        "proposed_subject": {"type": "string"},
        "proposed_topic": {"type": "string"},
        "proposed_micro_topic": {"type": "string"},
    }
    return {"type": "object", "additionalProperties": False,
            "properties": properties, "required": list(VOTE_FIELDS)}


def prompt(row: dict[str, Any], catalog: list[dict[str, str]], role: str) -> tuple[str, str]:
    question = row["question"]
    visible = {key: question.get(key) for key in
               ("year", "paper_id", "question_number", "question_text", "choices", "question_type", "marks")}
    instruction = (
        "Classify the single primary skill required to solve this GATE question. "
        "Return JSON with the exact requested fields. Old dataset labels are deliberately hidden. "
        "Use an existing concept_id only when its full subject/topic/micro-topic path is semantically correct. "
        "If the taxonomy lacks the precise concept, return taxonomy_gap and propose names; never choose a merely similar label. "
        "If the text, figure, code, or options needed for interpretation are missing, return evidence_unavailable. "
        "If genuinely ambiguous, return ambiguous. In solution_outline, give an independently checkable "
        "derivation of the answer or tested rule, including necessary calculations or logical steps; "
        "do not rely on merely naming the topic. Give evidence_quotes copied exactly "
        "from question_text or choices. Self-reported confidence is diagnostic, not a correctness certificate. "
        f"Your independent role is {role}. Do not infer an earlier model's answer."
    )
    material_flags = [flag for flag in row["source_flags"] if flag in
                      ("missing_question_text", "possible_missing_figure_or_code")]
    payload = {"question": visible, "material_flags": material_flags,
               "official_source": {key: row.get("reference", {}).get(key) for key in
                                   ("official_paper_url", "question_number", "source_page")},
               "source_flags": row["source_flags"],
               "allowed_concepts": compact_catalog(catalog),
               "required_json_example": {key: ([] if key == "evidence_quotes" else 0.5 if key == "confidence" else "")
                                         for key in VOTE_FIELDS}}
    return instruction, json.dumps(payload, ensure_ascii=False)


def request_json(slot: dict[str, str], system: str, user: str,
                 image_path: str | None = None,
                 output_schema: dict[str, Any] | None = None,
                 schema_name: str = "gate_audit_vote",
                 max_tokens: int = 8192) -> tuple[dict[str, Any], str, str]:
    provider = slot.get("vision_provider", slot["provider"]) if image_path else slot["provider"]
    key_name = slot.get("vision_key_env", slot["key_env"]) if image_path else slot["key_env"]
    key = secret(key_name)
    if not key:
        raise RuntimeError(f"Missing {key_name}")
    model = slot.get("vision_model", slot["model"]) if image_path else slot["model"]
    image_url = None
    if image_path:
        path = Path(image_path).resolve()
        if not path.is_relative_to((WORK / "sources").resolve()) or path.suffix.lower() != ".png":
            raise RuntimeError("Source image must be a PNG in audit_pipeline/work/sources")
        image_url = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    if provider == "openai":
        url = "https://api.openai.com/v1/responses"
        user_content: Any = user
        if image_url:
            user_content = [{"type": "input_text", "text": user},
                            {"type": "input_image", "image_url": image_url, "detail": "high"}]
        body = {"model": model, "store": False, "max_output_tokens": max_tokens,
                "reasoning": {"effort": slot.get("effort", "high")},
                "input": [{"role": "system", "content": system},
                          {"role": "user", "content": user_content}],
                "text": {"format": {"type": "json_schema", "name": schema_name,
                                    "strict": True, "schema": output_schema or schema()}}}
    elif provider == "deepseek":
        url = "https://api.deepseek.com/chat/completions"
        if image_url and model != "deepseek-flash":
            raise RuntimeError("DeepSeek image input requires deepseek-flash")
        user_content = user
        if image_url:
            user_content = [{"type": "text", "text": user},
                            {"type": "image_url", "image_url": {"url": image_url}}]
        body = {"model": model, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user_content}],
                "response_format": {"type": "json_object"},
                "thinking": {"type": "enabled"}}
    elif provider == "groq":
        if image_url:
            raise RuntimeError("Groq GPT-OSS does not support source images")
        url = "https://api.groq.com/openai/v1/chat/completions"
        body = {"model": model, "reasoning_effort": slot.get("effort", "high"),
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": schema_name, "strict": True, "schema": output_schema or schema()}}}
    else:
        raise RuntimeError(f"Unsupported provider {provider}")
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    call = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {key}",
                                                   "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(call, timeout=180) as response:
                result = json.load(response)
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read(400).decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(min(30, 2 ** attempt * 3))
                continue
            raise RuntimeError(f"{provider} HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 3:
                time.sleep(min(30, 2 ** attempt * 3))
                continue
            raise RuntimeError(f"{provider} connection error: {exc}") from exc
    if provider in ("deepseek", "groq"):
        content = result["choices"][0]["message"]["content"]
    else:
        content = "".join(part.get("text", "") for item in result.get("output", [])
                          if item.get("type") == "message" for part in item.get("content", [])
                          if part.get("type") == "output_text")
    if not content:
        raise RuntimeError(f"{provider} returned no output text")
    return json.loads(content), model, provider


def validate_vote(vote: dict[str, Any], row: dict[str, Any], concepts: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(vote, dict) or set(vote) != set(VOTE_FIELDS):
        raise ValueError("Vote fields do not match schema")
    if vote["status"] not in STATUSES:
        raise ValueError("Unknown status")
    if not isinstance(vote["confidence"], (int, float)) or not 0 <= vote["confidence"] <= 1:
        raise ValueError("Confidence outside 0..1")
    if not isinstance(vote["evidence_quotes"], list) or not vote["evidence_quotes"]:
        raise ValueError("Missing evidence quotes")
    source = row["question"].get("question_text", "") + "\n" + "\n".join(
        str(choice) for choice in row["question"].get("choices", []))
    for quote in vote["evidence_quotes"]:
        if not isinstance(quote, str) or not quote.strip() or quote not in source:
            raise ValueError("Evidence quote does not occur in question or choices")
    for key in ("tested_skill", "solution_outline", "explanation"):
        if not isinstance(vote[key], str) or not vote[key].strip():
            raise ValueError(f"Missing {key}")
    if vote["status"] == "accepted" and vote["concept_id"] not in concepts:
        raise ValueError("Accepted vote has an unknown concept ID")
    if vote["status"] == "taxonomy_gap" and not all(vote[k].strip() for k in
        ("proposed_subject", "proposed_topic", "proposed_micro_topic")):
        raise ValueError("Taxonomy gap without proposed path")
    return vote


def vote_key(vote: dict[str, Any], aliases: dict[str, str] | None = None) -> tuple[str, ...]:
    if vote["status"] == "accepted":
        return ("accepted", (aliases or {}).get(vote["concept_id"], vote["concept_id"]))
    if vote["status"] == "taxonomy_gap":
        return ("taxonomy_gap", *(normalized(vote[k]) for k in
                ("proposed_subject", "proposed_topic", "proposed_micro_topic")))
    return (vote["status"],)


def taxonomy_blockers(data: dict[str, Any], review: dict[str, Any]) -> list[str]:
    """Reasons the candidate vocabulary cannot yet be used as fixed labels."""
    issues = []
    expected = {(item["subject"], item["topic"]) for item in data["catalog"]}
    groups = review.get("topics", [])
    actual = {(group["subject"], group["topic"]) for group in groups}
    if actual != expected or len(groups) != len(expected):
        issues.append("not every syllabus topic has one reviewed entry")
    catalog_ids = {item["id"] for item in data["catalog"]}
    seen_ids = []
    approved = set()
    aliases = {}
    for group in groups:
        name = f'{group["subject"]} / {group["topic"]}'
        if group.get("topic_status") != "consensus_keep":
            issues.append(f"topic not approved: {name}")
        if any(item.get("vote_count", 0) >= 3 for item in
               group.get("missing_microtopic_proposals", [])):
            issues.append(f"agreed missing micro-topic: {name}")
        for concept in group.get("concepts", []):
            seen_ids.append(concept["id"])
            if concept.get("status") == "consensus_keep":
                approved.add(concept["id"])
            elif concept.get("status") == "consensus_alias":
                aliases[concept["id"]] = concept.get("alias_target_id")
            else:
                issues.append(f'concept not resolved: {concept["id"]}')
    if set(seen_ids) != catalog_ids or len(seen_ids) != len(catalog_ids):
        issues.append("reviewed concept IDs do not match the candidate catalog")
    for source, target in aliases.items():
        if target not in approved or source == target:
            issues.append(f"invalid alias target: {source}")
    names = set()
    for item in data["catalog"]:
        if item["id"] not in approved:
            continue
        key = (item["subject"], item["topic"], normalized(item["micro_topic"]))
        if key in names:
            issues.append(f"duplicate canonical name: {item['subject']} / {item['topic']} / {item['micro_topic']}")
        names.add(key)
    return issues


def taxonomy_gate(data: dict[str, Any]) -> tuple[set[str], dict[str, str]]:
    path = WORK / "taxonomy_review.json"
    if not path.exists():
        return set(), {}
    review = read_json(path)
    if review.get("raw_catalog_hash") != data["catalog_hash"]:
        raise SystemExit("Taxonomy review is stale; rerun its report")
    if taxonomy_blockers(data, review):
        return set(), {}
    concepts = [concept for group in review["topics"]
                if group.get("topic_status") == "consensus_keep"
                for concept in group["concepts"]]
    approved = {concept["id"] for concept in concepts if concept["status"] == "consensus_keep"}
    aliases = {concept["id"]: concept["alias_target_id"] for concept in concepts
               if concept["status"] == "consensus_alias"
               and concept["alias_target_id"] in approved}
    return approved, aliases


def decide(row: dict[str, Any], votes: list[dict[str, Any]],
           approved_ids: set[str] | None = None,
           aliases: dict[str, str] | None = None) -> dict[str, Any]:
    counts = Counter(vote_key(v["vote"], aliases) for v in votes)
    best, count = counts.most_common(1)[0]
    strong = len(votes) >= 3 and count >= 3
    blocking_source = any(flag in row["source_flags"] for flag in
                          ("missing_question_text", "possible_missing_figure_or_code", "source_text_unverified",
                           "official_paper_unlinked", "question_number_unlinked"))
    taxonomy_approved = approved_ids is None or (best[0] == "accepted" and best[1] in approved_ids)
    if strong and best[0] == "accepted" and not blocking_source and taxonomy_approved:
        status = "accepted"
    elif best[0] == "accepted" and count >= 2:
        status = "provisional"
    else:
        status = "unresolved"
    return {"id": row["id"], "status": status,
            "concept_id": best[1] if best[0] == "accepted" and status != "unresolved" else None,
            "winning_vote_count": count, "votes": len(votes),
            "source_flags": row["source_flags"], "taxonomy_approved": taxonomy_approved,
            "vote_distribution":
            [{"key": list(key), "count": value} for key, value in counts.items()]}


def run(limit: int | None) -> None:
    raise SystemExit("API mode is disabled for this project. Use web_review.py for browser reviews.")
    data = manifest()
    config = read_json(CONFIG)
    if not preflight(config):
        raise SystemExit("Configure API keys before running external model calls")
    catalog = data["catalog"]
    approved_ids, aliases = taxonomy_gate(data)
    concepts = {item["id"]: item for item in catalog}
    slots = config["reviewers"]
    if len(slots) < 3 or len({item["slot"] for item in slots}) != len(slots):
        raise SystemExit("Configure at least three uniquely named review slots")
    vote_log = WORK / "votes.jsonl"
    history = {(vote["id"], vote["slot"]): vote for vote in load_jsonl(vote_log)}
    processed = 0
    for row in data["questions"]:
        if limit is not None and processed >= limit:
            break
        votes = []
        for slot_index, slot in enumerate(slots):
            if slot_index >= 3 and votes:
                trial = decide(row, votes, approved_ids, aliases)
                if trial["status"] == "accepted" or trial["winning_vote_count"] >= 3:
                    break
            identity = (row["id"], slot["slot"])
            if identity in history:
                entry = history[identity]
                if entry["question_hash"] != row["question_hash"] or entry["catalog_hash"] != data["catalog_hash"]:
                    raise SystemExit("Vote log input hash mismatch")
            else:
                system, user = prompt(row, catalog, slot["slot"])
                raw, used_model, used_provider = request_json(
                    slot, system, user, row["reference"].get("source_image"))
                vote = validate_vote(raw, row, concepts)
                entry = {"id": row["id"], "slot": slot["slot"], "provider": used_provider,
                         "model": used_model, "question_hash": row["question_hash"],
                         "catalog_hash": data["catalog_hash"], "prompt_hash": digest([system, user]),
                         "vote": vote}
                append_jsonl(vote_log, entry)
                history[identity] = entry
            votes.append(entry)
        processed += 1
        outcome = decide(row, votes, approved_ids, aliases)
        print(f"{row['id']}: {outcome['status']} ({outcome['winning_vote_count']}/{outcome['votes']} votes)", flush=True)
    report()


def report() -> None:
    data = manifest()
    log = load_jsonl(WORK / "votes.jsonl")
    if log:
        frozen_path = WORK / "frozen_labels.json"
        review_path = WORK / "taxonomy_review.json"
        if not frozen_path.exists() or not review_path.exists():
            raise SystemExit("Question votes exist without a frozen taxonomy label map")
        frozen = read_json(frozen_path)
        embedded_hash = frozen.pop("label_map_hash", None)
        if (embedded_hash != digest(frozen)
                or frozen.get("raw_catalog_hash") != data["catalog_hash"]
                or frozen.get("taxonomy_review_hash") != digest(read_json(review_path))
                or taxonomy_blockers(data, read_json(review_path))):
            raise SystemExit("Frozen label map is stale or invalid; refusing to mix votes")
        if any(entry.get("label_map_hash") != embedded_hash for entry in log):
            raise SystemExit("Question votes refer to different label maps")
    per_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    slots = {slot["slot"] for slot in read_json(WEB_CONFIG)["slots"]}
    known_ids = {row["id"] for row in data["questions"]}
    seen_votes = set()
    for entry in log:
        if entry["slot"] not in slots or entry["catalog_hash"] != data["catalog_hash"]:
            raise SystemExit("Vote log contains unknown slot or taxonomy hash")
        key = (entry["id"], entry["slot"])
        if entry["id"] not in known_ids or key in seen_votes:
            raise SystemExit("Vote log contains unknown question or duplicate slot")
        seen_votes.add(key)
        per_id[entry["id"]].append(entry)
    results = []
    catalog = {item["id"]: item for item in data["catalog"]}
    approved_ids, aliases = taxonomy_gate(data)
    for row in data["questions"]:
        votes = per_id.get(row["id"], [])
        outcome = decide(row, votes, approved_ids, aliases) if votes else {"id": row["id"], "status": "not_reviewed",
                                                 "concept_id": None, "winning_vote_count": 0,
                                                 "votes": 0, "source_flags": row["source_flags"],
                                                 "taxonomy_approved": False,
                                                 "vote_distribution": []}
        label = catalog.get(outcome["concept_id"])
        results.append({"id": row["id"], "index": row["index"], "source": row["question"],
                        "source_hash": row["question_hash"], "source_reference": row["reference"],
                        "audit": {**outcome, "label": label}})
    by_question: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in results:
        key = digest([normalized(item["source"].get("question_text", "")),
                      [normalized(str(choice)) for choice in item["source"].get("choices", [])]])
        by_question[key].append(item)
    legacy_conflicts = []
    for group in by_question.values():
        old_paths = {tuple(item["source"].get(field, "") for field in
                           ("subject", "topic", "micro_topic")) for item in group}
        if len(group) > 1 and len(old_paths) > 1:
            legacy_conflicts.append({"ids": [item["id"] for item in group],
                                     "old_paths": [list(path) for path in sorted(old_paths)]})
        labels = {item["audit"]["concept_id"] for item in group if item["audit"]["concept_id"]}
        if len(labels) > 1:
            for item in group:
                if item["audit"]["concept_id"]:
                    item["audit"]["cross_question_label_conflict"] = True
                    if item["audit"]["status"] == "accepted":
                        item["audit"]["status"] = "provisional"
    summary = dict(Counter(item["audit"]["status"] for item in results))
    payload = {"version": 1, "source_hash": data["source_hash"],
               "taxonomy_hash": data["taxonomy_hash"], "catalog_hash": data["catalog_hash"],
               "summary": summary, "total": len(results), "records": results}
    atomic_json(WORK / "audited_dataset.json", payload)
    gaps = []
    for entry in log:
        if entry["vote"]["status"] == "taxonomy_gap":
            gaps.append({"id": entry["id"], "slot": entry["slot"],
                         "proposed_path": [entry["vote"][key] for key in
                                           ("proposed_subject", "proposed_topic", "proposed_micro_topic")],
                         "explanation": entry["vote"]["explanation"]})
    atomic_json(WORK / "taxonomy_gap_proposals.json", gaps)
    atomic_json(WORK / "taxonomy_duplicate_candidates.json", data["taxonomy_issues"])
    atomic_json(WORK / "legacy_label_conflicts.json", legacy_conflicts)
    print(f"Dataset report: {summary}; total={len(results)}")
    print(f"Taxonomy gap proposals: {len(gaps)}")
    print(f"Conflicting old labels on duplicate questions: {len(legacy_conflicts)} groups")


def publish() -> None:
    report()
    if manifest().get("paper_collisions"):
        raise SystemExit("Publication blocked: near-duplicate paper groups must be reconciled against source PDFs")
    payload = read_json(WORK / "audited_dataset.json")
    if payload["total"] != len(read_json(QUESTIONS)):
        raise SystemExit("Publication blocked: source count mismatch")
    if payload["summary"] != {"accepted": payload["total"]}:
        raise SystemExit(f"Publication blocked: incomplete audit {payload['summary']}")
    output = []
    for item in payload["records"]:
        label = item["audit"]["label"]
        record = dict(item["source"])
        record.update({"subject": label["subject"], "topic": label["topic"],
                       "micro_topic": label["micro_topic"],
                       "micro_topic_id": label["id"], "audit_id": item["id"],
                       "audit_status": "accepted",
                       "taxonomy_version_hash": payload["catalog_hash"]})
        output.append(record)
    atomic_json(ROOT / "Q_audited.json", output)
    print(f"Published {len(output)} accepted records to Q_audited.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare")
    sub.add_parser("preflight")
    runner = sub.add_parser("run")
    runner.add_argument("--limit", type=int, help="Audit only the first N records for a pilot")
    sub.add_parser("report")
    sub.add_parser("publish")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
    elif args.command == "preflight":
        preflight(read_json(CONFIG))
    elif args.command == "run":
        run(args.limit)
    elif args.command == "publish":
        publish()
    else:
        report()


if __name__ == "__main__":
    main()
