#!/usr/bin/env python3
"""Crash-proof, self-healing 3-tier GATE CS v3 taxonomy labeling & vision agent.

3-Layer Self-Healing & Resilience:
  1. Per-Request Repair: auto-escalates max_tokens on truncated/empty reasoning output
     (e.g., DeepSeek v4.1-flash Level-3 4096 -> 6144 -> 8192), rotates Groq keys,
     and auto-starts OmniRoute / refreshes local API key if unreachable or 401.
  2. Adaptive Tier Rearrangement: each tier (Voter 1, Voter 2, Vision, Level 3) holds an
     ordered list of heterogeneous targets across Groq, OmniRoute (including low/mid
     Antigravity Gemini flash-lite/flash-low & Kiro/Cursor routes), and DeepSeek Harness.
     Repeated failures cool down the failing target and persist the rearranged order in
     relabel_work/auto_route_state.json.
  3. Antigravity Agent Escalation (lowest/middle model only: flash_lite -> flash):
     When ANTIGRAVITY_LS_ADDRESS + ANTIGRAVITY_CSRF_TOKEN are present and consecutive
     question errors hit --escalate-after, spawns a flash_lite (then flash) Antigravity
     conversation via ConversationService to diagnose, patch code/config, and/or directly
     adjudicate stuck questions, reloads state, and resumes seamlessly.
     (Hard-capped to flash_lite/flash; NEVER uses pro/highest.)
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

Q_PATH = ROOT / "Q.json"
TAXONOMY_PATH = ROOT / "golden_taxonomy.json"
METADATA_PATH = ROOT / "taxonomy_metadata.json"
ENV_PATH = ROOT / ".env"
WORK_DIR = ROOT / "relabel_work"

VISION_CACHE_JL = WORK_DIR / "vision_cache.jsonl"
VOTER1_JL = WORK_DIR / "votes_voter1_groq.jsonl"
VOTER2_JL = WORK_DIR / "votes_voter2_omniroute.jsonl"
LEVEL3_JL = WORK_DIR / "votes_level3_deepseek.jsonl"
DECISIONS_JL = WORK_DIR / "decisions.jsonl"
PROGRESS_JSON = WORK_DIR / "progress_summary.json"
DISAGREEMENTS_JSON = WORK_DIR / "disagreements_review.json"
AUTO_ROUTE_STATE_JSON = WORK_DIR / "auto_route_state.json"
ESCALATION_TICKET_JSON = WORK_DIR / "escalation_ticket.json"
OMNIROUTE_AUTOSTART_LOG = WORK_DIR / "omniroute_autostart.log"

OMNIROUTE_DIR = Path(r"E:\omniroute\.claude\worktrees\release-v3.8.55")
ALLOWED_ESCALATION_MODELS = ("flash_lite", "flash")

VISUAL_CUE_RE = re.compile(
    r"\b(figure|diagram|circuit|shown below|shown above|table below|graph below|see the attached source image)\b",
    re.I,
)
WHITESPACE_RE = re.compile(r"\s+")
SECRET_REDACT_RE = re.compile(
    r"(Bearer\s+[A-Za-z0-9._\-]{8,}|gsk_[A-Za-z0-9_\-]{8,}|sk-[A-Za-z0-9_\-]{8,}|or-[A-Za-z0-9_\-]{8,}|tok_[A-Za-z0-9_\-]{8,})",
    re.I,
)
STOP_REQUESTED = False


def handle_sigint(signum: int, frame: Any) -> None:
    global STOP_REQUESTED
    if not STOP_REQUESTED:
        STOP_REQUESTED = True
        print("\n[Interrupt] Ctrl+C received; finishing active atomic save cleanly...", flush=True)
    else:
        print("\n[Interrupt] Immediate exit requested.", flush=True)
        raise SystemExit(130)


signal.signal(signal.SIGINT, handle_sigint)


def redact_secrets(text: str) -> str:
    return SECRET_REDACT_RE.sub("[REDACTED]", text or "")


def load_dotenv(path: Path = ENV_PATH, *, override_existing: bool = False) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
                if override_existing or key not in os.environ or not os.environ[key]:
                    os.environ[key] = val
    return values


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def load_jsonl_map(path: Path, key_field: str = "stable_id") -> Dict[str, Dict[str, Any]]:
    mapping: Dict[str, Dict[str, Any]] = {}
    if not path.exists():
        return mapping
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and key_field in obj:
            mapping[str(obj[key_field])] = obj
    return mapping


def stable_digest(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_catalog(taxonomy: Dict[str, Any]) -> Tuple[List[Dict[str, str]], Dict[str, Dict[str, str]], Dict[str, str]]:
    """Build deterministic v3 catalog matching audit_pipeline/audit.py concept IDs."""
    catalog: List[Dict[str, str]] = []
    by_id: Dict[str, Dict[str, str]] = {}
    subject_topics_summary: Dict[str, List[str]] = defaultdict(list)

    for subject, topics in taxonomy.items():
        for topic, data in topics.items():
            subject_topics_summary[subject].append(topic)
            for micro in data.get("micro_topics", []):
                cid = "mt_" + stable_digest([subject, topic, micro])[:16]
                entry = {
                    "id": cid,
                    "subject": subject,
                    "topic": topic,
                    "micro_topic": micro,
                }
                catalog.append(entry)
                by_id[cid] = entry

    subject_lines = {
        subj: f"- {subj}: " + "; ".join(topics)
        for subj, topics in subject_topics_summary.items()
    }
    return catalog, by_id, subject_lines


def assign_stable_ids(questions: List[Dict[str, Any]]) -> List[str]:
    """Assign text-edit-invariant stable IDs: '<paper_id>::Q<seq_in_paper:02d>'."""
    counts: Counter = Counter()
    ids: List[str] = []
    for q in questions:
        pid = str(q.get("paper_id") or f"YEAR_{q.get('year', 'UNK')}")
        counts[pid] += 1
        ids.append(f"{pid}::Q{counts[pid]:02d}")
    return ids


def norm_ws(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text or "").strip()


def norm_alnum_ws(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def quote_in_source(quote: str, source: str, source_norm_ws: str, source_alnum: str) -> bool:
    if not isinstance(quote, str):
        return False
    q = quote.strip()
    if len(q) < 2:
        return False
    if q in source or norm_ws(q) in source_norm_ws:
        return True
    q_alnum = norm_alnum_ws(q)
    return len(q_alnum) >= 4 and q_alnum in source_alnum


class TruncatedOutputError(ValueError):
    """Raised when a reasoning/thinking model consumes its max_tokens before finishing JSON."""


class HttpApiError(RuntimeError):
    def __init__(self, status: int, body: str, headers: Optional[Dict[str, str]] = None):
        self.status = status
        self.body = body
        self.headers = headers or {}
        super().__init__(f"HTTP {status}: {redact_secrets(body)[:260]}")


def extract_json_object(raw_text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.S | re.I).strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.S)
    if fenced:
        cleaned = fenced.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    obj = json.loads(cleaned)
    if not isinstance(obj, dict):
        raise ValueError("Expected JSON object response")
    return obj


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 4.0) -> Tuple[int, Dict[str, Any]]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "GatePredictionV3/1.0", **(headers or {})},
        method="GET",
    )
    try:
        with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        body = exc.read(400).decode("utf-8", errors="replace")
        return exc.code, {"error": body}
    except Exception as exc:
        return 0, {"error": f"{type(exc).__name__}: {exc}"}


def post_chat_json(
    base_url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, Any]],
    *,
    temperature: float = 0.0,
    max_tokens: int = 1600,
    timeout: float = 120.0,
    response_format: Optional[Dict[str, Any]] = None,
    extra_body: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_format is not None:
        payload["response_format"] = response_format
    if extra_body:
        payload.update(extra_body)

    url = f"{base_url.rstrip('/')}/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "DeepSeek-Harness/0.2.2 GatePredictionV3/1.0",
        },
        method="POST",
    )
    try:
        with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed_resp = json.loads(raw)
    except urllib.error.HTTPError as exc:
        hdrs = {str(k).lower(): str(v) for k, v in (exc.headers.items() if exc.headers else [])}
        body = exc.read(1200).decode("utf-8", errors="replace")
        raise HttpApiError(exc.code, body, hdrs) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpApiError(0, f"{type(exc).__name__}: {exc}", {}) from exc

    choices = parsed_resp.get("choices") or []
    if not choices:
        raise ValueError(f"Empty choices in completion response: {str(parsed_resp)[:200]}")
    choice0 = choices[0]
    finish_reason = str(choice0.get("finish_reason") or "").lower()
    message = choice0.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(str(p.get("text", "")) for p in content if isinstance(p, dict))
    content_str = str(content or "").strip()

    if not content_str:
        has_reasoning = bool(message.get("reasoning_content") or message.get("reasoning"))
        if finish_reason == "length" or has_reasoning:
            raise TruncatedOutputError(f"Empty message content (finish_reason={finish_reason or 'unknown'}, max_tokens={max_tokens})")
        raise TruncatedOutputError(f"Model returned empty message content (finish_reason={finish_reason or 'unknown'})")

    try:
        obj = extract_json_object(content_str)
    except (json.JSONDecodeError, ValueError) as exc:
        err_s = str(exc)
        if finish_reason == "length" or "Unterminated" in err_s or "Expecting" in err_s or "Extra data" not in err_s:
            raise TruncatedOutputError(f"Truncated/invalid JSON ({type(exc).__name__}: {err_s})") from exc
        raise

    usage = parsed_resp.get("usage") or {}
    return obj, usage


def parse_wait_seconds(headers: Dict[str, str], body: str, default: float = 2.0) -> float:
    for hkey in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        val = headers.get(hkey)
        if not val:
            continue
        total = 0.0
        matched = False
        for num, unit in re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*(ms|s|m|h)?", val.lower()):
            if not num:
                continue
            matched = True
            v = float(num)
            if unit == "ms":
                total += v / 1000.0
            elif unit == "m":
                total += v * 60.0
            elif unit == "h":
                total += v * 3600.0
            else:
                total += v
        if matched:
            return max(0.5, min(total, 120.0))
    m = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?)\s*(ms|s|m)", body, re.I)
    if m:
        v = float(m.group(1))
        unit = m.group(2).lower()
        return max(0.5, min(v / 1000.0 if unit == "ms" else v * 60.0 if unit == "m" else v, 120.0))
    return default


def read_dsh_fallback_key() -> str:
    creds_path = Path.home() / ".dsh" / ".credentials.yaml"
    if not creds_path.is_file():
        return ""
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(creds_path.read_text(encoding="utf-8")) or {}
        ref = (data.get("refs") or {}).get("DEEPSEEK_API_KEY")
        if isinstance(ref, str):
            rec = (data.get("records") or {}).get(ref)
            if isinstance(rec, dict):
                payload = rec.get("payload") or {}
                return str(payload.get("secret") or payload.get("value") or payload.get("apiKey") or "").strip()
            return ref.strip()
    except Exception:
        return ""
    return ""


def _omniroute_root_url(base_url: str) -> str:
    root = re.sub(r"/v1/?$", "", base_url.strip().rstrip("/"))
    return root or "http://127.0.0.1:20128"


def _refresh_omniroute_key(base_url: str) -> str:
    try:
        import setup_local_apis  # type: ignore

        new_key = setup_local_apis.mint_omniroute_key()
        setup_local_apis.save_env_updates(
            ENV_PATH,
            {"OMNIROUTE_BASE_URL": base_url, "OMNIROUTE_API_KEY": new_key},
        )
        load_dotenv(override_existing=True)
        print("[AutoHeal] Refreshed local OMNIROUTE_API_KEY.", flush=True)
        return new_key
    except Exception as exc:
        print(f"[AutoHeal] Could not refresh OMNIROUTE_API_KEY: {type(exc).__name__}: {exc}", flush=True)
        return ""


def ensure_omniroute_running(base_url: str, api_key: str, *, auto_start: bool = True) -> Tuple[bool, str]:
    """Ensure local OmniRoute server is responsive and OMNIROUTE_API_KEY passes /v1/models."""
    root_url = _omniroute_root_url(base_url)
    st, _ = http_get_json(f"{root_url}/api/auth/status", timeout=3.0)
    if st == 0 and auto_start and ("127.0.0.1" in root_url or "localhost" in root_url):
        if OMNIROUTE_DIR.is_dir():
            print(f"[AutoHeal] OmniRoute unreachable on {root_url}; starting dev server in background...", flush=True)
            OMNIROUTE_AUTOSTART_LOG.parent.mkdir(parents=True, exist_ok=True)
            log_handle = OMNIROUTE_AUTOSTART_LOG.open("a", encoding="utf-8", errors="replace")
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(
                ["cmd.exe", "/c", "npm run dev"],
                cwd=str(OMNIROUTE_DIR),
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            deadline = time.monotonic() + 65.0
            while time.monotonic() < deadline and not STOP_REQUESTED:
                time.sleep(2.5)
                st, _ = http_get_json(f"{root_url}/api/auth/status", timeout=3.0)
                if st == 200:
                    print("[AutoHeal] OmniRoute is now online.", flush=True)
                    break

    if st == 0:
        return False, api_key

    # Validate OMNIROUTE_API_KEY
    mst, mdata = http_get_json(f"{root_url}/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=6.0)
    if mst == 401 or not api_key:
        refreshed = _refresh_omniroute_key(base_url)
        if refreshed:
            api_key = refreshed
            mst, _ = http_get_json(f"{root_url}/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=6.0)
    return mst == 200, api_key


class RouteStateStore:
    """Persists rearranged tier ordering, target cooldowns, and escalation metadata cleanly."""

    def __init__(self, path: Path = AUTO_ROUTE_STATE_JSON):
        self.path = path
        self.data: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if self.path.exists():
            try:
                obj = read_json(self.path)
                if isinstance(obj, dict):
                    obj.setdefault("tiers", {})
                    obj.setdefault("escalation", {})
                    return obj
            except Exception:
                pass
        return {"version": 1, "tiers": {}, "escalation": {}}

    def save(self) -> None:
        self.data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        atomic_json(self.path, self.data)

    def tier(self, name: str) -> Dict[str, Any]:
        tiers = self.data.setdefault("tiers", {})
        return tiers.setdefault(name, {"order": [], "stats": {}})

    def escalation(self) -> Dict[str, Any]:
        return self.data.setdefault("escalation", {"count": 0, "last_ts": 0.0, "last_model": "", "history": []})


class GroqBackend:
    """5-key Groq rotation for a single target model."""

    def __init__(self, keys: List[str], timeout: float = 120.0):
        self.keys = keys
        self.timeout = timeout
        self.key_idx = 0
        self.cooldowns: Dict[Tuple[int, str], float] = {}

    def _next_slot(self, model: str) -> Optional[int]:
        now = time.monotonic()
        for offset in range(len(self.keys)):
            idx = (self.key_idx + offset) % len(self.keys)
            if self.cooldowns.get((idx, model), 0.0) <= now:
                self.key_idx = (idx + 1) % len(self.keys)
                return idx
        return None

    def call_model(
        self,
        model: str,
        messages: List[Dict[str, Any]],
        *,
        max_tokens: int,
        schema_name: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.keys:
            raise RuntimeError("No GROQ_API_KEY_1..5 configured")
        cur_max = max_tokens
        cur_fmt: Optional[Dict[str, Any]] = (
            {"type": "json_schema", "json_schema": {"name": schema_name, "strict": True, "schema": schema}}
            if schema_name and schema
            else {"type": "json_object"}
        )
        extra = {"reasoning_effort": "medium"} if "gpt-oss" in model else None
        last_err: Optional[Exception] = None
        attempts = 0
        max_attempts = max(6, len(self.keys) * 2)

        while attempts < max_attempts:
            idx = self._next_slot(model)
            if idx is None:
                now = time.monotonic()
                waits = [self.cooldowns.get((k, model), now) - now for k in range(len(self.keys))]
                min_wait = max(0.2, min(waits))
                if min_wait > 25.0:
                    raise RuntimeError(f"All Groq keys on >25s cooldown for {model}: {last_err}")
                time.sleep(min_wait)
                continue

            attempts += 1
            try:
                obj, _ = post_chat_json(
                    "https://api.groq.com/openai/v1",
                    self.keys[idx],
                    model,
                    messages,
                    temperature=0.0,
                    max_tokens=cur_max,
                    timeout=self.timeout,
                    response_format=cur_fmt,
                    extra_body=extra,
                )
                return obj
            except TruncatedOutputError as exc:
                last_err = exc
                cur_max = min(8192, max(cur_max * 2, 4096))
                if cur_fmt and cur_fmt.get("type") == "json_schema":
                    cur_fmt = {"type": "json_object"}
                continue
            except HttpApiError as exc:
                last_err = exc
                lower_body = exc.body.lower()
                is_tpm = exc.status in (413, 429) or "rate limit" in lower_body or "tokens per minute" in lower_body
                if is_tpm:
                    wait = parse_wait_seconds(exc.headers, exc.body, default=2.5)
                    self.cooldowns[(idx, model)] = time.monotonic() + wait
                    continue
                if exc.status in (400, 422):
                    if cur_fmt and cur_fmt.get("type") == "json_schema":
                        cur_fmt = {"type": "json_object"}
                        cur_max = max(cur_max, 2400)
                        continue
                    if cur_fmt is not None:
                        cur_fmt = None
                        cur_max = max(cur_max, 3072)
                        continue
                if exc.status in (0, 500, 502, 503, 504):
                    time.sleep(min(2.0 ** min(attempts, 3), 8.0) + random.random() * 0.4)
                    continue
                raise
        raise RuntimeError(f"Groq failed on {model}: {last_err}")


@dataclass(frozen=True)
class RouteTarget:
    spec: str      # e.g. "dsh:deepseek/deepseek-v4.1-flash-1017-free"
    backend: str   # "groq" | "omni" | "dsh"
    model: str


def parse_target_spec(spec: str) -> RouteTarget:
    s = spec.strip()
    if ":" in s:
        prefix, mod = s.split(":", 1)
        if prefix in ("groq", "omni", "dsh"):
            return RouteTarget(spec=s, backend=prefix, model=mod.strip())
    return RouteTarget(spec=f"omni:{s}", backend="omni", model=s)


class AdaptiveTierRouter:
    """Self-healing, auto-rearranging multi-backend router for a single pipeline tier."""

    def __init__(
        self,
        tier_name: str,
        default_specs: List[str],
        *,
        groq_backend: GroqBackend,
        omni_base: str,
        omni_key: str,
        dsh_base: str,
        dsh_key: str,
        state_store: RouteStateStore,
        auto_heal: bool = True,
        auto_start_omniroute: bool = True,
        timeout: float = 120.0,
    ):
        self.tier_name = tier_name
        self.groq_backend = groq_backend
        self.omni_base = omni_base.rstrip("/")
        self.omni_key = omni_key
        self.dsh_base = dsh_base.rstrip("/")
        self.dsh_key = dsh_key
        self.state_store = state_store
        self.auto_heal = auto_heal
        self.auto_start_omniroute = auto_start_omniroute
        self.timeout = timeout

        # Deduplicate while preserving order
        seen: set[str] = set()
        self.targets: Dict[str, RouteTarget] = {}
        default_order: List[str] = []
        for raw_spec in default_specs:
            if not raw_spec or raw_spec in seen:
                continue
            seen.add(raw_spec)
            t = parse_target_spec(raw_spec)
            self.targets[t.spec] = t
            default_order.append(t.spec)

        # Merge saved order from previous runs if valid
        tstate = self.state_store.tier(tier_name)
        saved_order = [s for s in tstate.get("order", []) if s in self.targets]
        for s in default_order:
            if s not in saved_order:
                saved_order.append(s)
        tstate["order"] = saved_order
        self.stats: Dict[str, Dict[str, Any]] = tstate.setdefault("stats", {})

    def _target_stat(self, spec: str) -> Dict[str, Any]:
        return self.stats.setdefault(spec, {"success": 0, "fail": 0, "consecutive_fail": 0, "cooldown_until": 0.0, "last_error": ""})

    def _is_available(self, t: RouteTarget) -> bool:
        if t.backend == "groq" and not self.groq_backend.keys:
            return False
        if t.backend == "omni" and not self.omni_key:
            return False
        if t.backend == "dsh" and not self.dsh_key:
            return False
        return True

    def _ordered_candidates(self, avoid_model: str = "") -> List[RouteTarget]:
        now = time.time()
        order = list(self.state_store.tier(self.tier_name).get("order", []))
        active_healthy: List[RouteTarget] = []
        cooled: List[RouteTarget] = []
        for spec in order:
            t = self.targets.get(spec)
            if not t or not self._is_available(t):
                continue
            st = self._target_stat(spec)
            if float(st.get("cooldown_until", 0.0)) > now:
                cooled.append(t)
            else:
                active_healthy.append(t)

        if avoid_model and len(active_healthy) > 1:
            preferred = [t for t in active_healthy if t.model != avoid_model]
            same = [t for t in active_healthy if t.model == avoid_model]
            active_healthy = preferred + same

        return active_healthy + cooled

    def _record_success(self, t: RouteTarget) -> None:
        st = self._target_stat(t.spec)
        st["success"] = int(st.get("success", 0)) + 1
        st["consecutive_fail"] = 0
        st["cooldown_until"] = 0.0
        st["last_error"] = ""

    def _record_failure(self, t: RouteTarget, err_msg: str, *, cooldown_sec: float = 300.0) -> None:
        st = self._target_stat(t.spec)
        st["fail"] = int(st.get("fail", 0)) + 1
        st["consecutive_fail"] = int(st.get("consecutive_fail", 0)) + 1
        st["last_error"] = redact_secrets(err_msg)[:220]

        if not self.auto_heal:
            return

        if st["consecutive_fail"] >= 3 or cooldown_sec >= 300.0:
            st["cooldown_until"] = time.time() + cooldown_sec
            order = list(self.state_store.tier(self.tier_name).get("order", []))
            if t.spec in order and len(order) > 1:
                order.remove(t.spec)
                order.append(t.spec)
                self.state_store.tier(self.tier_name)["order"] = order
                new_front = order[0]
                print(
                    f"  [AutoHeal] Rearranged {self.tier_name}: demoted {t.spec}, new primary -> {new_front}",
                    flush=True,
                )
            self.state_store.save()

    def _call_single_target(
        self,
        t: RouteTarget,
        messages: List[Dict[str, Any]],
        *,
        max_tokens: int,
        schema_name: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if t.backend == "groq":
            return self.groq_backend.call_model(
                t.model, messages, max_tokens=max_tokens, schema_name=schema_name, schema=schema
            )

        base_url = self.omni_base if t.backend == "omni" else self.dsh_base
        api_key = self.omni_key if t.backend == "omni" else self.dsh_key

        cur_max = max_tokens
        trunc_escalations = 0
        omni_repaired = False
        attempt = 0

        while attempt < 3:
            attempt += 1
            try:
                obj, _ = post_chat_json(
                    base_url,
                    api_key,
                    t.model,
                    messages,
                    temperature=0.0,
                    max_tokens=cur_max,
                    timeout=self.timeout,
                )
                return obj
            except TruncatedOutputError:
                if trunc_escalations < 2 and cur_max < 8192:
                    trunc_escalations += 1
                    cur_max = min(8192, max(int(cur_max * 1.5), cur_max + 2048))
                    print(
                        f"  [AutoHeal] {t.spec} truncated/empty output -> escalating max_tokens={cur_max}",
                        flush=True,
                    )
                    attempt -= 1
                    continue
                raise
            except HttpApiError as exc:
                lower_body = exc.body.lower()
                # OmniRoute down or key expired -> self-heal once
                if t.backend == "omni" and self.auto_heal and not omni_repaired:
                    if exc.status == 0 or (exc.status == 401 and "provider_not_configured" not in lower_body):
                        omni_repaired = True
                        ok, new_key = ensure_omniroute_running(
                            self.omni_base, self.omni_key, auto_start=self.auto_start_omniroute
                        )
                        if new_key:
                            self.omni_key = new_key
                            api_key = new_key
                        if ok:
                            continue
                if exc.status in (401, 403, 404):
                    raise
                if exc.status == 429 or exc.status >= 500 or exc.status == 0:
                    wait = parse_wait_seconds(exc.headers, exc.body, default=2.0 ** attempt)
                    if attempt < 3 and wait <= 20.0:
                        time.sleep(wait)
                        continue
                raise

        raise RuntimeError(f"{t.spec} exhausted retries")

    def complete_json(
        self,
        messages: List[Dict[str, Any]],
        *,
        max_tokens: int = 1800,
        schema_name: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
        avoid_model: str = "",
    ) -> Tuple[Dict[str, Any], str]:
        candidates = self._ordered_candidates(avoid_model=avoid_model)
        if not candidates:
            raise RuntimeError(f"No configured targets available for tier {self.tier_name}")

        last_err: Optional[Exception] = None
        for t in candidates:
            try:
                obj = self._call_single_target(
                    t, messages, max_tokens=max_tokens, schema_name=schema_name, schema=schema
                )
                self._record_success(t)
                return obj, t.model
            except HttpApiError as exc:
                last_err = exc
                cd = 900.0 if exc.status in (401, 403, 404) else 300.0
                self._record_failure(t, str(exc), cooldown_sec=cd)
            except Exception as exc:
                last_err = exc
                self._record_failure(t, f"{type(exc).__name__}: {exc}", cooldown_sec=300.0)

        raise RuntimeError(f"Tier {self.tier_name} failed across {len(candidates)} targets: {last_err}")


# ---------- Prompt Schemas & Blind Question Builder ----------

STAGE1_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "shortlisted_subjects": {
            "type": "array",
            "items": {"type": "string"},
        },
        "reasoning": {"type": "string"},
    },
    "required": ["shortlisted_subjects", "reasoning"],
}

STAGE2_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": ["accepted", "outside_shortlist", "ambiguous"]},
        "concept_id": {"type": "string"},
        "tested_skill": {"type": "string"},
        "solution_outline": {"type": "string"},
        "evidence_quotes": {"type": "array", "items": {"type": "string"}},
        "explanation": {"type": "string"},
        "confidence": {"type": "number"},
        "fallback_subject": {"type": "string"},
    },
    "required": [
        "status",
        "concept_id",
        "tested_skill",
        "solution_outline",
        "evidence_quotes",
        "explanation",
        "confidence",
        "fallback_subject",
    ],
}


def blind_question_view(q: Dict[str, Any], stable_id: str, vision_note: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Strictly omit legacy subject/topic/micro_topic labels so models classify from content alone."""
    qtext = str(q.get("question_text") or "")
    choices = list(q.get("choices") or [])
    vis_desc = ""
    if vision_note:
        vis_desc = str(vision_note.get("visual_description") or "").strip()
    view: Dict[str, Any] = {
        "stable_id": stable_id,
        "year": q.get("year"),
        "paper_id": q.get("paper_id"),
        "source_section": q.get("source_section"),
        "question_number": q.get("question_number"),
        "question_type": q.get("question_type"),
        "marks": q.get("marks"),
        "question_text": qtext,
        "choices": choices,
    }
    if vis_desc:
        view["visual_diagram_description"] = vis_desc
    return view


