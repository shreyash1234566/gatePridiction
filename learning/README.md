# learning/ — the @200 micro-lesson pipeline

This folder builds the beginner-first lesson corpus powering `/learn` in `focus-flow`.
The design and evidence are summarised in [`../LEARN_PLATFORM.md`](../LEARN_PLATFORM.md);
the four research briefs are in [`research/`](research).

## Files

| File | Purpose |
|---|---|
| `build_packets.py` | Q.json + forecast → `out/topic_packets.json` (200 topic packets w/ real PYQs) |
| `generate_lessons.py` | Groq (OpenAI-compatible) lesson writer. Resumable, per-topic validation, token-bucket pacing, 5-key rotation. |
| `repair_quickchecks.py` | Re-generates quick checks flagged for self-correction / option-letter / "none of the above" issues |
| `build_lessons.py` | Difficulty model (04 brief), time estimate, lab assignment, deterministic option shuffle, writes `out/lessons_full.json` + `lessons_manifest.json` and copies to `focus-flow/src/data/learn/` |
| `validate_lessons.py` | Corpus assertions (coverage, shapes, counts) |
| `verify_quickchecks.py` | Independent cross-family answer-key check using `qwen/qwen3.8-27b` → `out/quickcheck_verification.json` |

## Run order (PowerShell, from repo root)

```powershell
python learning\build_packets.py
python learning\generate_lessons.py --workers 5     # 200 lessons; resume-safe
python learning\repair_quickchecks.py               # only flagged items
python learning\build_lessons.py                    # difficulty + labs + shuffle
python learning\validate_lessons.py
python learning\verify_quickchecks.py               # optional QA pass
```

Then rebuild the site:

```powershell
cd focus-flow
npx tsc --noEmit
npx vitest run
npm run build
```

## API / provider notes

- The current corpus was generated with the **existing `.env` Groq keys**
  (`GROQ_API_KEY_1..5`) and `openai/gpt-oss-120b` with `reasoning_effort=low`.
  No NVIDIA or Amazon key was required. (First pass used ~496k tokens:
  255k prompt + 241k completion; repair/verification passes add more.)
- The client is plain OpenAI-compatible chat-completions JSON. To switch to
  NVIDIA NIM or an Amazon Bedrock OpenAI-compatible gateway, change the endpoint in
  `call_groq()` (and the model name) — the prompt, validation, resume logic and
  output schema stay identical.
- Never commit API keys. `.env` is git-ignored.

## Status of the quick-check QA

- 78 quick checks were re-generated after structural/language flags.
- `qwen/qwen3.8-27b` independently checked all 200 answer keys
  (first pass 165/197 agreed; after fixes: 183/200, 0 errors).
- Every disagreement was adjudicated by hand: verifier mistakes rejected, genuine
  wrong keys / ambiguous / figure-dependent questions replaced. A later integration
  audit (`research/05_integration_audit.md`) found more wrong keys / contradictory
  wording / embedded letter labels; those were fixed too (38 hand-written quick-check
  replacements + 13 explanation rewrites; `quickcheck_adjudicated` in `out/lessons_raw.jsonl`).
- 12 worked examples with self-correction or wrong arithmetic were hand-rewritten.
- `build_packets.py` filters PYQs that cannot be answered from text (blank answer key,
  placeholder choices, figure-based): 1,288 → 1,036 usable; 229 are embedded in lessons
  (3 purely visual GA topics have no text-only PYQ and say so on the page).
- Options are shuffled deterministically per lesson (balanced A–D: 51/42/53/54).
- Remaining risk: generated lesson prose is not human-expert-reviewed sentence by
  sentence. Treat it as a strong first draft and report suspicious items.

## Outputs

- `out/lessons_full.json` — 200 complete lessons (~1.16 MB)
- `out/lessons_manifest.json` — 200-row index used by the `/learn` hub (0.11 MB)
- `out/lessons_raw.jsonl` — raw generations + repair/adjudication history
- `out/topic_packets.json` — the source packets (200 topics + PYQs)
- `out/quickcheck_verification.json`, `out/quickcheck_repairs.json` — QA trail
