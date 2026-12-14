#!/usr/bin/env python3
"""Blind 2-Stage GATE v3 taxonomy adjudicator using Groq 5-key rotation.

Upgraded from the legacy single-prompt prototype:
  - 100% blind: legacy source_subject/topic/micro_topic labels are NEVER included in prompts.
  - 2-Stage Top-2-Subject + Escape-Hatch routing over v3 golden_taxonomy.json (529 atomic MTs)
    so prompts stay well below Groq's 8,000 TPM ceiling (fixing legacy 413 TPM failures).
  - Resumable per-question atomic checkpoints.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    from groq import Groq
    from groq import APIConnectionError, APITimeoutError, APIStatusError, RateLimitError
except ImportError as exc:  # pragma: no cover - exercised by environment setup
    raise SystemExit("Install the Groq SDK first: python -m pip install groq") from exc

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
CHECKPOINT = ROOT / "groq_validation_checkpoint.json"
REPORT = ROOT / "groq_validation_report.json"
GOLD = ROOT / "gold_set_labeled.json"
TAXONOMY = ROOT / "golden_taxonomy.json"

STATUSES = {"accepted", "outside_shortlist", "ambiguous", "evidence_unavailable", "taxonomy_gap", "manual_review"}
TRANSIENT_EXCEPTIONS = (APIConnectionError, APITimeoutError)

STAGE1_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "shortlisted_subjects": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "string"},
    },
    "required": ["shortlisted_subjects", "reasoning"],
}

SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": sorted(STATUSES)},
        "tested_concept": {"type": "string"},
        "subject": {"type": "string"},
        "topic": {"type": "string"},
        "micro_topic": {"type": "string"},
        "evidence_spans": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "proposed_topic": {"type": "string"},
        "proposed_micro_topic": {"type": "string"},
        "syllabus_support": {"type": "boolean"},
    },
    "required": [
        "status", "tested_concept", "subject", "topic", "micro_topic",
        "evidence_spans", "reasoning", "confidence", "proposed_topic",
        "proposed_micro_topic", "syllabus_support",
    ],
}


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Load simple KEY=VALUE entries without requiring python-dotenv."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_keys() -> List[str]:
    load_dotenv()
    values: List[str] = []
    for name in ["GROQ_API_KEY"] + [f"GROQ_API_KEY_{i}" for i in range(1, 6)]:
        value = os.getenv(name, "").strip()
        if value and value not in values:
            values.append(value)
    if not values:
        raise SystemExit(
            "No Groq keys found. Set GROQ_API_KEY_1..5 in the environment or .env."
        )
    return values


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def legal_paths(taxonomy: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    paths = []
    for subject, topics in taxonomy.items():
        for topic, data in topics.items():
            for micro in data.get("micro_topics", []):
                paths.append((subject, topic, micro))
    return paths


def subject_summary_text(taxonomy: Dict[str, Any]) -> str:
    lines = []
    for subject, topics in taxonomy.items():
        lines.append(f"- {subject}: {'; '.join(topics.keys())}")
    return "\n".join(lines)


def taxonomy_text_for_subjects(taxonomy: Dict[str, Any], subjects: List[str]) -> str:
    lines = []
    wanted = set(subjects)
    for subject, topics in taxonomy.items():
        if subject not in wanted:
            continue
        for topic, data in topics.items():
            micros = data.get("micro_topics", [])
            if micros:
                lines.append(f"{subject} | {topic} | {'; '.join(micros)}")
    return "\n".join(lines)


def source_question(entry: Dict[str, Any]) -> Dict[str, Any]:
    original = entry.get("original_q")
    return original if isinstance(original, dict) else entry


def gold_label(entry: Dict[str, Any]) -> Tuple[str, str, str]:
    adjudicated = entry.get("adjudicated", {})
    return (
        adjudicated.get("gold_subject", ""),
        adjudicated.get("gold_topic", ""),
        adjudicated.get("gold_micro_topic", ""),
    )


def make_stage1_prompt(question: Dict[str, Any], subject_summary: str) -> str:
    text = question.get("question_text", "")
    choices = question.get("choices", [])
    return (
        "You are a meticulous GATE CS examiner. Stage 1: choose the TOP 2 subjects "
        "(up to 3 if cross-domain) that own this question's core tested skill.\n\n"
        f"QUESTION TEXT:\n{text}\nCHOICES:\n{json.dumps(choices, ensure_ascii=False)}\n\n"
        f"VALID SUBJECTS:\n{subject_summary}\n\n"
        "Return strict JSON with keys shortlisted_subjects and reasoning."
    )


def make_prompt(question: Dict[str, Any], taxonomy_listing: str, all_subjects: List[str]) -> str:
    text = question.get("question_text", "")
    choices = question.get("choices", [])
    return f"""You are a meticulous independent GATE CS examiner. Classify the question strictly by what it tests.