def needs_vision_phase(q: Dict[str, Any]) -> bool:
    img_rel = str(q.get("source_image_path") or "").strip()
    if not img_rel:
        return False
    return (ROOT / img_rel).is_file()


def apply_vision_update_if_needed(q: Dict[str, Any], vision_res: Dict[str, Any]) -> bool:
    """Update placeholder/garbled stem & missing choices from validated vision output."""
    qtext = str(q.get("question_text") or "").strip()
    choices = list(q.get("choices") or [])
    flags = list(q.get("source_extraction_flags") or [])
    is_placeholder = qtext.startswith("Original GATE 2017 CS Set 2 question") or len(qtext) < 15
    mcq_missing_choices = q.get("question_type") == "MCQ" and len(choices) != 4
    flagged_transcription = any(
        f in flags
        for f in ("needs_vision_transcription", "mcq_choices_need_visual_transcription", "short_or_missing_stem")
    )
    unverified_ocr_source = q.get("paper_id") == "GATE_CS_2017_2" or str(q.get("source_evidence_status") or "") in (
        "image_is_original_question_ocr_and_choices_need_transcription",
        "candidate_pdf_extraction_not_finally_verified",
    )

    if not (is_placeholder or mcq_missing_choices or flagged_transcription or unverified_ocr_source):
        return False

    clean_text = str(vision_res.get("clean_question_text") or "").strip()
    clean_choices = [str(c).strip() for c in (vision_res.get("clean_choices") or []) if str(c).strip()]
    changed = False

    if len(clean_text) >= 12 and not clean_text.startswith("Original GATE 2017 CS Set 2 question"):
        q["question_text"] = clean_text
        changed = True

    if q.get("question_type") == "MCQ" and len(clean_choices) == 4:
        q["choices"] = clean_choices
        key_val = str(q.get("answer_key_value") or "").strip()
        if key_val:
            matched = next((c for c in clean_choices if c.startswith(f"({key_val})")), None)
            if matched:
                q["answer"] = matched
        changed = True

    if changed:
        new_flags = [
            f
            for f in flags
            if f not in ("needs_vision_transcription", "mcq_choices_need_visual_transcription", "short_or_missing_stem")
        ]
        if new_flags:
            q["source_extraction_flags"] = new_flags
        elif "source_extraction_flags" in q:
            q["source_extraction_flags"] = []
        q["source_evidence_status"] = "vision_transcribed_v3"
    return changed


def run_vision_phase(
    q: Dict[str, Any],
    stable_id: str,
    vision_router: AdaptiveTierRouter,
    vision_cache: Dict[str, Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if not needs_vision_phase(q):
        return None
    cached = vision_cache.get(stable_id)
    if cached and cached.get("status") == "ok":
        return cached

    img_path = ROOT / str(q["source_image_path"])
    img_b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    qnum = q.get("question_number")
    section = q.get("source_section") or ""
    qtype = q.get("question_type") or ""
    ocr_hint = str(q.get("source_ocr_text") or "").strip()

    prompt_text = (
        f"You are transcribing a GATE Computer Science exam page image accurately.\n"
        f"Locate Question Number {qnum} (section={section or 'unknown'}, type={qtype}) on the attached page.\n"
        f"Current raw OCR snippet (may contain OCR glitches or missing choices):\n{ocr_hint[:1500]}\n\n"
        f"Return a single strict JSON object with fields:\n"
        f'- "clean_question_text": faithful full wording of Question {qnum} only (not surrounding questions), fixing OCR typos, exponents/subscripts (readable ASCII/Unicode), code snippets, and tables cleanly.\n'
        f'- "clean_choices": for MCQ, array of exact 4 strings ["(A) ...", "(B) ...", "(C) ...", "(D) ..."]; for NAT or MSQ without options, [].\n'
        f'- "visual_description": concise exact summary of any figure/circuit/graph/automaton/table/diagram in Question {qnum}, or "" if text-only.\n'
        f'- "transcription_confidence": number 0..1.\n'
        f"Return ONLY valid JSON."
    )
    messages = [
        {
            "role": "system",
            "content": "Extract exact GATE exam question text, choices, and diagram details from the image. Reply ONLY with valid JSON.",
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt_text},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
            ],
        },
    ]

    obj, used_model = vision_router.complete_json(messages, max_tokens=2000)
    clean_text = str(obj.get("clean_question_text") or "").strip()
    if len(clean_text) < 10:
        raise ValueError("Vision model returned empty clean_question_text")
    clean_choices = [str(c).strip() for c in (obj.get("clean_choices") or []) if str(c).strip()]
    vis_desc = str(obj.get("visual_description") or "").strip()
    conf = float(obj.get("transcription_confidence") or 0.9)

    record = {
        "stable_id": stable_id,
        "status": "ok",
        "model": used_model,
        "clean_question_text": clean_text,
        "clean_choices": clean_choices,
        "visual_description": vis_desc,
        "transcription_confidence": max(0.0, min(1.0, conf)),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    append_jsonl(VISION_CACHE_JL, record)
    vision_cache[stable_id] = record
    return record


def build_stage1_messages(q_view: Dict[str, Any], subject_lines: Dict[str, str]) -> List[Dict[str, str]]:
    subjects_block = "\n".join(subject_lines.values())
    system = (
        "You are an expert GATE Computer Science & Engineering examiner. "
        "Your job is Stage 1 routing: identify the TOP 2 candidate subjects (up to 3 only if genuinely cross-domain) "
        "that own the core tested skill of this question. Ignore noisy/legacy clues; reason strictly from the question content. "
        "Return ONLY valid JSON with keys: shortlisted_subjects (exact strings from the list), reasoning."
    )
    user = (
        f"QUESTION:\n{json.dumps(q_view, ensure_ascii=False)}\n\n"
        f"VALID SUBJECTS (with their topics):\n{subjects_block}\n\n"
        'Return JSON: {"shortlisted_subjects": ["Subject 1", "Subject 2"], "reasoning": "..."}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_subject_catalog_text(catalog: List[Dict[str, str]], shortlisted: List[str]) -> str:
    wanted = set(shortlisted)
    lines: List[str] = []
    cur_subj = None
    cur_topic = None
    for item in catalog:
        if item["subject"] not in wanted:
            continue
        if item["subject"] != cur_subj:
            cur_subj = item["subject"]
            cur_topic = None
            lines.append(f"SUBJECT: {cur_subj}")
        if item["topic"] != cur_topic:
            cur_topic = item["topic"]
            lines.append(f"  TOPIC: {cur_topic}")
        lines.append(f"    {item['id']} | {item['micro_topic']}")
    return "\n".join(lines)


def build_stage2_messages(
    q_view: Dict[str, Any],
    catalog_slice: str,
    all_subjects: List[str],
    retry_feedback: str = "",
) -> List[Dict[str, str]]:
    system = (
        "You are an independent GATE CS taxonomy adjudicator. Classify the SINGLE primary atomic skill tested by the question.\n"
        "Rules:\n"
        "1. Select an exact concept_id (mt_...) from CANDIDATE ATOMIC CONCEPTS below when the tested skill matches.\n"
        "2. If none of the shortlisted subjects fit, return status=\"outside_shortlist\", concept_id=\"\", and set fallback_subject "
        "to the exact subject name from ALL VALID SUBJECTS that owns it.\n"
        "3. Return status=\"ambiguous\" ONLY if two concepts tie genuinely with insufficient distinguishing evidence.\n"
        "4. solution_outline must show the concrete derivation/step solving the problem.\n"
        "5. evidence_quotes MUST be 1-3 short VERBATIM substrings copied directly from question_text, choices, or visual_diagram_description.\n"
        "Return ONLY strict JSON matching the schema keys."
    )
    extra = f"\nPREVIOUS OUTPUT FAILED VALIDATION ({retry_feedback}). Fix it carefully." if retry_feedback else ""
    user = (
        f"QUESTION:\n{json.dumps(q_view, ensure_ascii=False)}\n\n"
        f"ALL VALID SUBJECTS: {', '.join(all_subjects)}\n\n"
        f"CANDIDATE ATOMIC CONCEPTS:\n{catalog_slice}\n"
        f"{extra}\n\n"
        'Return JSON with exact keys: {"status": "accepted|outside_shortlist|ambiguous", "concept_id": "mt_...", '
        '"tested_skill": "...", "solution_outline": "...", "evidence_quotes": ["exact quote"], '
        '"explanation": "...", "confidence": 0.9, "fallback_subject": ""}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def validate_vote_dict(
    vote: Dict[str, Any],
    q_view: Dict[str, Any],
    allowed_ids: set[str],
    all_subjects: set[str],
) -> Dict[str, Any]:
    status = str(vote.get("status") or "").strip()
    if status not in ("accepted", "outside_shortlist", "ambiguous"):
        raise ValueError(f"Invalid status={status!r}")
    cid = str(vote.get("concept_id") or "").strip()
    fallback_subj = str(vote.get("fallback_subject") or "").strip()
    tested_skill = str(vote.get("tested_skill") or "").strip()
    solution_outline = str(vote.get("solution_outline") or "").strip()
    explanation = str(vote.get("explanation") or "").strip()
    quotes = vote.get("evidence_quotes") or []
    try:
        conf = float(vote.get("confidence") or 0.0)
    except (TypeError, ValueError):
        conf = 0.0

    if not tested_skill:
        raise ValueError("Missing tested_skill")
    if not solution_outline:
        raise ValueError("Missing solution_outline")
    if not isinstance(quotes, list) or not quotes:
        raise ValueError("Missing evidence_quotes list")

    source_blob = "\n".join(
        [
            str(q_view.get("question_text") or ""),
            "\n".join(str(c) for c in (q_view.get("choices") or [])),
            str(q_view.get("visual_diagram_description") or ""),
        ]
    )
    source_ws = norm_ws(source_blob)
    source_alnum = norm_alnum_ws(source_blob)
    valid_quotes = [q for q in quotes if quote_in_source(str(q), source_blob, source_ws, source_alnum)]
    if not valid_quotes:
        raise ValueError("No evidence_quotes matched question_text/choices/visual_description verbatim")

    if status == "accepted":
        if cid not in allowed_ids:
            raise ValueError(f"concept_id {cid!r} not in shortlisted candidate concepts")
    elif status == "outside_shortlist":
        if fallback_subj not in all_subjects:
            raise ValueError(f"outside_shortlist requires valid fallback_subject, got {fallback_subj!r}")

    return {
        "status": status,
        "concept_id": cid if status == "accepted" else "",
        "tested_skill": tested_skill,
        "solution_outline": solution_outline,
        "evidence_quotes": [str(q) for q in valid_quotes[:4]],
        "explanation": explanation or tested_skill,
        "confidence": max(0.0, min(1.0, conf)),
        "fallback_subject": fallback_subj,
    }


def classify_single_voter(
    voter_name: str,
    router: AdaptiveTierRouter,
    q_view: Dict[str, Any],
    catalog: List[Dict[str, str]],
    by_id: Dict[str, Dict[str, str]],
    subject_lines: Dict[str, str],
    use_strict_schema: bool,
    avoid_model: str = "",
) -> Dict[str, Any]:
    all_subjects = set(subject_lines.keys())
    subject_list = list(subject_lines.keys())

    # Stage 1
    s1_msgs = build_stage1_messages(q_view, subject_lines)
    if use_strict_schema:
        s1_obj, s1_model = router.complete_json(
            s1_msgs, max_tokens=1200, schema_name="stage1_route", schema=STAGE1_SCHEMA, avoid_model=avoid_model
        )
    else:
        s1_obj, s1_model = router.complete_json(s1_msgs, max_tokens=1200, avoid_model=avoid_model)

    shortlisted = [s for s in (s1_obj.get("shortlisted_subjects") or []) if s in all_subjects]
    if q_view.get("source_section") == "GA" and "General Aptitude" in all_subjects and "General Aptitude" not in shortlisted:
        shortlisted.insert(0, "General Aptitude")
    if not shortlisted:
        shortlisted = ["General Aptitude", "Algorithms"] if q_view.get("source_section") == "GA" else ["Algorithms", "Programming and Data Structures"]
    shortlisted = list(dict.fromkeys(shortlisted))[:3]

    # Stage 2 (+ Escape Hatch if outside_shortlist, + validation repair retry)
    retry_feedback = ""
    expanded_once = False
    used_model = s1_model
    for _attempt in range(3):
        catalog_slice = build_subject_catalog_text(catalog, shortlisted)
        allowed_ids = {item["id"] for item in catalog if item["subject"] in shortlisted}
        s2_msgs = build_stage2_messages(q_view, catalog_slice, subject_list, retry_feedback)
        if use_strict_schema:
            s2_obj, used_model = router.complete_json(
                s2_msgs, max_tokens=2600, schema_name="stage2_classify", schema=STAGE2_SCHEMA, avoid_model=avoid_model
            )
        else:
            s2_obj, used_model = router.complete_json(s2_msgs, max_tokens=2600, avoid_model=avoid_model)

        try:
            validated = validate_vote_dict(s2_obj, q_view, allowed_ids, all_subjects)
        except ValueError as exc:
            retry_feedback = str(exc)
            continue

        if validated["status"] == "outside_shortlist" and not expanded_once:
            fb = validated["fallback_subject"]
            if fb in all_subjects and fb not in shortlisted:
                shortlisted.append(fb)
                expanded_once = True
                retry_feedback = ""
                continue
        entry = by_id.get(validated["concept_id"])
        return {
            "voter": voter_name,
            "model": used_model,
            "shortlisted_subjects": shortlisted,
            **validated,
            "subject": entry["subject"] if entry else "",
            "topic": entry["topic"] if entry else "",
            "micro_topic": entry["micro_topic"] if entry else "",
        }

    raise ValueError(f"{voter_name} failed Stage 2 validation after retries: {retry_feedback}")


def run_level3_adjudicator(
    level3_router: AdaptiveTierRouter,
    q_view: Dict[str, Any],
    v1: Dict[str, Any],
    v2: Dict[str, Any],
    catalog: List[Dict[str, str]],
    by_id: Dict[str, Dict[str, str]],
    subject_lines: Dict[str, str],
) -> Dict[str, Any]:
    """DeepSeek Harness (+ auto-rearranging fallback) Level-3 adjudicator."""
    all_subjects = set(subject_lines.keys())
    union_subjects: List[str] = []
    for s in (v1.get("shortlisted_subjects") or []) + (v2.get("shortlisted_subjects") or []):
        if s in all_subjects and s not in union_subjects:
            union_subjects.append(s)
    if q_view.get("source_section") == "GA" and "General Aptitude" in all_subjects and "General Aptitude" not in union_subjects:
        union_subjects.insert(0, "General Aptitude")
    if not union_subjects:
        union_subjects = list(all_subjects)[:3]

    candidates_summary = []
    for label, vote in (("Proposal A", v1), ("Proposal B", v2)):
        cid = vote.get("concept_id", "")
        if cid in by_id:
            e = by_id[cid]
            candidates_summary.append(
                f"{label}: {cid} | {e['subject']} -> {e['topic']} -> {e['micro_topic']} (skill={vote.get('tested_skill','')})"
            )
        else:
            candidates_summary.append(f"{label}: status={vote.get('status')} ({vote.get('explanation','')[:120]})")

    retry_feedback = ""
    expanded_once = False
    for _attempt in range(3):
        catalog_slice = build_subject_catalog_text(catalog, union_subjects)
        allowed_ids = {item["id"] for item in catalog if item["subject"] in union_subjects}
        system = (
            "You are the Level-3 Final Chief GATE CS Examiner adjudicating a classification.\n"
            "Examine the question independently first, compare against the two anonymized proposals, "
            "and choose the SINGLE most accurate atomic concept_id (mt_...) from CANDIDATE ATOMIC CONCEPTS.\n"
            "Keep internal reasoning brief (<500 tokens) and output the strict JSON object immediately.\n"
            "If neither subject in the union fits, set status=\"outside_shortlist\" and provide fallback_subject.\n"
            "evidence_quotes MUST be verbatim substrings from the question/choices/visual_diagram_description.\n"
            "Return ONLY strict JSON matching the schema keys."
        )
        extra = f"\nPREVIOUS OUTPUT FAILED VALIDATION ({retry_feedback}). Fix it carefully." if retry_feedback else ""
        user = (
            f"QUESTION:\n{json.dumps(q_view, ensure_ascii=False)}\n\n"
            f"ANONYMIZED PROPOSALS TO ADJUDICATE:\n" + "\n".join(candidates_summary) + "\n\n"
            f"ALL VALID SUBJECTS: {', '.join(subject_lines.keys())}\n\n"
            f"CANDIDATE ATOMIC CONCEPTS:\n{catalog_slice}\n"
            f"{extra}\n\n"
            'Return JSON with exact keys: {"status": "accepted|outside_shortlist|ambiguous", "concept_id": "mt_...", '
            '"tested_skill": "...", "solution_outline": "...", "evidence_quotes": ["exact quote"], '
            '"explanation": "...", "confidence": 0.95, "fallback_subject": ""}'
        )
        obj, used_model = level3_router.complete_json(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=4096,
            schema_name="stage2_adjudicate",
            schema=STAGE2_SCHEMA,
            avoid_model=str(v1.get("model") or ""),
        )
        try:
            validated = validate_vote_dict(obj, q_view, allowed_ids, all_subjects)
        except ValueError as exc:
            retry_feedback = str(exc)
            continue

        if validated["status"] == "outside_shortlist" and not expanded_once:
            fb = validated["fallback_subject"]
            if fb in all_subjects and fb not in union_subjects:
                union_subjects.append(fb)
                expanded_once = True
                retry_feedback = ""
                continue

        entry = by_id.get(validated["concept_id"])
        return {
            "voter": "level3_deepseek_harness",
            "model": used_model,
            "shortlisted_subjects": union_subjects,
            **validated,
            "subject": entry["subject"] if entry else "",
            "topic": entry["topic"] if entry else "",
            "micro_topic": entry["micro_topic"] if entry else "",
        }
    raise ValueError(f"Level-3 adjudicator failed validation after retries: {retry_feedback}")


# ---------- Layer 3: Antigravity Escalation (Lowest/Middle Model Only) ----------

def _conversation_rpc(method: str, payload: Dict[str, Any], timeout: float = 20.0) -> Dict[str, Any]:
    ls_addr = os.getenv("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.getenv("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf:
        raise RuntimeError("ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN unavailable")
    url = f"http://{ls_addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def escalate_to_antigravity(
    *,
    questions: List[Dict[str, Any]],
    stable_ids: List[str],
    decisions: Dict[str, Dict[str, Any]],
    recent_errors: List[Dict[str, str]],
    state_store: RouteStateStore,
    cooldown_sec: float = 900.0,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Escalate persistent blockers to a lowest/middle Antigravity conversation (flash_lite -> flash)."""
    esc_state = state_store.escalation()
    esc_count = int(esc_state.get("count", 0))
    # 1st escalation uses lowest model ("flash_lite"), 2nd+ uses middle ("flash"); never "pro"
    chosen_model = ALLOWED_ESCALATION_MODELS[0] if esc_count == 0 else ALLOWED_ESCALATION_MODELS[1]
    assert chosen_model in ALLOWED_ESCALATION_MODELS, f"Disallowed escalation model: {chosen_model}"

    ok_done = sum(1 for sid in stable_ids if decisions.get(sid, {}).get("status") == "accepted")
    err_items = [
        {
            "stable_id": sid,
            "error": redact_secrets(str(decisions[sid].get("error") or ""))[:220],
        }
        for sid in stable_ids
        if decisions.get(sid, {}).get("status") == "error"
    ]
    for item in recent_errors:
        if item["stable_id"] not in {e["stable_id"] for e in err_items}:
            err_items.append({"stable_id": item["stable_id"], "error": redact_secrets(item["error"])[:220]})

    ls_addr = os.getenv("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.getenv("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    proj_id = os.getenv("ANTIGRAVITY_PROJECT_ID", "").strip()
    ls_available = bool(ls_addr and csrf)

    ticket = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "escalation_number": esc_count + 1,
        "chosen_model_tier": chosen_model,
        "allowed_escalation_models": list(ALLOWED_ESCALATION_MODELS),
        "ls_api_available": ls_available,
        "project_id_present": bool(proj_id),
        "progress": {
            "total": len(questions),
            "completed_accepted": ok_done,
            "remaining": len(questions) - ok_done,
            "error_count": len(err_items),
        },
        "failing_questions": err_items[:20],
        "tier_routing_snapshot": state_store.data.get("tiers", {}),
    }
    atomic_json(ESCALATION_TICKET_JSON, ticket)

    prompt_text = (
        f"Automated self-healing escalation #{esc_count + 1} from e:\\GATE PRIDICTION\\relabel_q_v3.py.\n"
        f"1. Read e:\\GATE PRIDICTION\\relabel_work\\escalation_ticket.json (redacted diagnostics; never print secrets).\n"
        f"2. Fix the root cause of the failing provider/code issue (DeepSeek/OmniRoute/Groq parameter, endpoint, or JSON handling) in relabel_q_v3.py / .env and verify with `python relabel_q_v3.py --verify-apis`.\n"
        f"3. For any failing/stuck questions listed in escalation_ticket.json whose APIs cannot resolve them, inspect their text/choices (do NOT use legacy labels) and classify them directly into exact v3 golden_taxonomy.json paths, appending valid accepted records to relabel_work/decisions.jsonl and updating Q.json atomically.\n"
        f"Keep edits strictly local to fixing the blocker cleanly."
    )
    payload: Dict[str, Any] = {
        "title": f"GATE v3 AutoHeal Escalation #{esc_count + 1} ({chosen_model})",
        "model": chosen_model,
        "tags": ["gate-relabel-autoheal"],
        "prompt": [{"text": prompt_text}],
    }
    if proj_id:
        payload["projectId"] = proj_id

    if dry_run:
        return {
            "status": "dry_run",
            "model": chosen_model,
            "ls_api_available": ls_available,
            "ticket_path": str(ESCALATION_TICKET_JSON),
            "error_items_in_ticket": len(err_items),
        }

    now = time.time()
    last_ts = float(esc_state.get("last_ts", 0.0))
    if last_ts and (now - last_ts) < cooldown_sec:
        wait_rem = int(cooldown_sec - (now - last_ts))
        print(f"  [Escalate] Cooldown active ({wait_rem}s remaining); skipping spawn.", flush=True)
        return {"status": "cooldown", "model": chosen_model}

    if not ls_available:
        print(
            f"  [Escalate] ConversationService env unavailable in this shell; saved ticket -> {ESCALATION_TICKET_JSON}",
            flush=True,
        )
        return {"status": "ticket_only_no_ls_env", "model": chosen_model}

    print(f"  [Escalate] Spawning Antigravity {chosen_model} self-heal agent via ConversationService...", flush=True)
    esc_state["count"] = esc_count + 1
    esc_state["last_ts"] = now
    esc_state["last_model"] = chosen_model
    state_store.save()

    try:
        created = _conversation_rpc("CreateConversation", payload, timeout=25.0)
        conv = created.get("conversation") or {}
        conv_id = str(conv.get("id") or "")
        if not conv_id:
            return {"status": "spawn_error", "detail": "missing conversation.id"}

        esc_state.setdefault("history", []).append(
            {"conversation_id": conv_id, "model": chosen_model, "at": ticket["created_at"]}
        )
        state_store.save()

        deadline = time.monotonic() + 360.0
        run_state = "RUN_STATE_RUNNING"
        while time.monotonic() < deadline and not STOP_REQUESTED:
            time.sleep(10.0)
            info = _conversation_rpc("GetConversation", {"conversationId": conv_id}, timeout=15.0)
            cobj = info.get("conversation") or info
            run_state = str((cobj.get("state") or {}).get("runState") or "")
            if run_state == "RUN_STATE_IDLE":
                break
        print(f"  [Escalate] Antigravity {chosen_model} conversation {conv_id} finished (state={run_state}).", flush=True)
        return {"status": "completed", "conversation_id": conv_id, "model": chosen_model, "run_state": run_state}
    except Exception as exc:
        print(f"  [Escalate] ConversationService call failed ({type(exc).__name__}: {exc}); continuing local auto-heal.", flush=True)
        return {"status": "rpc_error", "detail": f"{type(exc).__name__}: {exc}"}


def update_summaries(questions: List[Dict[str, Any]], stable_ids: List[str], decisions: Dict[str, Dict[str, Any]]) -> None:
    counts = Counter(d.get("consensus_type", "unknown") for d in decisions.values())
    ok_done = sum(1 for d in decisions.values() if d.get("status") == "accepted")
    errors = sum(1 for d in decisions.values() if d.get("status") == "error")

    per_paper: Dict[str, Dict[str, int]] = {}
    for q, sid in zip(questions, stable_ids):
        pid = str(q.get("paper_id") or "")
        st = per_paper.setdefault(pid, {"total": 0, "done": 0, "error": 0, "pending": 0})
        st["total"] += 1
        d = decisions.get(sid)
        if not d:
            st["pending"] += 1
        elif d.get("status") == "accepted":
            st["done"] += 1
        else:
            st["error"] += 1

    summary = {
        "total_questions": len(questions),
        "completed_accepted": ok_done,
        "errors": errors,
        "remaining": len(questions) - ok_done,
        "consensus_breakdown": dict(counts),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "per_paper": per_paper,
    }
    atomic_json(PROGRESS_JSON, summary)

    disagreements = [
        d
        for d in decisions.values()
        if d.get("needs_human_spotcheck") or d.get("status") != "accepted"
    ]
    atomic_json(DISAGREEMENTS_JSON, {"count": len(disagreements), "items": disagreements})


def print_status(questions: List[Dict[str, Any]], stable_ids: List[str], decisions: Dict[str, Dict[str, Any]]) -> None:
    ok_done = sum(1 for sid in stable_ids if decisions.get(sid, {}).get("status") == "accepted")
    err_cnt = sum(1 for sid in stable_ids if decisions.get(sid, {}).get("status") == "error")
    remaining = len(questions) - ok_done
    counts = Counter(decisions[sid].get("consensus_type", "unknown") for sid in stable_ids if sid in decisions)
    print("=== RELABEL V3 PROGRESS ===")
    print(f"  Total Questions : {len(questions)}")
    print(f"  Completed (v3)  : {ok_done} ({ok_done * 100.0 / max(1, len(questions)):.1f}%)")
    print(f"  Errors          : {err_cnt}")
    print(f"  Remaining       : {remaining}")
    print(f"  Consensus Types : {dict(counts)}")
    per_paper: Dict[str, Tuple[int, int]] = defaultdict(lambda: (0, 0))
    for q, sid in zip(questions, stable_ids):
        pid = str(q.get("paper_id") or "")
        tot, done = per_paper[pid]
        per_paper[pid] = (tot + 1, done + (1 if decisions.get(sid, {}).get("status") == "accepted" else 0))
    incomplete = [(pid, d, t) for pid, (t, d) in per_paper.items() if d < t]
    if incomplete:
        print(f"  Incomplete Papers ({len(incomplete)}):")
        for pid, d, t in incomplete:
            print(f"    - {pid:16s}: {d:2d}/{t}")


def build_routers(
    state_store: RouteStateStore,
    *,
    auto_heal: bool = True,
    auto_start_omniroute: bool = True,
    ensure_omni_online: bool = True,
) -> Tuple[AdaptiveTierRouter, AdaptiveTierRouter, AdaptiveTierRouter, AdaptiveTierRouter]:
    load_dotenv()
    groq_keys = [os.getenv(f"GROQ_API_KEY_{i}", "").strip() for i in range(1, 6)]
    groq_keys = [k for k in groq_keys if k]
    groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    groq_backend = GroqBackend(groq_keys, timeout=float(os.getenv("GROQ_TIMEOUT", "120")))

    omni_base = os.getenv("OMNIROUTE_BASE_URL", "http://127.0.0.1:20128/v1").strip()
    omni_key = os.getenv("OMNIROUTE_API_KEY", "").strip()
    if ensure_omni_online and auto_heal:
        _, omni_key = ensure_omniroute_running(omni_base, omni_key, auto_start=auto_start_omniroute)

    dsh_base = os.getenv("DEEPSEEK_HARNESS_BASE_URL", "https://api.tokenrouter.com/v1").strip()
    dsh_model = os.getenv("DEEPSEEK_HARNESS_MODEL", "deepseek/deepseek-v4.1-flash-1017-free").strip()
    dsh_key = os.getenv("DEEPSEEK_HARNESS_API_KEY", "").strip() or read_dsh_fallback_key()

    omni_text_primary = os.getenv("OMNIROUTE_TEXT_MODEL", "kiro/claude-sonnet-4.5").strip()
    omni_vis_primary = os.getenv("OMNIROUTE_VISION_MODEL", "kiro/claude-sonnet-4.5").strip()

    voter1_specs = [
        f"groq:{groq_model}",
        "groq:qwen/qwen3.8-27b",
        "groq:openai/gpt-oss-20b",
        "omni:antigravity/gemini-3.1-flash-lite",
        "omni:antigravity/gemini-3.8-flash-low",
    ]
    voter2_specs = [
        f"omni:{omni_text_primary}",
        "omni:kiro/claude-haiku-4.5",
        "omni:antigravity/gemini-3.1-flash-lite",
        "omni:antigravity/gemini-3.5-flash-lite",
        "omni:antigravity/gemini-3.8-flash-low",
        "omni:antigravity/gemini-3-flash",
        "omni:cursor/auto-cost",
        "omni:cursor/auto-balance",
        "omni:claude-opus-4-6-thinking",
        "omni:rotate-all",
        "groq:qwen/qwen3.8-27b",
    ]
    vision_specs = [
        f"omni:{omni_vis_primary}",
        "omni:antigravity/gemini-3.8-flash-low",
        "omni:antigravity/gemini-3-flash",
        "omni:antigravity/gemini-3.1-flash-lite",
        "omni:kiro/claude-haiku-4.5",
    ]
    level3_specs = [
        f"dsh:{dsh_model}",
        "omni:kiro/deepseek-3.2",
        "omni:antigravity/gemini-3.1-flash-lite",
        "omni:antigravity/gemini-3.8-flash-low",
        "groq:qwen/qwen3.8-27b",
        "omni:kiro/claude-haiku-4.5",
        "omni:claude-opus-4-6-thinking",
    ]

    common_kwargs = dict(
        groq_backend=groq_backend,
        omni_base=omni_base,
        omni_key=omni_key,
        dsh_base=dsh_base,
        dsh_key=dsh_key,
        state_store=state_store,
        auto_heal=auto_heal,
        auto_start_omniroute=auto_start_omniroute,
    )
    v1_router = AdaptiveTierRouter("voter1", voter1_specs, timeout=120.0, **common_kwargs)
    v2_router = AdaptiveTierRouter("voter2", voter2_specs, timeout=120.0, **common_kwargs)
    vis_router = AdaptiveTierRouter("vision", vision_specs, timeout=150.0, **common_kwargs)
    l3_router = AdaptiveTierRouter("level3", level3_specs, timeout=150.0, **common_kwargs)
    return v1_router, v2_router, vis_router, l3_router


def verify_apis(auto_heal: bool = True, auto_start_omniroute: bool = True) -> None:
    state_store = RouteStateStore()
    v1_r, v2_r, vis_r, l3_r = build_routers(
        state_store, auto_heal=auto_heal, auto_start_omniroute=auto_start_omniroute, ensure_omni_online=True
    )
    ping_msgs = [{"role": "user", "content": 'Return JSON only: {"ok": true}'}]

    g_obj, g_m = v1_r.complete_json(ping_msgs, max_tokens=400)
    print(f"[Verify] Voter 1 (Groq+)    : model={g_m} ok={bool(g_obj.get('ok'))} keys={len(v1_r.groq_backend.keys)}")

    o_obj, o_m = v2_r.complete_json(ping_msgs, max_tokens=400)
    print(f"[Verify] Voter 2 (Omni+)    : model={o_m} ok={bool(o_obj.get('ok'))}")

    sample_png = ROOT / "assets" / "source_pages" / "GATE_CS_2017_2" / "3c80fa081856" / "page_002.png"
    b64 = base64.b64encode(sample_png.read_bytes()).decode("ascii")
    vis_msgs = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": 'Return JSON only: {"ok": true}'},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ],
        }
    ]
    v_obj, v_m = vis_r.complete_json(vis_msgs, max_tokens=400)
    print(f"[Verify] OmniRoute Vision   : model={v_m} ok={bool(v_obj.get('ok'))}")

    d_obj, d_m = l3_r.complete_json(ping_msgs, max_tokens=400)
    print(f"[Verify] Level-3 (DeepSeek+): model={d_m} ok={bool(d_obj.get('ok'))}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-apis", action="store_true", help="Probe all 4 tiers and exit")
    parser.add_argument("--status", action="store_true", help="Print checkpoint progress without calling any API")
    parser.add_argument("--limit", type=int, default=0, help="Process at most N remaining questions and exit cleanly")
    parser.add_argument("--paper", type=str, default="", help="Restrict to a single paper_id (e.g. GATE_CS_2017_2)")
    parser.add_argument("--always-level3", action="store_true", help="Run Level-3 even when Voter 1 & Voter 2 agree")
    parser.add_argument("--retry-errors", action="store_true", help="Compatibility flag (errors are retried automatically unless --skip-errors)")
    parser.add_argument("--skip-errors", action="store_true", help="Skip records previously recorded with status=error")
    parser.add_argument("--save-every", type=int, default=1, help="Atomically write Q.json every N completed questions (default: 1)")
    parser.add_argument("--no-auto-heal", action="store_true", help="Disable dynamic target rearrangement and Antigravity escalation")
    parser.add_argument("--no-auto-start-omniroute", action="store_true", help="Do not auto-launch OmniRoute dev server if port 20128 is down")
    parser.add_argument("--escalate-after", type=int, default=3, help="Consecutive unrecovered question errors before escalating to Antigravity flash_lite/flash")
    parser.add_argument("--escalation-cooldown-sec", type=float, default=900.0, help="Minimum seconds between Antigravity escalation spawns")
    parser.add_argument("--dry-run-escalation", action="store_true", help="Test redacted escalation ticket and flash_lite/flash payload creation and exit")
    args = parser.parse_args()

    auto_heal = not args.no_auto_heal
    auto_start_omni = auto_heal and (not args.no_auto_start_omniroute)

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    questions: List[Dict[str, Any]] = read_json(Q_PATH)
    stable_ids = assign_stable_ids(questions)

    vision_cache = load_jsonl_map(VISION_CACHE_JL)
    v1_cache = load_jsonl_map(VOTER1_JL)
    v2_cache = load_jsonl_map(VOTER2_JL)
    l3_cache = load_jsonl_map(LEVEL3_JL)
    decisions = load_jsonl_map(DECISIONS_JL)
    state_store = RouteStateStore()

    if args.status:
        print_status(questions, stable_ids, decisions)
        return

    if args.dry_run_escalation:
        res = escalate_to_antigravity(
            questions=questions,
            stable_ids=stable_ids,
            decisions=decisions,
            recent_errors=[],
            state_store=state_store,
            cooldown_sec=args.escalation_cooldown_sec,
            dry_run=True,
        )
        print("[DryRun Escalation]", json.dumps(res, indent=2))
        return

    if args.verify_apis:
        verify_apis(auto_heal=auto_heal, auto_start_omniroute=auto_start_omni)
        return

    taxonomy = read_json(TAXONOMY_PATH)
    catalog, by_id, subject_lines = build_catalog(taxonomy)
    v1_r, v2_r, vis_r, l3_r = build_routers(
        state_store, auto_heal=auto_heal, auto_start_omniroute=auto_start_omni, ensure_omni_online=True
    )

    processed_this_run = 0
    pending_save_count = 0
    consecutive_errors = 0
    recent_errors: List[Dict[str, str]] = []
    total = len(questions)

    # First pass covers all eligible questions; if auto_heal ran an escalation we allow reloading once
    idx = 0
    while idx < len(questions):
        if STOP_REQUESTED:
            break
        q = questions[idx]
        sid = stable_ids[idx]
        idx += 1

        if args.paper and q.get("paper_id") != args.paper:
            continue

        existing_dec = decisions.get(sid)
        if existing_dec:
            if existing_dec.get("status") == "accepted":
                continue
            if existing_dec.get("status") == "error" and args.skip_errors:
                continue

        if args.limit > 0 and processed_this_run >= args.limit:
            break

        processed_this_run += 1
        print(f"[{idx}/{total}] {sid} ({q.get('question_type')}, p{q.get('source_page') or '-'}) ...", flush=True)

        try:
            vis_res = run_vision_phase(q, sid, vis_r, vision_cache)
            if vis_res:
                apply_vision_update_if_needed(q, vis_res)

            q_view = blind_question_view(q, sid, vis_res)

            # Phase 1: Voter 1 (Groq + Adaptive Fallback)
            v1 = v1_cache.get(sid)
            if not v1 or v1.get("status") not in ("accepted", "outside_shortlist", "ambiguous"):
                v1 = classify_single_voter("voter1_groq", v1_r, q_view, catalog, by_id, subject_lines, use_strict_schema=True)
                v1_record = {"stable_id": sid, **v1}
                append_jsonl(VOTER1_JL, v1_record)
                v1_cache[sid] = v1_record
                v1 = v1_record

            # Phase 2: Voter 2 (OmniRoute + Adaptive Fallback)
            v2 = v2_cache.get(sid)
            if not v2 or v2.get("status") not in ("accepted", "outside_shortlist", "ambiguous"):
                v2 = classify_single_voter(
                    "voter2_omniroute",
                    v2_r,
                    q_view,
                    catalog,
                    by_id,
                    subject_lines,
                    use_strict_schema=False,
                    avoid_model=str(v1.get("model") or ""),
                )
                v2_record = {"stable_id": sid, **v2}
                append_jsonl(VOTER2_JL, v2_record)
                v2_cache[sid] = v2_record
                v2 = v2_record

            v1_id = v1.get("concept_id") if v1.get("status") == "accepted" else ""
            v2_id = v2.get("concept_id") if v2.get("status") == "accepted" else ""

            l3 = None
            needs_spotcheck = False
            if v1_id and v1_id == v2_id and not args.always_level3:
                final_id = v1_id
                consensus_type = "unanimous_2of2"
            else:
                # Phase 3: Level-3 DeepSeek Harness (+ Auto-Rearranging Fallbacks)
                l3 = l3_cache.get(sid)
                if not l3 or l3.get("status") not in ("accepted", "outside_shortlist", "ambiguous"):
                    l3 = run_level3_adjudicator(l3_r, q_view, v1, v2, catalog, by_id, subject_lines)
                    l3_record = {"stable_id": sid, **l3}
                    append_jsonl(LEVEL3_JL, l3_record)
                    l3_cache[sid] = l3_record
                    l3 = l3_record

                l3_id = l3.get("concept_id") if l3.get("status") == "accepted" else ""
                votes_valid = [cid for cid in (v1_id, v2_id, l3_id) if cid and cid in by_id]
                vote_tally = Counter(votes_valid)
                if l3_id and v1_id == v2_id == l3_id:
                    final_id = l3_id
                    consensus_type = "unanimous_3of3"
                elif vote_tally and vote_tally.most_common(1)[0][1] >= 2:
                    final_id = vote_tally.most_common(1)[0][0]
                    consensus_type = "majority_2of3"
                elif l3_id and l3_id in by_id:
                    final_id = l3_id
                    consensus_type = "level3_tiebreak_1_1_1"
                    needs_spotcheck = True
                elif votes_valid:
                    pool = [v for v in (v1, v2) if v.get("concept_id") in by_id]
                    best = max(pool, key=lambda item: float(item.get("confidence") or 0.0))
                    final_id = best["concept_id"]
                    consensus_type = "fallback_highest_conf"
                    needs_spotcheck = True
                else:
                    raise RuntimeError("No voter produced a validated v3 concept_id")

            entry = by_id[final_id]
            q["subject"] = entry["subject"]
            q["topic"] = entry["topic"]
            q["micro_topic"] = entry["micro_topic"]
            q["concept_id"] = final_id
            q["taxonomy_version"] = "v3.0"
            q["label_consensus"] = consensus_type

            decision_rec = {
                "stable_id": sid,
                "index": idx - 1,
                "paper_id": q.get("paper_id"),
                "question_number": q.get("question_number"),
                "status": "accepted",
                "consensus_type": consensus_type,
                "needs_human_spotcheck": needs_spotcheck,
                "concept_id": final_id,
                "subject": entry["subject"],
                "topic": entry["topic"],
                "micro_topic": entry["micro_topic"],
                "voter1_id": v1_id,
                "voter1_model": v1.get("model"),
                "voter2_id": v2_id,
                "voter2_model": v2.get("model"),
                "level3_id": l3.get("concept_id") if l3 else "",
                "level3_model": l3.get("model") if l3 else "",
                "vision_used": bool(vis_res),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            append_jsonl(DECISIONS_JL, decision_rec)
            decisions[sid] = decision_rec
            pending_save_count += 1
            consecutive_errors = 0

            print(
                f"  -> {consensus_type} | {entry['subject']} > {entry['topic']} > {entry['micro_topic']} ({final_id})",
                flush=True,
            )

            if pending_save_count >= max(1, args.save_every):
                atomic_json(Q_PATH, questions)
                update_summaries(questions, stable_ids, decisions)
                pending_save_count = 0

        except Exception as exc:
            consecutive_errors += 1
            err_str = redact_secrets(f"{type(exc).__name__}: {exc}")
            recent_errors.append({"stable_id": sid, "error": err_str})
            recent_errors = recent_errors[-20:]
            err_rec = {
                "stable_id": sid,
                "index": idx - 1,
                "paper_id": q.get("paper_id"),
                "status": "error",
                "consensus_type": "error",
                "error": err_str,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            append_jsonl(DECISIONS_JL, err_rec)
            decisions[sid] = err_rec
            print(f"  -> ERROR ({consecutive_errors}x): {err_str}", flush=True)

            if auto_heal and consecutive_errors >= max(1, args.escalate_after):
                if pending_save_count > 0:
                    atomic_json(Q_PATH, questions)
                    pending_save_count = 0
                update_summaries(questions, stable_ids, decisions)
                esc_res = escalate_to_antigravity(
                    questions=questions,
                    stable_ids=stable_ids,
                    decisions=decisions,
                    recent_errors=recent_errors,
                    state_store=state_store,
                    cooldown_sec=args.escalation_cooldown_sec,
                    dry_run=False,
                )
                consecutive_errors = 0
                if esc_res.get("status") == "completed":
                    # Reload updated Q.json, caches, .env, and routers after agent intervention
                    load_dotenv(override_existing=True)
                    questions = read_json(Q_PATH)
                    stable_ids = assign_stable_ids(questions)
                    vision_cache = load_jsonl_map(VISION_CACHE_JL)
                    v1_cache = load_jsonl_map(VOTER1_JL)
                    v2_cache = load_jsonl_map(VOTER2_JL)
                    l3_cache = load_jsonl_map(LEVEL3_JL)
                    decisions = load_jsonl_map(DECISIONS_JL)
                    state_store = RouteStateStore()
                    v1_r, v2_r, vis_r, l3_r = build_routers(
                        state_store, auto_heal=auto_heal, auto_start_omniroute=auto_start_omni, ensure_omni_online=True
                    )
                    idx = 0

    if pending_save_count > 0:
        atomic_json(Q_PATH, questions)
    state_store.save()
    update_summaries(questions, stable_ids, decisions)
    print_status(questions, stable_ids, decisions)


if __name__ == "__main__":
    main()