Old dataset labels are deliberately omitted to prevent anchoring.

QUESTION TEXT:
{text}
CHOICES:
{json.dumps(choices, ensure_ascii=False)}

ALL VALID SUBJECTS: {', '.join(all_subjects)}

LEGAL GOLDEN TAXONOMY SLICE (lines: Subject | Topic | micro1; micro2; ...). You may return status "accepted" ONLY with an exact path from this list:
{taxonomy_listing}

Rules:
1. Select the single best legal path based on the question's core skill.
2. For accepted, copy subject, topic, and micro_topic verbatim; never invent spelling or a near synonym.
3. If none of the shortlisted subjects fit, use status "outside_shortlist" and put the exact owner subject in proposed_topic (and "" in micro_topic).
4. If the tested concept genuinely is missing across the whole syllabus, use "taxonomy_gap" and put proposed names in proposed_topic/proposed_micro_topic.
5. If a required diagram, table, code, or linked context is missing, use "evidence_unavailable"; do not guess.
6. Use "ambiguous" or "manual_review" only for genuine ambiguity.
7. Evidence spans must be short verbatim excerpts from the question or choices.
Return only the requested JSON object."""


def parse_exception_headers(exc: BaseException) -> Dict[str, str]:
    headers = getattr(exc, "headers", None)
    if headers is None and getattr(exc, "response", None) is not None:
        headers = getattr(exc.response, "headers", None)
    if not headers:
        return {}
    return {str(k).lower(): str(v) for k, v in headers.items()}


def seconds_from_headers(headers: Dict[str, str]) -> float:
    for key in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        raw = headers.get(key)
        if not raw:
            continue
        match = re.search(r"[0-9]+(?:\.[0-9]+)?", raw)
        if match:
            return max(0.0, float(match.group(0)))
    return 1.0


def atomic_write(path: Path, value: Any) -> None:
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def new_checkpoint(input_hash: str, total: int) -> Dict[str, Any]:
    return {
        "version": 3,
        "model": MODEL,
        "input_hash": input_hash,
        "total": total,
        "next_index": 0,
        "results": {},
        "stats": {"requests": 0, "rate_limits": 0, "cooldowns": 0, "errors": 0},
    }


def load_checkpoint(input_hash: str, total: int, reset: bool) -> Dict[str, Any]:
    if not reset and CHECKPOINT.exists():
        try:
            checkpoint = read_json(CHECKPOINT)
            if (checkpoint.get("input_hash") == input_hash
                    and checkpoint.get("total") == total
                    and checkpoint.get("model") == MODEL
                    and checkpoint.get("version") == 3):
                return checkpoint
        except (OSError, json.JSONDecodeError):
            pass
    checkpoint = new_checkpoint(input_hash, total)
    atomic_write(CHECKPOINT, checkpoint)
    return checkpoint


def validate_prediction(prediction: Dict[str, Any], path_set: set) -> Dict[str, Any]:
    result = dict(prediction)
    status = result.get("status")
    if status not in STATUSES:
        raise ValueError("invalid status")
    result["confidence"] = float(result.get("confidence", 0.0))
    result["evidence_spans"] = list(result.get("evidence_spans", []))
    if status == "accepted":
        path = (result.get("subject", ""), result.get("topic", ""), result.get("micro_topic", ""))
        if path not in path_set:
            raise ValueError("accepted prediction is not a legal golden-taxonomy path")
    return result


class KeyChain:
    def __init__(self, keys: List[str], timeout: float, max_retries: int):
        self.keys = keys
        self.timeout = timeout
        self.max_retries = max_retries
        self.index = 0
        self.clients = [Groq(api_key=key, timeout=timeout, max_retries=0) for key in keys]
        self.cooldowns: Dict[int, float] = {}

    def _available_index(self) -> Optional[int]:
        now = time.monotonic()
        for offset in range(len(self.keys)):
            idx = (self.index + offset) % len(self.keys)
            if self.cooldowns.get(idx, 0.0) <= now:
                self.index = idx
                return idx
        return None

    def _global_wait(self) -> float:
        now = time.monotonic()
        return max(0.0, max(self.cooldowns.values(), default=now) - now)

    def complete(self, messages: List[Dict[str, str]], response_format: Dict[str, Any], stats: Dict[str, Any], max_tokens: int = 1600) -> Dict[str, Any]:
        failures = 0
        while True:
            idx = self._available_index()
            if idx is None:
                wait = self._global_wait()
                stats["cooldowns"] += 1
                time.sleep(max(wait, 0.1))
                continue
            try:
                stats["requests"] += 1
                response = self.clients[idx].chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    response_format=response_format,
                    temperature=0.0,
                    max_tokens=max_tokens,
                )
                self.index = (idx + 1) % len(self.keys)
                content = response.choices[0].message.content or ""
                return json.loads(content)
            except RateLimitError as exc:
                stats["rate_limits"] += 1
                headers = parse_exception_headers(exc)
                wait = seconds_from_headers(headers)
                self.cooldowns[idx] = time.monotonic() + wait
                self.index = (idx + 1) % len(self.keys)
                continue
            except TRANSIENT_EXCEPTIONS as exc:
                failures += 1
                stats["errors"] += 1
                if failures >= self.max_retries * len(self.keys):
                    raise RuntimeError(f"transient Groq failure after retries: {type(exc).__name__}") from exc
                time.sleep(min(2 ** min(failures, 5), 30) + random.random())
            except APIStatusError as exc:
                status = getattr(exc, "status_code", 0)
                body_raw = getattr(exc, "body", "") or str(exc)
                body = body_raw if isinstance(body_raw, str) else json.dumps(body_raw)
                is_tpm_limit = "tokens per minute" in body.lower() or "tpm" in body.lower()
                if status == 429 or status == 413 or (status >= 500) or is_tpm_limit:
                    failures += 1
                    stats["errors"] += 1
                    if status == 429 or is_tpm_limit:
                        stats["rate_limits"] += 1
                        headers = parse_exception_headers(exc)
                        wait = seconds_from_headers(headers)
                        self.cooldowns[idx] = time.monotonic() + wait
                        self.index = (idx + 1) % len(self.keys)
                    if failures >= self.max_retries * len(self.keys):
                        raise RuntimeError(f"transient Groq failure after retries: {exc}") from exc
                    time.sleep(min(2 ** min(failures, 5), 30) + random.random())
                    continue
                raise


def classify_blind_two_stage(
    chain: KeyChain,
    question: Dict[str, Any],
    taxonomy: Dict[str, Any],
    paths: set,
    stats: Dict[str, Any],
) -> Dict[str, Any]:
    all_subjects = list(taxonomy.keys())
    s1_fmt = {"type": "json_schema", "json_schema": {"name": "stage1_subjects", "strict": True, "schema": STAGE1_SCHEMA}}
    s1_msgs = [
        {"role": "system", "content": "Return strict JSON routing to top-2 subjects."},
        {"role": "user", "content": make_stage1_prompt(question, subject_summary_text(taxonomy))},
    ]
    s1 = chain.complete(s1_msgs, s1_fmt, stats, max_tokens=450)
    shortlisted = [s for s in (s1.get("shortlisted_subjects") or []) if s in taxonomy]
    if not shortlisted:
        shortlisted = all_subjects[:2]
    shortlisted = list(dict.fromkeys(shortlisted))[:3]

    s2_fmt = {"type": "json_schema", "json_schema": {"name": "gate_taxonomy_adjudication", "strict": True, "schema": SCHEMA}}
    for expanded in (False, True):
        listing = taxonomy_text_for_subjects(taxonomy, shortlisted)
        messages = [
            {"role": "system", "content": "Return a strict JSON taxonomy adjudication. Do not include markdown."},
            {"role": "user", "content": make_prompt(question, listing, all_subjects)},
        ]
        pred = validate_prediction(chain.complete(messages, s2_fmt, stats, max_tokens=1600), paths)
        if pred.get("status") == "outside_shortlist" and not expanded:
            fb = str(pred.get("proposed_topic") or pred.get("subject") or "").strip()
            if fb in taxonomy and fb not in shortlisted:
                shortlisted.append(fb)
                continue
        return pred
    return pred


def run(args: argparse.Namespace) -> Dict[str, Any]:
    entries = read_json(GOLD)
    taxonomy = read_json(TAXONOMY)
    paths = set(legal_paths(taxonomy))
    input_hash = digest({"gold": entries, "taxonomy": taxonomy, "model": MODEL, "blind_v3": True})
    checkpoint = load_checkpoint(input_hash, len(entries), args.reset)
    keys = load_keys()
    chain = KeyChain(keys, args.timeout, args.max_retries)

    processed = 0
    for index in range(len(entries)):
        key = str(index)
        if key in checkpoint["results"] and not args.retry_blocked and checkpoint["results"][key].get("status") != "blocked":
            continue
        if args.limit > 0 and processed >= args.limit:
            break
        processed += 1
        question = source_question(entries[index])
        try:
            prediction = classify_blind_two_stage(chain, question, taxonomy, paths, checkpoint["stats"])
            prediction["index"] = index
            prediction["paper_id"] = question.get("paper_id", f"Q{index}")
        except Exception as exc:
            checkpoint["stats"]["errors"] += 1
            prediction = {
                "index": index,
                "paper_id": question.get("paper_id", f"Q{index}"),
                "status": "blocked",
                "error": f"{type(exc).__name__}: {exc}",
            }
        checkpoint["results"][key] = prediction
        checkpoint["next_index"] = index + 1
        atomic_write(CHECKPOINT, checkpoint)
        print(f"[{index + 1}/{len(entries)}] {prediction.get('status')} - Errors: {checkpoint['stats']['errors']}", flush=True)

    report = build_report(entries, checkpoint, paths)
    atomic_write(REPORT, report)
    return report


def build_report(entries: List[Dict[str, Any]], checkpoint: Dict[str, Any], paths: set) -> Dict[str, Any]:
    totals = {"total": len(entries), "completed": 0, "blocked": 0, "accepted": 0, "taxonomy_gap": 0, "evidence_unavailable": 0, "manual_review": 0, "ambiguous": 0, "outside_shortlist": 0}
    dimensions = {"subject": 0, "topic": 0, "micro_topic": 0, "exact_path": 0}
    errors = []
    for index, entry in enumerate(entries):
        prediction = checkpoint["results"].get(str(index), {})
        status = prediction.get("status", "blocked")
        totals["completed"] += status != "blocked"
        totals[status] = totals.get(status, 0) + 1
        if status == "blocked":
            errors.append({"index": index, "error": prediction.get("error", "unknown")})
            continue
        gold = gold_label(entry)
        pred = (prediction.get("subject", ""), prediction.get("topic", ""), prediction.get("micro_topic", ""))
        dimensions["subject"] += pred[0] == gold[0]
        dimensions["topic"] += pred[:2] == gold[:2]
        dimensions["micro_topic"] += pred[2] == gold[2]
        dimensions["exact_path"] += pred == gold
    n = len(entries)
    accuracy = {name: round(value / n, 4) for name, value in dimensions.items()}
    evaluated = [
        prediction for prediction in checkpoint["results"].values()
        if prediction.get("status") != "blocked"
    ]
    legal = sum(
        prediction.get("status") != "accepted" or tuple(prediction.get(k, "") for k in ("subject", "topic", "micro_topic")) in paths
        for prediction in evaluated
    )
    return {
        "model": MODEL,
        "taxonomy_version": "v3.0",
        "blind_two_stage": True,
        "total": n,
        "totals_by_status": totals,
        "accuracy_against_gold": accuracy,
        "accuracy_denominator": n,
        "completed_accuracy_denominator": len(evaluated),
        "legal_path_compliance": round(legal / max(1, len(evaluated)), 4),
        "api_stats": checkpoint["stats"],
        "blocked": errors,
        "checkpoint": str(CHECKPOINT),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="discard this run's checkpoint")
    parser.add_argument("--retry-blocked", action="store_true", help="retry previously blocked records")
    parser.add_argument("--limit", type=int, default=0, help="process at most N remaining questions")
    parser.add_argument("--timeout", type=float, default=float(os.getenv("GROQ_TIMEOUT", "120")))
    parser.add_argument("--max-retries", type=int, default=int(os.getenv("GROQ_MAX_RETRIES_PER_KEY", "3")))
    args = parser.parse_args()
    report = run(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
