# AI Whiteboard Tutor — Final Plan (v1)

**Date:** 27 December 2026 · **Status:** PLAN v1 with **P0–P3 implemented** (27–28 Dec 2026); P4–P7 remain planned. What is actually in the repo — files, counts, tests, copies, deviations, eval numbers — is recorded in **§0.2 Implementation status**.
**Builds on:** `LEARN_PLATFORM.md` (the 200 lessons, v4 forecast, 20 labs) and `FIRST_PLAN.md` (taxonomy + forecaster).
**Decision:** add a **two-way AI teacher room** to every @200 lesson: the student talks or types, the AI **draws on a live whiteboard, labels it, writes short text and speaks it aloud**, checks that each idea landed, and lets the student interrupt at any moment. It is grounded in our 200 lessons / 1,288 PYQs / knowledge graph, and borrows the best ideas from **LearnHarness**, **Game-Anything**, **Graphify**, and two open-source AI-whiteboard tutors.

---

## 0. One-page summary

### What we will build ("Tutor Room")

A new route **`/tutor/:topicId`** (opened from every lesson with **“Teach me on the board”**; also from the Learn hub).

```
┌───────────────────────────────────────────────┬──────────────────────────┐
│  WHITEBOARD  (SVG, animated, zoomable)        │  CHAT / NARRATION        │
│                                               │  ─ student question      │
│   title • axes • arrays • trees • graphs      │  ─ teacher: 1–2 lines    │
│   formulas • code • tables • highlights       │  ─ check (MCQ/NAT)       │
│   [embedded interactive lab / widget]         │  ─ "Why?" etc. chips     │
├───────────────────────────────────────────────┴──────────────────────────┤
│  🎤 Hold to talk   │  Type a question…                    │  Mute · Replay │
└───────────────────────────────────────────────────────────────────────────┘
```

**The loop:** probe → minimal plan → **one reasoning step at a time** (draw + say + caption) → **check** → repair or continue → summary → playable challenge (optional).

**The five non-negotiables (from the research):**

1. **Grounded, not generated from thin air.** Every taught step comes from the chosen lesson / its PYQs / the knowledge graph. Out-of-scope questions get an honest “not in this topic” answer.
2. **Board correctness beats board beauty.** Prefer semantic drawing ops (renderer computes geometry) and a deterministic linter over free-hand coordinates. This directly fixes the dominant failure in the published AI-whiteboard benchmark (12 of 20 failures were drawing errors while the explanation was right).
3. **One reasoning step → one check → repair before building further** (LearnHarness's locked teaching rule; retrieval-practice evidence from our earlier research brief).
4. **Audio is a layer, never the only channel.** Every spoken line is also captioned; mute is always visible; no autoplay before a user gesture; reduced-motion users get no forced animation.
5. **Always works when the AI is down.** A scripted demo lesson (no API key needed) replays through the same board protocol; live AI is an upgrade, not a single point of failure.

### The three layers of "graphs" (do not conflate them)

| Graph | What it is | Built from | Used by | Where it lives |
|---|---|---|---|---|
| **A. Curriculum Knowledge Graph** | Objective propositions, prerequisite terms, pitfalls, PYQs, hierarchy | Our 200 lessons + taxonomy + Q.json (deterministic) | Planner, tutor context, knowledge map | `focus-flow/src/data/tutor/curriculum_graph.json` |
| **B. Code Knowledge Graph** | Functions, imports, calls, communities of *this codebase* | **Graphify** (already ran: 829 nodes / 2,047 edges / 57 communities) | Us (build & impact analysis) | `focus-flow/graphify-out/graph.json` |
| **C. Learner Evidence Overlay** | What *this student* has shown they hold (not an “ability score”) | Probe answers, checks, completed lessons | Planner pruning & review | Browser `localStorage` (`gate2027_v4_tutor_v1`) |

### What each source contributes

| Source | Biggest idea we take | Details we also use | License |
|---|---|---|---|
| **LearnHarness** | Teaching = **one motivated reasoning step at a time, each verified by a check**, inside a persistent **proposition/chain knowledge graph** | two knowledge states (current vs goal); minimal dependency tree; “unconditional truths first”; “how could I have discovered this?”; side-question companion; visual/demo built & verified by a render-and-inspect loop; **no mastery ratings stored** | **AGPL-3.0** → prompt fragments + methodology doc copied/adapted with attribution in P0–P2; no app code copied (see §0.2 + `prompts/NOTICE.md`) |
| **Game-Anything** | **Knowledge→mechanic contract**: every rule maps to a game rule; every misconception becomes a losing state; test with an *informed* vs *ablated* player | `statement / boundary / misconception / dependsOn / mechanic / verification`; Play → Reflect → Improve; audio design rules (unlock on gesture, one context, mute, never sound-only info); verification before delivery | **MIT** (code reuse allowed with notice; we still only borrow concepts) |
| **Graphify** (the “Claude graph skill”) | A code knowledge graph built locally with **0 LLM credits** | ran it: 829 nodes, 2,047 edges, 57 communities across 115 code files; `explain / path / query`; project-scoped skill installed + `.claude/CLAUDE.md` | **Apache-2.0** |
| **whiteboard-ai-tutor** | **JSON board protocol**: model emits text+drawing ops; browser animates; interruption sends board state | 1600×900, 6 ops, unique ids, erase-by-id; linter; measured 288 runs / 6 models, 64 blind-reviewed boards, 20 failures, 12 drawing-related; first-step 2.2–11.7 s; $0.001–$0.031 per lesson | **MIT** |
| **llm-whiteboard-tutor** | **Tool calls are the rendering protocol** over SSE; `wait`/`say` give pacing; 4–6 model rounds per lesson | 9 simple ops, reference worked lesson, coordinate system, key-less replay mode | **MIT** |

> **Evidence honesty:** none of these projects proves *learning gains*. LearnHarness's theory document says explicitly it is “owner theory… not evidence of measured learning outcomes”; the whiteboard benchmark is small (64 boards, AI reviewer); Game-Anything's claims are product claims. We use them as strong design priors and build our own measurable gates (see §14). Our earlier learning-science brief (`learning/research/01_learning_science.md`) carries the peer-reviewed basis for retrieval, spacing, worked examples and feedback.

---

## 0.2 Implementation status — P0–P3 delivered (27–28 Dec 2026)

**Short version:** P0 (protocol + prompts), P1 (curriculum graph + planner), P2 (board engine + Recursion demo) and **P3 (live tutor API + live Q&A + 5 pilot lessons + 20-board pilot eval)** are implemented, tested, built and pushed. **P4–P7 are not started.** Everything below §0.2 remains the target design; this section records what exists now, what was copied from LearnHarness, what was measured, and the gaps honestly.

### Delivered

| Phase | Shipped | Evidence |
|---|---|---|
| **P0 — protocol** | `src/features/tutor/protocol.ts`: Board Protocol v1 as a zod discriminated union of **19 ops** — 9 raw/control (`write`, `line`, `rect`, `ellipse`, `path`, `highlight`, `erase`, `clear`, `focus`) + 10 semantic (`formula`, `array`, `stack`, `tree`, `flow`, `code`, `table`, `numberLine`, `graph`, `widget`); Beat (`v`, `beat`, `step`, `say` ≤ 300, `ops` ≤ 14, `check`) and Check (MCQ: exactly 4 options; NAT: answer ± tolerance — **tolerance ≥ 0**, 0 = exact, fixed in P3 from `> 0` after the pilot eval) schemas; `validateBeat` / `validateCheck` / `validateLessonBeats` (contiguous steps, **exactly one check per step**, check on the step's last beat, globally unique op ids, ≤ 24 beats); `isCheckCorrect`. `board/text.ts` deterministic glyph metric; `board/lint.ts` auto-repair; `board/state.ts` pure `applyBeat` + per-beat snapshots + board summary. | `tutorProtocol.test.ts` (10), `tutorLint.test.ts` (10) |
| **P0/P3 — prompt library** | `src/features/tutor/prompts/`: **16 teacher segments + 5 side-chat segments** ported from LearnHarness (`b7b325f`), `NOTICE.md`, full `LICENSE-AGPL-3.0.txt`. **Six files verbatim** (05-method, 10-voice, 15-accuracy, 35-side-conversations, side-chat/90-style, docs/teaching-methodology → `METHODOLOGY.md`); the rest adapted to beats/checks/board/curriculum graph. **P3:** `teacher/compact.md` (compressed runtime profile for Groq 8k TPM), `generated.ts` (embedded by `scripts/embed_tutor_prompts.mjs`; sync-tested), `prompts/index.ts` mirrors LearnHarness composition — base → `teacher/*` sorted → `shared/*` sorted; side-chat: base → voice → accuracy → formatting → style; trimmed, empty segments dropped, joined `\n\n---\n\n`; override map + manifest. **Used live in P3** (compact on Groq; full for large-context providers). | `tutorPrompts.test.ts` (10) |
| **P1 — curriculum graph + planner** | `learning/build_curriculum_graph.py` (deterministic, no LLM) reads `learning/out/lessons_full.json` + `Q.json` → `learning/out/curriculum_graph.json` (1.77 MB) + `.stats.json` + site copy `src/data/tutor/curriculum_graph.json`. **4,311 nodes / 5,848 edges**: micro_topic 200, step 1,056, term 1,086, pitfall 464, pyq 1,288, skill_group 137, topic 68, subject 12; contains 405, has_step 1,056, next 856, requires 985, defines 794, has_pitfall 464, tested_by 1,288. `src/features/tutor/graph.ts`: typed reader, `getTopicSteps`, `getPrereqTermIds`, `getPitfalls`, `getPyqNodes`, `computeNeed`, `orderNeed`, `planForTopic(topicId, held)`, `buildTopicParents`, `describeTopic`, `termIdsFromLabels`. | `tutorGraph.test.ts` (7): counts, ids/endpoints/orphans, Recursion = 5 prereq terms + 5 steps + 21 PYQs, pruning, **Need closure == brute-force enumeration on random DAGs**, 200 ranks 1..200 |
| **P2 — board engine + offline demo** | `board/BoardStage.tsx`: deterministic SVG renderer for all ops (KaTeX formulas; semantic layouts for array/stack/tree/flow/code/table/numberLine/graph; `widget` = placeholder labelled "wired in next phase"); arrow markers, dot-grid paper, `aria-label`, reduced-motion handling. `src/data/tutor/demo_recursion.json`: hand-verified script, **6 beats / 5 reasoning steps / 5 checks**, topic `mt_8b2f24b360eca51c`, GATE 2011 `foo(345,10) = 12` trace, **zero lint issues**. `pages/TutorRoom.tsx`: board + transcript, **check gating** (Next locked until correct or "I understand the explanation — continue"), wrong-answer explanation + retry, finish card linking to `/practice` + `/learn/:id`, fallback for topics without a demo. Route **`/tutor/:topicId`** lazy-loaded; **"Teach me on the board"** button on every lesson; MainLayout title; entry/highlight CSS with `prefers-reduced-motion`. | `tutorRoom.test.tsx` (4); `npm run build` OK |

### Verification (run 27 Dec 2026, from `focus-flow/`)

```text
npx tsc --noEmit      → 0 errors
npx vitest run        → 8 test files, 64 tests passed (26 pre-existing + 38 new)
npm run build         → built in 9.80s
```

```text
dist/assets/index-*.js        5,800.53 kB │ gzip 1,368.62 kB   (pre-tutor: 5,800.15 / 1,368.45 → +0.38 kB raw, +0.17 kB gz)
dist/assets/TutorRoom-*.js      366.90 kB │ gzip   105.24 kB   (lazy; includes KaTeX + demo)
dist/assets/Lesson-*.js       1,068.47 kB │ gzip   311.15 kB
dist/assets/TutorRoom-*.css      29.17 kB │ gzip     8.03 kB
```

New tests: `tutorProtocol` 9, `tutorLint` 10, `tutorGraph` 7, `tutorRoom` 4, `tutorPrompts` 8 = **38**. The Graphify code graph was refreshed after the implementation: **1,006 nodes / 2,381 edges / 65 communities** (was 829 / 2,047 / 57 at `fed0e7c6`), committed in `focus-flow/graphify-out/` (cache ignored).

### How to open it

```powershell
cd focus-flow
npm run dev
# → http://localhost:5173/tutor/mt_8b2f24b360eca51c
# or: Learn @200 → Recursion (rank #1) → "Teach me on the board"
```

The Recursion demo is fully offline (no API key, no network). Every other topic currently shows the "AI Whiteboard Tutor — doesn't have a whiteboard demo yet" fallback with a link to the Recursion demo.

### What was reused/copied — explicitly

| Source | What landed in the repo | Licence handling |
|---|---|---|
| **LearnHarness** (`amosblomqvist/learnharness`, commit `b7b325f`, 27 Dec 2026) | **Verbatim**: `teacher/05-method.md`, `shared/10-voice.md`, `shared/15-accuracy.md`, `shared/35-side-conversations.md`, `side-chat/90-style.md`, `docs/teaching-methodology.md` → `prompts/METHODOLOGY.md`. **Adapted** (tool names → beats/checks/board/graph, new board section): base system prompt, planning, teaching, predictions/check cycle, question principles, demos/figures, mental model, learning evidence, question tools, confidence, formatting, side-chat base; plus a new `teacher/15-board.md` (Board Protocol v1). Composition order, override semantics and side-chat segment order copied from `src/agent/prompt-segments.ts` + `src/agent/side-chat.ts`. | AGPL-3.0: `prompts/NOTICE.md` + `prompts/LICENSE-AGPL-3.0.txt`; each ported file has a header naming its upstream path and commit. |
| **whiteboard-ai-tutor** (MIT) | Protocol constants/layout discipline: 1600×900, unique ids, erase-by-id, ≤ ops per beat, deterministic linter, narration must match drawing. | Concepts only; no code copied. |
| **Game-Anything** (MIT), **llm-whiteboard-tutor** (MIT), **Graphify** (Apache-2.0) | Concept/contract ideas (widget/lab, SSE pacing, code-graph workflow); Graphify CLI run on `focus-flow`. | No Game-Anything or llm-whiteboard-tutor code copied. |

No LearnHarness application code was copied (only prompt text + the methodology doc, both AGPL-3.0 and marked). **Licence obligation:** the `prompts/` directory is an AGPL-3.0 derivative; if the site must stay non-AGPL, those fragments must be rewritten in our own words before distribution — until then keep the notice + licence and make the corresponding source available.

### Deviations and honest gaps

1. **Op count**: the plan sketched "9 core + 16 semantic"; the implementation freezes **9 raw/control + 10 semantic = 19 ops**. `plot` is covered by `graph` + `numberLine`; `widget` renders a labelled placeholder until P5 wires the labs.
2. **Linter scope**: it clamps boxes/endpoints/semantic anchors, clamps fonts, wraps/truncates `write` text, drops zero-length lines and renames duplicate ids. It does **not** yet run a global overlap detector or a semantic-edge referential check (dangling `from`/`to` in tree/flow/graph); those are handled by prompt layout discipline now, and should be added before the blind-review gate (G3/G6).
3. **Only Recursion has a scripted demo.** Other topics fall back; no pre-generation batch yet (P3/P7).
4. **No live API, no chat/side chat, no voice/STT/TTS, no probe/persistence, no interactive widgets yet** — P3–P6. The prompt library is ready for P3 but unused at runtime.
5. **Not ported from LearnHarness** (no matching surface yet): `prober/`, `practice/`, `shared/18-saved-session-evidence.md`, `shared/30-learner-files.md`, `teacher/40-jobs.md`, `teacher/55-images.md`.
6. **Decisions in §16 are still unanswered**; P0–P2 did not depend on them. The recommended defaults remain the working assumptions for P3–P4.
7. **Build warnings**: Vite's pre-existing >500 kB chunk warning and an outdated-browserslist-data notice remain; neither was introduced by the tutor.

### Gates at P0–P2

| Gate | Status | Evidence |
|---|---|---|
| G1 existing product intact | ✅ for P0–P2 scope | 26/26 pre-existing tests still pass; 64 total; tsc 0; build OK; `Q.json` untouched; `/learn` routes untouched |
| G2 protocol validity | ✅ unit-level | unknown ops, wrong types, bad colours, >14 ops, bad answer index, non-contiguous steps, missing/duplicate/misplaced checks, duplicate ids all rejected; demo 6/6 beats valid. Live-model ≥99% is a P3 measurement |
| G3 linter | ◐ partial | planted bad-ops tests pass (bounds, font, wrap, truncate, zero-length, duplicate-id); demo 0 issues; **overlap + semantic-edge checks outstanding** |
| G11 data & graph | ✅ | exact counts; unique ids; every edge endpoint exists; no orphan micro-topics; Need closure == brute force on random DAGs |
| G13 performance budget | ✅ | eager entry +0.17 kB gz; `/tutor` lazy chunk; demo JSON tiny |
| G4–G5 | ✅/◐ measured in P3 pilot | see **P3** below (first-beat p50 875 ms / p90 1,131 ms; tokens measured; dollar cost pending price sheet) |
| G6–G10, G12 | ⬜ | P4–P7 (blind review, spoiler traps, audio, a11y, resilience, games) |

### P3 — live tutor API & pilot lessons (28 Dec 2026) — ✅ done

| Area | What shipped | Evidence |
|---|---|---|
| API routes | `api/tutor/turn.ts` (Vercel Node function; the same handler is mounted by `vite-plugin-tutor-api.ts` in `npm run dev`) and `api/tutor/health.ts`; internals `api/_lib/{http,guard,parse,context,turn,model}.ts`. `POST /api/tutor/turn` streams NDJSON `meta / beat / chat / skip / done / error`; `400/405/413/429/503` before the stream; 64 KB body cap; client disconnect aborts the upstream call; per-IP token bucket (12 burst, 6/min) and per-session budget (8 model calls, 20k output tokens) — in-memory, best effort. `GET /api/tutor/health` reports `live` without exposing keys. | `tutorApiHttp.test.ts` (9), `tutorApiGuard.test.ts` (3), `tutorApiParse.test.ts` (5), `tutorApiModel.test.ts` (7) |
| Orchestrator | `runTutorTurn` streams a step's beats as soon as the step is complete (its last beat carries exactly one check); invalid/incomplete output is held and repaired (up to 2 calls); structural checks; only a valid prefix of complete steps is ever sent on partial lessons (`done.warnings`, `remainingSteps`); `error(protocol)` when no step completes; `interrupt/simpler/example` stream valid beats/chat, repair or skip invalid lines; late beats after an emitted step are dropped. | `tutorApiTurn.test.ts` (15): repairs (schema + structure), failure, partial, fenced/pretty `{beats:[...]}`, budget, timeout, nothing_to_teach, quiz, supplementary modes |
| Model adapter | Provider-agnostic OpenAI-compatible SSE (`/chat/completions`); default Groq `openai/gpt-oss-120b`; reasoning deltas ignored; usage captured; 45 s default timeout; 429 and Groq's 413 token-per-minute error → `rate_limited`, 401/403 → `model_auth`; no SDK. Any provider via `TUTOR_BASE_URL`/`TUTOR_API_KEY`/`TUTOR_MODEL`. | 7 adapter tests + live calls |
| Prompts & context | `teacher/compact.md` is the runtime profile on Groq (`TUTOR_PROMPT_PROFILE=auto` → compact for Groq, full otherwise). `api/_lib/context.ts` builds system → `TOPIC PACK` (`lesson_packs.json`: 200 topics, 0.81 MB, built from `lessons_full.json` by `learning/build_tutor_packs.py`) → `GRAPH FACTS` (P1 planner, held nodes, pitfalls, PYQs) → `BOARD STATE` → `LEARNER STATE` → `RECENT CONVERSATION` → `CURRENT REQUEST` (teach / quiz / interrupt / simpler / example). `heldTerms`/`heldSteps` prune via the `Need` closure. | `tutorApiContext.test.ts` (10); compact teach turns measured ≈3.0–3.6k input tokens |
| Pilot scripts | `scripts/generate_board_scripts.ts` runs the real pipeline; output `src/data/tutor/scripts/<topicId>.json`. **All five pilots playable:** Recursion (hand demo) + generated **Pipeline #3, Cache #4, Conditional Probability #20, DFS #24** — each 5 steps / 5 checks, lint-clean, fact spot-checks in tests. The client lazily imports the 4 generated scripts; Recursion stays bundled for instant offline play. | `tutorScripts.test.ts` (8) |
| Client | `TutorRoom` loads any pilot script, adds live **Ask / Simpler / Worked example** (mode interrupt/simpler/example with current board objects, learner state, history, session id), renders chat + narrated reply beats + the combined reply board, shows friendly API errors, and offers **Generate this lesson live** on the fallback for the other 195 topics. `streamTutorTurn` re-validates each beat client-side before display. | `tutorClient.test.ts` (6), `tutorRoomLive.test.tsx` (6) |
| Deploy & docs | `vercel.json`: rewrite `/((?!api/|assets/|favicon.ico).*) → index.html` (API no longer swallowed), `functions: api/**/*.ts → maxDuration 60`. Server-only env `GROQ_API_KEY` / `TUTOR_API_KEY` (+ optional `TUTOR_*`). `npm run typecheck` covers app + api/scripts. Setup/API/eval docs in `focus-flow/TUTOR_P3.md`. | `vercel.json`, `TUTOR_P3.md` |

**Verification (28 Dec 2026, from `focus-flow/`)**

- `npm run typecheck` → app + api **0 errors**; `npx vitest run` → **17 files / 136 tests passed** (64 at P2 + 72 new in P3); `npm run build` → OK in 8.83 s.
- Build: `TutorRoom` **383.34 kB / 110.28 kB gz** (P2 366.90 / 105.24 → +5.04 kB gz for the client live UI); four lazy pilot chunks 3.94–4.54 kB each; eager entry unchanged at **5,800.54 kB / 1,368.62 kB gz**.
- Dev-server live check: `GET /api/tutor/health` → `{ok:true, live:true, provider:"groq", model:"openai/gpt-oss-120b"}`; `POST` interrupt → `meta, chat, done` in **993 ms** (255 ms first byte) with the no-spoiler answer.
- **P3 pilot eval — 20 boards = 5 pilot topics × teach / interrupt / simpler / example** (`scripts/eval_pilot.ts`, Groq `gpt-oss-120b`, compact profile):
  - **Run 1 (before tuning):** 20/20 complete, **13/20 schema-first-try (65%)** → gate not met. Diagnoses: one teach repair from `tolerance: 0` (schema had required `> 0`), ambiguous required fields for supplementary reply beats, and 5 calls retried on the 8k-TPM keys.
  - **Fixes:** NAT `tolerance ≥ 0` (0 = exact) in schema + tests; explicit complete-beat examples/instructions for `interrupt/simpler/example` in the compact prompt and mode instructions; Groq 413 TPM mapped to `rate_limited`.
  - **Run 2:** **20/20 boards complete; 5/5 teach lessons complete (5 steps / 5 checks each); 19/20 schema-first-try = 95.0% → pilot gate PASS** (14/20 single-attempt; 6 needed transport retries on the 8k-TPM keys, and one board — #24 simpler — also needed one schema repair). **First beat p50 875 ms / p90 1,131 ms** (n=15); first reply p50 573 ms / p90 1,014 ms (n=20); tokens **in 72,857 / out 12,017** (teach avg 3,477 in / 1,508 out; ~601 output tokens per board). Raw rows: `eval/pilot_20_results.jsonl`, `eval/pilot_20_results_run1.jsonl`; reports `eval/p3_pilot_report.md`, `eval/p3_pilot_report_run1.md`.
  - **G4:** first-beat p50 875 ms ≤ 3.5 s and p90 1,131 ms ≤ 8 s **on this pilot sample (n=15)**; the plan's ≥30-turn measurement is still open. **G5:** tokens measured; dollar cost needs the current provider price sheet (not asserted here); budget caps enforced best-effort. **G6:** blind review (90 boards) still open — only my own check of the 4 generated scripts + fact spot-check tests.

**Deviations / honest gaps after P3**

1. **Compact prompt on Groq:** the full LearnHarness prompt library is ~50k chars (~12–14k tokens) and exceeds Groq's 8,000 TPM; `TUTOR_PROMPT_PROFILE=auto` therefore uses `compact` on Groq and `full` elsewhere. Both are in the repo; compact is derived from the same doctrine.
2. **Guard is in-memory per serverless instance** (no distributed limiter). The production handler uses **one** key (`TUTOR_API_KEY`/`GROQ_API_KEY`/`GROQ_API_KEY_1`); the multi-key rotation + TPM retry lives in the generator/evaluator only. On a single 8k-TPM key, bursts can return `rate_limited` (the UI says to retry). Add key rotation or a higher tier before public launch.
3. **Live teach UI** collects and validates the complete streamed lesson before starting playback (the server still streams step-by-step; live Q&A replies render immediately). In-session streaming playback is not implemented.
4. **`simpler` / `example` can reply chat-only** (plan said chat-only only for `interrupt`); the API supports `quiz` with tests but the UI does not expose it yet.
5. **Side-chat helper prompt** (`composeSideChatPrompt`) exists but P3 interrupts use the teacher prompt; the helper is not wired yet (P5).
6. **Only 5 pilots scripted**; Top-40 pre-generation not done (P7). Recursion keeps the hand demo.
7. **No persistence/probe** (learner state comes only from the current page session), no voice (P4), no widgets (P5), no games (P6). Linter overlap + semantic-edge checks remain outstanding (G3).
8. **One model evaluated** (`openai/gpt-oss-120b`); no model comparison, no blind review.

### Next session (P4)

Audio & barge-in: `useSpeech` (SpeechSynthesis queue synced to beats, captions, mute persisted, autoplay after a tap), STT (browser SpeechRecognition fallback + `/api/tutor/stt` via Groq `whisper-large-v3`), mic press cancels TTS + animation, and a settings surface. Then P5 (probe/persistence/side-chat/widgets), P6 (games), P7 (Top-40 scripts, blind review, hardening).

---

## 1. What I actually read (and what I ran)

| Done on 27 Dec 2026 | Result |
|---|---|
| `git clone --depth 1` → `learning/research/_repos/learnharness` | 1,655 files / 24.2 MB. Read README, `docs/teaching-methodology.md`, `docs/architecture.md`, teacher/prober/side-chat prompts, drawing-pad README, graph contract |
| `git clone --depth 1` → `learning/research/_repos/Game-Anything` | 6,107 files / 459.5 MB. Read README, `harness/README.md`, `modes/`, skills (`ga-game-design`, `ga-audio`, …), `games/sorter/design/knowledge.json` + `env-card.md`, `gamehub/README.md` |
| Fetched reference docs → `learning/research/_refs/` | `whiteboard-ai-tutor.md` (+ its `protocol/PROTOCOL.en.md`), `llm-whiteboard-tutor.md`, `graphify.md`, `deeptutor-skill.md` |
| **Installed Graphify** (`pip install graphifyy`, v0.9.134) and ran `graphify extract . --code-only` in `focus-flow` | **`focus-flow/graphify-out/graph.json`: 829 nodes · 2,047 edges · 57 communities · 115 code files**; report `GRAPH_REPORT.md`; `graphify explain "src_app_lesson"` → direct dependency map; graph at commit `fed0e7c6`. Community labels are placeholders (labeling needs an LLM; not required). |
| Registered Graphify in project + copied Claude skills | `.claude/skills/graphify/`, `.claude/CLAUDE.md`, `.claude/settings.json`; **16 skill folders** from `~/.claude/skills` → `.claude/skills/` (design, design-system, ui-styling, ui-ux-pro-max, slides, …). **There was no knowledge-graph skill in the local Claude skills**; the graph skill is Graphify. |
| Existing older `.code-graph/index.db` | 311 files · 1,393 nodes · 2,808 edges · 1,166 embeddings (a second, legacy code graph) |

**Not literally every byte:** I did not read the 459 MB of Game-Anything art/audio binaries or the whole ANSI-colored source tree line by line. I read the parts that carry the ideas (docs, prompts, contracts, benchmark results, representative games). The two requested repos are cloned locally if we need deeper reads later.

### Additional research findings that shape the design

1. **AI whiteboards fail more on drawing than on explanation.** whiteboard-ai-tutor: 64 blind-reviewed boards, 20 failed; **12 of 20 failures were drawing faults** (6 reversed a direction/season, 6 put a point ~80 px off the intersection). This is why this plan is *semantic-ops first* and has a linter.
2. **Latency is a first-stroke problem.** Same benchmark: median first step ready 2.2 s (fastest model) → 11.7 s (slowest); costs $0.001–$0.031 per lesson. Full-lesson JSON before any drawing feels broken. → **stream beats**.
3. **Interruption is expected behaviour, not an error.** The tutor receives the question *plus the board state* (ids, types, boxes, text) and may erase/annotate by id; it answers on the same board.
4. **Semantic widgets are the unlock.** whiteboard-ai-tutor's v1.1 widget experiment: model emits `{"op":"widget","kind":"supply-demand","params":{…}}`, the player computes **every coordinate, label and readout**; schema passed 54/54 calls. Our 9 labs are already hand-written widgets — reuse them.
5. **Knowledge graphs should store propositions + reasoning chains, not “mastery”.** LearnHarness extracts from teacher prose via `extractor → identity auditor → deterministic merge`, with provenance per node; it explicitly does not store learner ability levels.
6. **Side chat protects the lesson.** LearnHarness answers questions in a toolless side conversation with a reconstruction of the visible lesson, and when a question is open it refuses to give the answer away. It forwards new exchanges to the main teacher on the next turn.
7. **A check after every reasoning step is a locked design rule** in LearnHarness. “Teach first, check second”; a wrong answer means resume teaching, not “next”.
8. **Game-Anything's hardest lesson:** a game only teaches if the *mechanic* forces the knowledge. Their `knowledge.json` pairs each claim with a mechanic and a **verification**, and their benchmark compares an **informed policy** against an **ablated policy running on the misconception**. If the ablated agent doesn't lose, the game doesn't test it.
9. **No graph skill in Claude's local skills.** `anthropics/skills` has no knowledge-graph skill either (checked: docx, pdf, pptx, xlsx, canvas-design, frontend-design, claude-api, skill-creator, …). Graphify (165k★) is the `/graphify` skill for knowledge graphs. We installed it and ran it.

---

## 2. What we already have to build on

| Asset | Numbers / details |
|---|---|
| **Lessons** | 200/200 @200 topics, 1,056 reasoning steps, 985 prerequisite assertions (563 distinct), 680 distinct glossary terms, 464 pitfalls, 229 self-contained PYQs embedded, 37 provisional topics |
| **Bank** | Q.json: 1,690 questions, 26 papers (2011–2026), 1,288 top-200 PYQs; v4 forecast (`gate2027_forecast_v4.json`) |
| **Difficulty** | Learn/Exam 1–5 quintiles (~40 each), 50/25/25 time split, total **234.2 h** to exam-ready; difficulty model documented in `learning/research/04_difficulty_and_study_time.md` |
| **Interactive labs** | 20 topics get one of **9 lab kinds** (recursion, pipeline, cache, probability, graph, logic, numberbase, os, automata); 180 topics use the CSS-3D ConceptBoard |
| **Frontend** | React 18 + Vite 6 + TypeScript + Tailwind 3 + shadcn/ui (Radix) + `zod` + `katex` already installed; `react-router-dom` 6; `vitest` tests (26 passing); Vite build ~8 s; learn routes lazy; `vercel.json` exists (SPA rewrites) |
| **Routes** | `/`, `/practice`, `/roadmap`, `/predictions`, `/trends`, `/bookmarks`, `/micro-topics`, `/learn`, `/learn/:topicId` |
| **Progress keys** | `gate2027_v4_learn` (Learn), `gate2027_v4_mastered_mts` / `gate2027_v4_current_day` (Roadmap), `gate_study_progress`, `gate_bookmarks` |
| **Backend** | **None yet** — static site on Vercel. No runtime AI. `.env` has local Groq keys; no keys are in the repo. |
| **Code graph** | Graphify: 829 nodes / 2,047 edges / 57 communities; legacy `.code-graph/index.db` 1,393 nodes |
| **Tutor dependencies to add** | **None mandatory.** Board = SVG + React; animations = CSS/WAAPI; TTS = `window.speechSynthesis`; STT = browser SpeechRecognition + optional Groq Whisper server route. New npm deps only if we choose a server TTS SDK. |

**Graphify map of the integration point (measured):** `App()` --calls→ `Lesson` --imports_from→ `Lesson.tsx` --contains→ `Lesson()`. Use `graphify explain "src_pages_lesson_lesson"` / `graphify path "src_app_app" "src_pages_lesson_lesson"` to get the dependency context before edits. After any code change: `graphify update focus-flow` (AST only, no LLM cost).

---

## 3. The product: "Tutor Room"

### 3.1 Entry points

- **Lesson page header:** primary button **“Teach me on the board”** → `/tutor/<topicId>`. Secondary: “Ask about this step” (opens Tutor Room focused on that step).
- **Learn hub:** a small “▶ Teach me” on each card (or one banner).
- **Micro-topics table / Roadmap Today task:** optional `Tutor` link next to Learn.
- If a student opens `/tutor/:id` directly, show a one-line context header with the topic and a link back to the lesson.

### 3.2 Screen anatomy

**Desktop ≥ 1024 px** — two columns:
- **Left, 60–64%:** the board stage (SVG, aspect 16:9 logical 1600×900). Header strip: topic title, step chip (`Step 2 of 5`), **Replay** (replays current beat), **Pause**, **Mute**, **End**. Footer: small transport (`◀ Step` `Step ▶`), zoom buttons, “widget” area if a lab is embedded.
- **Right, 36–40%:** scrollable conversation. Teacher messages are short: the spoken line + a chip “Check your understanding” when a check exists. Student messages are right-aligned. Under the thread: suggestion chips (`Simpler`, `Example`, `Why?`, `Formula`, `Quiz me`), then composer with a **hold-to-talk mic** and a text field.
- The board and chat stay visible together (side-by-side) on desktop; no scrolling to see the drawing.

**Tablet / mobile < 1024 px** — single column:
- Board occupies the top ~42% viewport (sticky), chat below; composer fixed at bottom.
- The board is **1000×1250 portrait** in this mode (the server tells the model the board size; same ops).
- Buttons ≥ 44 px; no hover-only affordances; text field plus mic (hold-to-talk). “Mute” in the top bar.
- If the phone is rotated to landscape, the desktop layout is used.

**Accessibility (required, not nice-to-have):**
- Every spoken line appears as a caption in the thread and in an `aria-live="polite"` region; focus never moves on its own.
- Keyboard: `Space` (when not typing) toggles play/pause; `M` mute; `←/→` beat navigation; `Tab` reaches every control; visible focus rings.
- `prefers-reduced-motion`: no stroke animations, no camera moves, board redraws instantly; audio still works but never autoplays.
- Contrast: board is off-white `#FBF8F1` with dark ink; min contrast 4.5:1 for all text sizes; colour is never the only carrier of meaning (labels carry the meaning too).
- The board is an SVG with `<title>`/`<desc>` per object group; an “Accessible board text” toggle lists all board text in reading order.

### 3.3 A session, step by step

1. **Open.** If the student has history here, show “Continue” or “Start fresh”. Otherwise:
   - a 3–4 question **probe** (or **“I'm starting from zero”** to skip), which measures which prerequisite ideas are already held. (LearnHarness's “Measure” phase.)
2. **Plan preview.** A compact “What we'll cover” strip (3–5 milestones, from the lesson's steps). Not a wall of text; it is the map, not the road (LearnHarness: the plan's resolution must not leak into the lesson).
3. **Teach.** Beat by beat: the board draws; a caption appears; the teacher voice reads the `say`; the chat thread gets the same one-liner. The student may answer nothing and just watch — or interrupt.
4. **Check.** After each reasoning step, a `Check your understanding` card appears in the thread (MCQ 4 options or numeric answer). One click/tap. 
   - Correct → short confirmation; next step.
   - Wrong → the teacher **diagnoses and repairs** (redraws/highlights the relevant part, gives a shorter explanation), then a variant check. It never just says “incorrect” and moves on.
5. **Interrupt / ask anything.** Student taps the mic (or types) at any time. The board freezes; speech stops; a chat answer arrives. If the answer needs drawing, the board is updated (erase/annotate/new beats) on the same canvas. Then the lesson resumes.
6. **Finish.** Summary card: 3 bullet propositions + 1 pitfall + “Practice the N PYQs” (`/practice?...`) + “Mark lesson complete” (updates the existing Learn progress). Optional: **Play a challenge** (Game-Anything layer, §9).
7. **Resume later.** Session log (beats, check answers, board at pause) persists in `localStorage`; reopening restores the last conversation view.

### 3.4 Modes & suggestion chips

| Trigger | Behaviour |
|---|---|
| default | Teach the topic from the plan |
| Chip **“Simpler”** | Re-explain the *current* step with smaller words and one concrete example; shorter board retake |
| Chip **“Example”** | One worked example, ideally a real PYQ of this topic |
| Chip **“Why?”** | The reason behind the current claim (motivation, not restatement) |
| Chip **“Formula”** | Write the formula with symbols defined on the board (KaTeX); then a one-line meaning |
| Chip **“Quiz me”** | 2–4 graded items drawn from the topic's PYQs and common pitfalls; not a new lesson |
| Free question | Answer it. If it is conceptual → draw; if it is a tiny definition → chat only. If it concerns an open check → clarify but **do not give the answer away** (LearnHarness side-chat rule). |

### 3.5 What the AI is NOT allowed to do

- No answer-key leakage for an open check or an unanswered PYQ.
- No teaching of topics outside the @200 / GATE CS 2027 syllabus without saying “this is outside your @200 scope”.
- No unsupported exotic claims: it may use only the supplied lesson facts + its general CS knowledge; for a numeric answer it must compute stepwise; if unsure it says so.
- No arbitrary HTML/JS/URLs on the board (renderer accepts only whitelisted ops; text is escaped; no inline scripts).

---

## 4. Whiteboard Protocol v1 (`plan` + `beat` + `ops`)

This is the heart of the feature and the part most likely to fail quietly, so it is specified tightly. We take whiteboard-ai-tutor's protocol discipline (fixed canvas, unique ids, one idea per step, narration must match the drawing, erase by id) and extend it with **semantic ops** and **widgets**.

### 4.1 Logic board & coordinate system

- Desktop: **1600 × 900** logical units, origin top-left, x→right, y→down. Minimum margin **48 units** on all sides.
- Mobile portrait: **1000 × 1250**. The client sends `board = {w,h}`; the prompt interpolates it.
- Text metrics used by the layout estimator: Latin char width ≈ `0.52 × size`; line height `1.3 × size`; body 30–34, labels 22–26, titles 44–52; **never below 22**.
- The renderer scales the logical board to the stage with `preserveAspectRatio="xMidYMid meet"`; zoom 0.75–2.0 via buttons/pinch.
- Colours: `ink` (#1F2937), `blue` (#2563EB), `red` (#DC2626), `green` (#059669), `amber` (#B45309), `violet` (#6D28D9), `gray` (#6B7280). Fill = same hue at 12% alpha. Dark ink on light paper.

### 4.2 Beat object (the unit the model emits; NDJSON line per beat)

```json
{"v":1,"beat":3,"step":2,"say":"When the block gets smaller, offset bits shrink — so the tag must grow.",
 "ops":[
   {"op":"write","id":"t3","x":80,"y":90,"size":40,"text":"Block size ↓  →  offset bits ↓  →  tag bits ↑"},
   {"op":"array","id":"addr","x":80,"y":230,"w":1100,"bits":12,"fields":[["tag",7,"violet"],["index",3,"amber"],["offset",2,"green"]]},
   {"op":"highlight","ids":["addr"],"colour":"amber"},
   {"op":"erase","ids":["oldNote"]}
 ],
 "check":null}
```

- **`beat`**: monotonically increasing per session; each beat is a complete line of JSON → the client can animate it **the instant its newline arrives**.
- **`step`**: which reasoning step it belongs to (1..k). A reasoning step = 1–3 beats and **exactly one** check.
- **`say`**: 1–2 short sentences (≤ 30 words) — the spoken line and the caption; must describe only what is on/being drawn.
- **`ops`**: ≤ 12 operations; all ids globally unique in the session.
- **`check`**: `null` on ordinary beats; on the last beat of a reasoning step:

```json
{"id":"chk_2","kind":"mcq","question":"With the same 12-bit address, 8 sets and 8-byte blocks, how many tag bits?",
 "options":["6","7","8","9"],"answer_index":1,
 "explain":"offset = log2(8)=3, index = log2(8)=3, tag = 12−3−3 = 6.","remedy_hint":"Re-check which bits are offset and which are index."}
```

  NAT variant: `{"id":"chk_3","kind":"nat","question":"…","answer":"3.76","tolerance":0.01,"explain":"…"}`.
  Answers are generated by the model **but validated**: answer_index 0–3; options unique; numeric answer parseable; (Phase 5) a deterministic checker where possible (e.g., re-evaluate a formula).

### 4.3 Operation catalogue

**Core drawing ops** (model supplies coordinates; the linter guards them). Ids are required except for `clear`.

| op | fields | notes |
|---|---|---|
| `write` | `id,x,y,text,size?=32,colour?="ink",anchor?="start"\|"middle",weight?` | `\n` allowed; baseline top-left; words wrap by the layout engine if `w` given |
| `line` | `id,x1,y1,x2,y2,colour?,width?,"arrow?":false\|true\|"both",dash?` | arrowhead built by renderer |
| `rect` | `id,x,y,w,h,colour?,width?,fill?,radius?` | |
| `ellipse` | `id,cx,cy,rx,ry,rotate?,colour?,width?,fill?` | |
| `path` | `id,d,colour?,width?,fill?,dash?,arrow?` | absolute SVG `M L H V C Q A Z` only; parser validates |
| `highlight` | `id,ids?:[],x?,y?,w?,h?,colour?,ttl_ms?` | spotlight / pastel region; auto fades or pins |
| `erase` | `ids?:[]` \| `region?:{x,y,w,h}` \| `all?:true` | `region` erases objects whose centre is inside |
| `clear` | `all:true` | wipes board (used only on restart) |

**Semantic ops — preferred when geometry must be exact.** The model supplies *content*, the **renderer computes every coordinate, label, arrow and readout** (Liskov: correctness by construction). Full geometry specs in Appendix A.

| op | key fields | what the renderer draws |
|---|---|---|
| `array` | `id,x,y,w,bits?,values?,fields?[{name,bits,colour}]?` | address bit-segment bar, or an array of cells with indices |
| `formula` | `id,x,y,latex,size?,colour?` | KaTeX render; if parse error → sanitized monospace text |
| `code` | `id,x,y,w,code,lang?,highlightLines?:[]` | monospace block, line numbers, highlighted lines |
| `table` | `id,x,y,w,headers,rows,highlightRow?` | grid; auto column widths |
| `tree` | `id,x,y,w,h,layout:"binary"\|"generic",nodes:[{id,label,value?}],edges?` | auto-layout tree (parents above children), node values, edge labels |
| `graph` | `id,x,y,w,h,nodes:[{id,label,x?,y?}],edges:[{from,to,weight?,label?,directed?}],highlight?:{nodes?,edges?}` | node-link diagram; optional manual positions else layered/force-free circular layout |
| `flow` | `id,x,y,w,h,nodes:[{id,label,kind?}],edges:[{from,to,label?}],direction:"LR"\|"TB"` | boxes + arrows left→right or top→bottom |
| `stack` / `queue` | `id,x,y,w,values[],top?` | vertical stack / horizontal queue, with top/head arrow |
| `matrix` | `id,x,y,rows:[[]],brackets?` | matrix with brackets; optional row/col labels |
| `plot` | `id,x,y,w,h,xmin,xmax,points?:[[x,y]],curves?:[{expr?,points?,colour?}],axes?:{xlabel?,ylabel?}` | axes, grid, plot; `points`/`points` unions — no arbitrary code eval; expression curves only from a whitelisted set or sampled by the client |
| `numberLine` | `id,x,y,w,min,max,ticks?,markers?:[{value,label,colour?}]` | number line with ticks/markers |
| `pipeline` | `id,x,y,w,stages:[],instructions:[],rows?` | pipeline diagram computed by renderer (reuses PipelineLab math) |
| `widget` | `id,kind:"recursion"\|"pipeline"\|"cache"\|"probability"\|"graph"\|"logic"\|"numberbase"\|"os"\|"automata",x?,y?,w?,params?` | embeds one of our **existing 9 interactive labs** (React) right on the board |
| `focus` | `ids:[]` | dim everything else (spotlight) |

> **Rule for the model:** if a semantic op exists for what you are drawing, use it. Use raw coordinates only for small free-form geometry (a vector, a quick sketch). This is the single biggest correctness lever.

### 4.4 Layout linter & auto-repair (deterministic; runs client-side before showing a beat)

For every beat, before any animation:
1. **Schema** (zod): types, required ids, allowed op names, numeric sanity, path syntax.
2. **Bounds:** all bboxes inside `[48, W−48] × [48, H−48]`; if not → clamp (shift object inward).
3. **Text fit:** estimate width/height (font metrics above); if a `write` would overflow its bbox → shrink font stepwise to 24, then wrap at `w`; if still overflow → shorten to 60 chars with `…` (and log).
4. **Overlap:** text-vs-text and text-vs-figure bbox overlap > threshold (e.g. area overlap > 15%) → shift label to the nearest free anchor around the object; if impossible → mark beat `layout:"tight"` and flag for review.
5. **Arrows:** endpoints must be on/near the target node (within its bbox + 6 units); if semantic `flow`/`graph`→ computed exactly; if raw `line` arrow → snap endpoint to anchor.
6. **KaTeX:** parse with KaTeX; on failure fall back to escaped plain text, never blank.
7. **Whitelist:** reject unknown ops / scripts / `onload` etc. (SVG built from React elements; no `dangerouslySetInnerHTML` except KaTeX's sanitized output).
8. **Result:** the beat is shown only after repair; the linter's issues are logged (`window.__tutorDebug` in dev; counters in eval).

The linter is a *guard*, not a proof: it checks geometric sanity, not factual truth. Factual correctness is addressed by grounding + eval (§6, §14).

### 4.5 Animation, pacing, audio sync

- **One beat at a time.** New beat → first ops appear immediately; lines draw with `stroke-dashoffset` over ~0.35–0.9 s depending on length; text fades/slides in; highlight pulses once. No looping motion.
- **Speech starts with the beat** (or 150 ms after the first stroke). The beat's `say` is queued to TTS; captions show instantly. If TTS is on, next beat begins when **both** the draw animation and the audio finish — or after `max(audioEstimate, 2.2 s)` if audio is unavailable. `wait` op optional (ms) for rhetorical pauses.
- **Pacing controls:** Pause freezes both animation and TTS; Next/Prev jump beats. Prev re-plays from stored snapshots (deterministic render from ops), no model call.
- **Reduced motion:** no stroke animation, no waiting except audio.
- **Board state snapshot:** after every applied beat, build `boardState = [{id, kind, bbox:[x,y,w,h], text?}]`; send the latest 40 objects on the next request. Erase by id works on both ops and widgets.

### 4.6 Interrupt protocol (the two-way heart)

When the student sends a question while a lesson is playing:

1. Client: stop TTS, pause animation (keep current beat on screen), append the student message, show "thinking…".
2. `POST /api/tutor/turn` with:
   ```json
   {"mode":"interrupt","topicId":"mt_…","question":"…","board":{"w":1600,"h":900,"objects":[…40…]},
    "currentStep":2,"beat":3,"recentHistory":[…last 8 messages…],"learnerState":{…}}
   ```
3. Server adds the lesson context + graph facts + system prompt → model.
4. Model never re-draws what exists. It may `erase` ids, `highlight` ids, or add new ops in free space. It returns beats with `step` = current and **no check** (the previous check remains pending unless the question was about it).
5. Client applies the new beats, then the lesson resumes **from where it paused** (we do not discard the remaining planned beats; if the model's answer changes the plan, it emits a `replan` beat with new scope).
6. If the question is just a tiny definition, the model may answer with `chat` only (no board ops) → quick chat reply, no drawing.
7. If the question is not about GATE CS / @200, it says so briefly and offers to continue the lesson.

**Board-state budget:** send ≤ 40 objects, text truncated to 80 chars; if the board has more, send the 25 most recently touched + any highlighted. This keeps context small and prevents the “model forgets what's on the board” failure.

---

## 5. System architecture

### 5.1 Component diagram

```
Browser (React SPA, focus-flow)
 ┌─────────────────────────────────────────────────────────────────────┐
 │ /tutor/:topicId  →  <TutorRoom/>  (lazy route)                       │
 │     ├── <BoardStage/>     SVG renderer + animation + zoom            │
 │     ├── <ChatThread/>     messages, check cards, suggestion chips    │
 │     ├── <Composer/>       text box + hold-to-talk mic                │
 │     ├── useTutorSession() state machine, replay, persistence         │
 │     ├── useSpeech()       speechSynthesis TTS + recognition STT      │
 │     └── <WidgetHost/>     existing 9 labs (RecursionLab, …)          │
 └───────────┬──────────────────────────────────────────┬──────────────┘
             │ POST /api/tutor/turn (NDJSON stream)     │ POST /api/tutor/stt (audio)
             ▼                                          ▼
 Vercel Serverless Functions (Node runtime, same project)
 ┌──────────────────────────────┐   ┌──────────────────────────────┐
 │ api/tutor/turn.ts            │   │ api/tutor/stt.ts             │
 │  • rate-limit / token guard  │   │  • size/type check → Groq    │
 │  • context pack builder      │   │    whisper-large-v3 (or      │
 │  • prompt composer           │   │    browser fallback)         │
 │  • callModel (provider agn.) │   └──────────────────────────────┘
 │  • zod validate / repair     │
 │  • linter (pure functions)   │   optional: api/tutor/tts.ts
 │  • cache lookup              │   (paid TTS; key server-side)
 └───────────┬──────────────────┘
             ▼
   LLM provider (Groq OpenAI-compatible by default;
   any provider via env: base URL + model + key)
```

### 5.2 New routes / files (proposed)

**Frontend (`focus-flow/src/`)**
```
pages/TutorRoom.tsx                       /tutor/:topicId  (React.lazy)
features/tutor/protocol.ts                zod schemas + TS types for Beat/Op/Check/TurnRequest
features/tutor/prompt.ts                  (shared only types; real prompt server-side)
features/tutor/board/layout.ts            semantic op → concrete shapes (pure, testable)
features/tutor/board/ops.ts               apply ops to object registry (pure reducer)
features/tutor/board/linter.ts            validate + auto-repair (pure)
features/tutor/board/BoardStage.tsx       SVG rendering of the object registry
features/tutor/board/animate.ts           stroke/text animations (WAAPI/CSS)
features/tutor/useTutorSession.ts         state machine + streaming reader + persistence
features/tutor/useSpeech.ts               TTS queue, STT, barge-in
features/tutor/persistence.ts             localStorage store (conversations, progress, settings)
features/tutor/WidgetHost.tsx             9 labs as board widgets
data/tutor/curriculum_graph.json          generated (see §6)
data/tutor/demo_recursion.json            scripted offline demo script (hand-written)
test/tutor.*.test.ts(x)                   protocol, linter, reducer, stream, render smoke
```
**Backend (`focus-flow/api/`, Vercel serverless)**
```
api/tutor/turn.ts      main teaching endpoint (POST, NDJSON stream)
api/tutor/stt.ts       optional speech-to-text (Groq whisper) — audio upload
api/tutor/tts.ts       optional premium TTS (if enabled)
api/_lib/model.ts      provider-agnostic chat call (OpenAI-compatible)
api/_lib/prompt.ts     system prompt + context pack assembly (pure, unit-testable)
api/_lib/validate.ts   zod schemas shared with the frontend protocol
api/_lib/guard.ts      per-IP/session rate + token budget
api/_lib/cache.ts      prebuilt board scripts (static import/map)
```
**Modify**
- `App.tsx`: lazy `TutorRoom`, route `/tutor/:topicId`.
- `Lesson.tsx`: **Teach me on the board** button; optionally “ask about this step”.
- `LearnHub.tsx` / `MicroTopics.tsx` / `Roadmap.tsx`: small Tutor link where appropriate.
- `vercel.json`: exclude `/api/*` (and static assets) from the SPA rewrite.
- `vite.config.ts`: dev API middleware (or `vercel dev`).
- `.env.example`: `TUTOR_PROVIDER`, `TUTOR_MODEL`, `GROQ_API_KEY` (or provider key; never client-side).
- `package.json`: no mandatory new deps. Optional: `@vercel/node` types (devDependency).

### 5.3 Serverless reality & deployment

- The site is a static Vite app on Vercel. Adding a **`/api` folder in the same project** gives Node functions at `/api/tutor/turn`. No separate server needed.
- Node runtime (not Edge) so we can stream (`res.write`) NDJSON and read request bodies; set `maxDuration` ~60 s for a turn (prompt + one call, not a whole lesson).
- **Streaming response:** `Content-Type: application/x-ndjson`; each line is one complete beat JSON. Vercel Node functions support streaming responses.
- **`vercel.json` rewrite guard:** current catch-all `"/(.*) → /index.html"` must not swallow `/api/*`. Change rewrite source to exclude `api/` and `assets/` (e.g. negative lookahead), and test `/api/tutor/turn` + `/learn/<id>` on the deployment. (Local `vite preview` already returns 200 for SPA routes; API must be tested with `vercel dev` or the Vite dev middleware.)
- **Local dev:** add a tiny `vite-plugin-tutor-api.ts` that mounts the same handlers as middleware on `POST /api/tutor/*` when `npm run dev` — otherwise use `vercel dev`. (No change to production behavior.)
- **Timeouts & retries:** model call timeout 30 s; 1 repair retry; on failure send `{"type":"error","code":…}` and let the client fall back to the demo script + static lesson.

### 5.4 Model & provider policy

- **Provider-agnostic adapter**: one `callModel({messages, schema, maxTokens, stream})`. Default: **Groq OpenAI-compatible** (`https://api.groq.com/openai/v1`) using the existing account keys (already used for lesson generation). Model candidates to evaluate on our golden set: `openai/gpt-oss-120b` (structured-output reliability, already used), `qwen/qwen3.8-27b`, and any user-supplied provider (Gemini / DeepSeek / NVIDIA NIM / Amazon Bedrock OpenAI-compatible gateway) via env vars.
- **Measured in P3:** the Groq on-demand keys allow **8,000 tokens/minute per key** for `gpt-oss-120b`; a compact teach turn used ~3.0–3.6k input + ~1.5k output tokens. `TUTOR_PROMPT_PROFILE=auto` therefore selects **compact** on Groq and **full** elsewhere; `TUTOR_MAX_TOKENS` defaults to 4,000 so one compact call fits. Groq returns HTTP 413 (not 429) for the TPM limit — mapped to `rate_limited`. Production uses one key; rotate keys or raise the tier for bursts.
- **Choose by measurement, not by brand** (§14): board validity, blind-review pass, first-beat median, cost per lesson. The published whiteboard benchmark is only a prior (its top model may differ from ours).
- One model for teaching + repair; optional “fast first beat” (small model) and “smart repair” (larger model) split if latency demands — same adapter.
- `reasoning_effort: "low"` for narration rounds; `"medium"` only for probe/plan if needed (cost guard).
- **Temperature** 0.2–0.4: enough variety for phrasing, not for facts.
- **No client-side keys.** Browser only ever talks to `/api/tutor/*`.

### 5.5 Context pack (what the server sends to the model, deterministically)

Order: `[system prompt]` → `[TOPIC PACK]` → `[GRAPH FACTS]` → `[BOARD STATE]` → `[LEARNER STATE]` → `[RECENT CONVERSATION]` → `[CURRENT REQUEST]`.

| Block | Content | Tokens (est.) |
|---|---|---:|
| System prompt | **compact** (Groq default): compressed LearnHarness doctrine + exact Board Protocol (~7k chars). **full**: 16 LearnHarness segments (~50k chars) for large-context providers | compact ≈1.7k / full ≈12–14k |
| Topic pack | title, big idea, why it matters, prereqs (6×~20 w), steps (5–7 × ~45 w), terms, formula, traps, worked example, MCQ sample | ~900–1,400 |
| Graph facts | only the subgraph needed: prerequisites of goal, current step's prerequisites, linked pitfalls/PYQs (ids + short labels) | ~150–350 |
| Board state | last ≤40 objects `{id, kind, bbox, text≤80}` | ~150–500 |
| Learner state | held term names, checks history (last 5), completed steps | ~60–200 |
| Recent conversation | last 6–8 messages truncated | ~300–700 |
| Current request | student question / mode instruction | ~30–100 |
| **Total in** | **measured in P3 pilot:** teach avg 3,477; interrupt avg 3,523; simpler avg 4,162; example avg 3,410 (a row with a repair call sums both calls) | **≈3.0–4.2k tokens** per compact turn; full ≈15–17k |

The server enforces the budget **structurally** via per-section character limits in `api/_lib/context.ts` (`LIMITS` per profile), keeping the last 4/6 history entries, 20/40 board objects, 1–3/1–3 PYQs, 5/10 glossary terms and the relevant plan steps. **Compact** (Groq default) keeps prompt + context at ≈12–13k chars (≤ ~3.5k input tokens) so `max_tokens=4000` fits Groq's 8,000 TPM; **full** is ≈57k chars (~14k tokens) and should be used only where context/TPM allow. `TutorTurnRequest` is validated by the shared zod schema; prompt composition is sync-tested against `promptManifest()`; there is no separate `TutorContextSchema` (the typed builder + limits are the guard).

### 5.6 Output contract, validation, repair

- Model outputs **NDJSON lines** (one beat per line). If a response is a single JSON object with `beats`/`steps` array (models sometimes wrap), accept that too (normalize to beats).
- For each parsed beat: zod schema → linter → accept; issues returned to model in a repair message ("beat 3: arrow endpoint not on node; op `array` missing `fields`; fix and resend only the corrected beats"). Max 2 repair attempts per round.
- **Never show an invalid beat (as built):** `teach`/`quiz` hold each step's beats until the step is complete and emit only a valid prefix of complete steps. After 2 repair calls, an invalid beat is dropped; if a step still cannot be completed, emission stops at that step, `done.warnings` says what was dropped, and `remainingSteps` reports the gap. If no step can be completed the stream ends with `error(protocol)` and the UI keeps the scripted lesson. `interrupt/simpler/example` skip an invalid line after repairs (`{"type":"skip","beat":n}`).
- Parsing: read stream; split on newlines; ignore blank; tolerate leading ```json fences from the model. Buffer partial lines. Guard max bytes per line (e.g. 20 KB).
- Checks: an invalid check (bad `answer_index`, invalid `tolerance`, short text, etc.) makes the beat invalid → repair; it is never shown. A step without a valid check on its last beat is not emitted as a lesson step.
- **Anti-hallucination guards (as built):** a) grounding instruction + TOPIC PACK / GRAPH FACTS only; c) the model is told not to invent PYQ years/keys; checks are graded from the emitted answer key. **Not yet built:** b) automatic conflict check against stored PYQ answers, and d) an independent verification pass over final board content (still planned for P5/P7; the 20-board P3 pilot is not a blind factual review).

### 5.7 Request / response examples (full)

**Request — teach**
```json
POST /api/tutor/turn
{"mode":"teach","topicId":"mt_8b2f24b360eca51c","board":{"w":1600,"h":900},
 "learnerState":{"heldTerms":["array","stack"],"completedSteps":[]},
 "recentHistory":[],"question":null,"sinceBeat":null}
```

**Response — NDJSON stream**
```
{"type":"meta","sessionId":"s_…","board":{"w":1600,"h":900},"topicId":"mt_…","plan":["What recursion is","Base + recursive case","The call stack","Trace a real GATE question"]}
{"type":"beat","v":1,"beat":1,"step":1,"say":"A recursive function is a function that calls itself.","ops":[…],"check":null}
{"type":"beat","v":1,"beat":2,"step":1,"say":"It stops at the base case and otherwise shrinks the problem.","ops":[…],"check":{"id":"chk_1","kind":"mcq","question":"…","options":[…],"answer_index":1,"explain":"…"}}
{"type":"done","usage":{"in":2900,"out":640},"remainingBeats":6}
```
Other event types: `{"type":"check_result"}` isn't sent by server — grading is client-side (answer key already in the check event); the client reports results in the next request's learnerState.
`{"type":"error","code":"model_timeout|bad_json|rate_limited|budget","retryAfterMs":…}`.

**Request — interrupt**
```json
POST /api/tutor/turn
{"mode":"interrupt","topicId":"mt_…","question":"Why does the stack grow downwards?",
 "board":{"w":1600,"h":900,"objects":[{"id":"f1","kind":"rect","bbox":[100,80,480,90],"text":"fact(4)"},…]},
 "currentStep":2,"beat":4,"recentHistory":[{"role":"assistant","text":"…"},{"role":"user","text":"…"}]}
```
**Response:** beats with `"step":2` (`"check":null`), optionally `{"type":"resume","fromBeat":5}` — the client resumes the cached next beat.

---

## 6. The Curriculum Knowledge Graph (Graph A)

### 6.1 Why a graph, and why *this* graph

The tutor needs three questions answered **deterministically** (not by an LLM guessing):

1. *“What must this student already hold before this step?”* → prerequisite closure (§7 Proof 1).
2. *“Which facts/terms/pitfalls may I use while teaching this topic?”* → the topic subgraph = the permission slip (grounding).
3. *“What should I ask next to test this idea?”* → pitfalls + linked PYQs + checks.

LearnHarness's graph stores **propositions and reasoning chains** and deliberately **not** ability ratings. We copy that separation. Our graph is **built from the 200 lessons we already wrote** — so it costs **0 LLM tokens** and has provenance to `lessons_full.json`.

### 6.2 Node types & counts (projected from the current corpus; the build script asserts them)

| Node type | Count | Source |
|---|---:|---|
| `subject` | 12 | lesson.subject |
| `topic` | 68 | lesson.topic (among the top 200) |
| `skill_group` | 137 | lesson.skillGroup |
| `micro_topic` | 200 | lesson id + rank + title + subject/topic/skillGroup + difficulty + forecast |
| `step` (proposition) | **1,056** | lesson.steps[i] — title+body, with `provenance.rank/step` |
| `term` (merged prerequisite + glossary) | **1,086** | union of 563 prereq terms + 680 glossary terms − 157 exact overlaps |
| `pitfall` (misconception) | **464** | lesson.traps[i] |
| `pyq` | **1,288** | Q.json records for top-200 topics (year, type, marks, answer, paper) |
| **Total nodes** | **≈ 4,311** | |
| `contains` edges | 405 | subject→topic 68 · topic→skillGroup 137 · skillGroup→micro_topic 200 |
| `micro_topic → step` | 1,056 | membership |
| `step_i → step_{i+1}` | 856 | the lesson's reasoning chain |
| `micro_topic → term` (requires) | 985 | lesson.prereqs order preserved (index in edge meta) |
| `micro_topic → term` (defines/uses) | 794 | lesson.terms |
| `micro_topic → pitfall` | 464 | lesson.traps |
| `pyq → micro_topic` (tested_by) | 1,288 | Q.json |
| **Total edges** | **≈ 5,848** | |

*(Counts computed from the current `lessons_full.json` + Q.json: 68 topics, 137 skill groups, 1,056 steps, 985 prereqs, 563 distinct prereq terms, 680 distinct terms, 157 overlap, 464 traps, 229 embedded PYQs, 1,288 top-200 PYQs.)*

### 6.3 Schema (one file; compact; client & server read-only)

```jsonc
{
  "v": 1, "generated_at": "2026-12-27T…", "source_hash": "sha256(lessons_full.json)",
  "nodes": [
    {"id":"mt:mt_8b2f24b360eca51c","type":"micro_topic","label":"Recursion: Base case, recursive case…",
     "rank":1,"subject":"Programming and Data Structures","topic":"Recursion","skillGroup":"Recursion & Call Stack",
     "difficulty":{"learn":5,"exam":4},"provenance":"lessons_full.json#rank=1"},
    {"id":"step:mt_8b2f…:0","type":"step","label":"What is recursion?","text":"…","idx":0,"provenance":"…steps[0]"},
    {"id":"term:stack","type":"term","label":"stack","gloss":"A data structure where the last item added is removed first (LIFO)."},
    {"id":"pit:mt_8b2f…:0","type":"pitfall","label":"Missing base case causes infinite recursion"},
    {"id":"pyq:GATE_CS_2015_3:…","type":"pyq","year":2015,"qtype":"MCQ","marks":2,"answer":"(B)","provenance":"Q.json"}
  ],
  "edges": [
    {"s":"mt:mt_8b2f…","t":"step:mt_8b2f…:0","rel":"has_step","w":1},
    {"s":"step:mt_8b2f…:0","t":"step:mt_8b2f…:1","rel":"next","w":1},
    {"s":"mt:mt_8b2f…","t":"term:stack","rel":"requires","i":4,"conf":"EXTRACTED"},
    {"s":"mt:mt_8b2f…","t":"pit:mt_8b2f…:0","rel":"has_pitfall"},
    {"s":"pyq:GATE_CS_2015_3:…","t":"mt:mt_8b2f…","rel":"tested_by"}
  ]
}
```

- **Confidence tags** like Graphify: `EXTRACTED` (direct from structured data) vs `INFERRED` (heuristics — *not used by the planner* until manually audited). v1 is 100% EXTRACTED.
- **Provenance** on every node/edge → the tutor can say “this comes from step 3 of your lesson”.
- Deterministic IDs (no random UUIDs) → rebuilding produces a clean diff.
- The graph is **public content**, no learner data in it.

### 6.4 Build procedure (`learning/build_curriculum_graph.py`)

1. Read `learning/out/lessons_full.json`, `Q.json`, `golden_taxonomy.json`, `taxonomy_metadata.json`, `elite_predictions_2027.json`.
2. Create hierarchical nodes (subject/topic/skill_group) from lessons; dedupe canonical slug; add `micro_topic` nodes for exactly the 200 lessons.
3. Add `step`, `term` (normalize: lowercase, trim, collapse spaces; keep a display label), `pitfall`, `pyq` nodes. Merge prereq+glossary terms that normalize identically (157) — one node, two edge relations.
4. Add edges listed above; attach `{"i": idx}` for prereq order; keep `confidence:"EXTRACTED"`.
5. **Assertions (fail the build):** 200 micro_topics; ranks 1..200; unique ids; every edge endpoint exists; no duplicate edge; 1,056 steps; 985 requires; 464 pitfalls; 1,288 PYQs; every `step` belongs to a lesson; density/no-isolated nodes (all 200 microtopics have ≥1 out-edge); no step with empty text.
6. Write `learning/out/curriculum_graph.json` + copy to `focus-flow/src/data/tutor/curriculum_graph.json`; also a stats JSON.
7. A vitest test asserts the same counts on the **copied** file so frontend and data never drift.
8. Optional *later* (Phase 5, not v1): cross-topic `prereq_of` edges via term overlap (e.g. `stack` shared) — emitted as `INFERRED`, need manual review before planner use.

**Retrieval functions (shared TS module, pure):** `getTopicSubgraph(topicId)`, `getPrereqFrontier(topicId, heldTermIds)`, `getStepChain(topicId)`, `getChecks(topicId)`, `getPitfalls(topicId)`, `getPyqs(topicId)`, `getNextTopicSuggestions(topicId)`. No retrieval model/embeddings needed for v1; deterministic array lookup. (Graphify/DeepTutor-style graph RAG is for code/docs; our curriculum is structured enough.)

### 6.5 How the graph is used

| Where | Use |
|---|---|
| **Planner** | compute `Need(goal)` = unheld prerequisite terms + unheld steps up to goal; stop at held nodes |
| **Prompt context** | send only the subgraph for this topic: prereqs, steps, terms, pitfalls, PYQs (bounded) |
| **Checks** | pick pitfalls + PYQs to build questions; model may be given “common misconception” to test |
| **Knowledge map** | optional 2D view: 200 topic nodes clustered by subject, edges = shared prereq terms; colour = completed/seen; shows “what unlocks what” |
| **Progress** | a learner “held” record is stored per term/step from checks; never converted into a single ability score |
| **Rule: no graph write from the model.** The LLM only reads; only deterministic code writes. |

### 6.6 Graph B (code graph) usage in this project

- Location: `focus-flow/graphify-out/graph.json` (829 nodes, 2,047 edges, 57 communities; built from `focus-flow` at commit `fed0e7c6`).
- Commands used / to use: `graphify explain "src_pages_lesson_lesson"`, `graphify path "src_app_app" "src_pages_lesson_lesson"`, `graphify query "…"`; after edits `graphify update focus-flow` (AST only, free).
- Graphify's project skill lives at `.claude/skills/graphify/` and `.claude/CLAUDE.md` tells Claude to consult it before code reads. (Community labels are placeholders because no LLM backend was set for labeling; structure is intact.)
- Legacy `.code-graph/index.db` stays as a second reference (311 files/1,393 nodes/2,808 edges).
- We do **not** ship Graphify to the browser and do not use it for the curriculum graph.

---

## 7. The teaching algorithm

### 7.1 Method (compressed, from LearnHarness `05-method`, `20-teaching`, `10-planning`)

- **Two states:** *current understanding* (what the learner holds as obviously true) and *goal understanding*.
- **Principle i — unconditional truths first:** start from facts the learner can accept as-is (definitions, universal statements). Confirm the foundation, don't build on sand.
- **Principle ii — “how could I have discovered this?”:** every derived step must feel *motivated* (3Blue1Brown style), not decreed; make the connection carry itself; avoid meta-narration (“now I will establish X…”).
- **One reasoning step at a time → one check after each step → repair-or-continue.** Never build on a step not demonstrated. Teach first, then check. A wrong answer means *resume teaching*.
- **Socratic or expository, per step** (can the learner plausibly reason it out?).
- **No coverage for its own sake; minimal tree.** The plan the learner sees is a coarse map, not the lesson segments.
- **Side questions:** answer briefly; may clarify wording/define terms/nudge; **must not solve an open check or give the final step**; main teacher sees new exchanges next round.

### 7.2 State machine (`useTutorSession`)

```
        ┌──────────┐   start    ┌──────────┐  3-4 answers  ┌──────────┐
 OPEN → │  IDLE    │──────────▶│  PROBE   │──────────────▶│  PLAN    │
        └──────────┘  (skip)   └──────────┘               └────┬─────┘
             ▲                        │ no probe (zero)       │
             │                        └────────────────────────┤
             │                                                 ▼
             │      ┌──────────────────────┐          ┌───────────────┐
             │      │  SUMMARY / FINISH    │◀─────────│   TEACHING    │
             │      └──────────────────────┘  last    │  (play beats) │
             │               ▲                step    └───┬───────┬────┘
             │               │                         │       ▲
             │       ┌───────┴───────┐    correct     │       │ resume
             │       │  CHECK        │───────────────▶│       │
             │       │  (answer)     │                ▼       │
             │       └───────┬───────┘        ┌───────────────┴──┐
             │               │ wrong          │  REPAIR (≤2 tries)│─┐
             │               ▼                └───────┬───────────┘ │
             │      ┌────────────────────┐            │ re-teach wrong │
             │      │  question / chip   │            └────────────────┘
             └──────│  (interrupt anywhere)│──▶ ANSWERING ──▶ back to previous state
```

- **`TEACHING`** consumes beats from the current round; when the last beat of a step is played, move to `CHECK` (the check card is already in the thread; its answer is hidden until the student opens it — LearnHarness's collapsed-check rule).
- **`CHECK`** grading is local: MCQ compare `answer_index`; NAT parse + tolerance. Record attempt in learner overlay. Wrong → `REPAIR` (model receives the chosen option + hint). After 2 failed repairs → show a worked explanation, move on (never loop forever).
- **`interrupt`** can start from any state except while a check is open? Actually allowed; if an open check exists, the side answer must not reveal its answer. After answer, return to the exact state/beat.
- **`replan`** if the student says “I already know X” or answers probe differently: recompute `Need` and continue (don't restart the whole lesson; keep the board, maybe `clear` if plan restart is requested).

### 7.3 Probe (Measure) — small and optional

- On first session per topic: show **up to 3 quick items** built from the topic's prerequisite terms + its lesson `quickCheck`/PYQ (MCQ only, answer keys from stored data — not LLM-invented).
- Also show the prereq term chips: “Select any you already know” (self-report). A term counts as held if it is selected **and** its probe item (if any) was answered correctly.
- Buttons: **“I'm starting from zero”** (skip probe; explore all), **“Test me”** (probe), later `“I already know this — challenge me”` (start at the last step + a PYQ challenge).
- Held steps: any step whose check was previously passed in this browser's learner overlay for this topic.
- Probe is a gate for *efficiency*, not a test: it never blocks entry.

### 7.4 Planning — `Need(goal)` computation (the only planner needed for v1)

Because our lessons are chains (prereq terms → step 1 → … → step k) and prerequisites are AND-requirements, planning is **exact**:

```
Need(v):
  if v ∈ Held: return ∅
  return {v} ∪ ⋃_{u ∈ parents(v)} Need(u)      # evaluate on the DAG in reverse topological order
```

- `goal` = last step of the lesson (or the step the learner clicked “ask about”).
- Order = topological (terms → step 1 → step 2 → …). Prereq terms first in their stored order, then steps.
- If `Held` includes step i, earlier steps are pruned through `Need` (they are prerequisites of i? No: our `Need(step i)` includes only parents = previous step; but a learner who passed step i's check likely knows earlier — probe/held semantics: a passed check marks the step held. Then Need(goal) will include steps > i only, since parens of later steps are earlier steps; but then it would include step i+1's parent step i which is held → stops.)
- The planner is a **pure function** → unit-testable.
- The model is *given* the result and cannot choose to skip an unheld node. It can only phrase/present.

### 7.5 One check per reasoning step — how we define “step” on the board

- A **reasoning step** = one learnable proposition (from `lesson.steps`). It may be presented with 1–3 **beats** of drawing.
- Exactly one check is attached to the **last beat** of that step.
- The number of steps is the lesson's own 4–8 (avg 5.3) — so 4–8 checks per full lesson, not one per beat (which would be 10–16 and interrupt flow).
- Checks are generated by the model **at plan time** but must be consistent with the lesson: (a) prefer a real PYQ or the lesson `quickCheck`; (b) MCQ 4 options, unique, one answer; (c) the correct answer + explanation must be stated; (d) avoid options like “all of the above”. (Same QA rules that we applied to the 200 lesson quick checks — reuse that validator.)

---

## 8. Mathematical guarantees & proofs

> Each proof states its assumptions. “Proved” things are about our *algorithm or data*; “measured” things are from the cited benchmark, not universal laws. None of this proves learning gains.

### Proof 1 — the prerequisite closure is the unique minimum lesson content

**Model.** A DAG `G=(V,E)`: edge `u→v` means “u is an AND-prerequisite of v”. `H ⊆ V` = propositions the learner demonstrably holds; goal `g∈V\H`. `Need(v)` as in §7.4. Assume a valid lesson may teach at most one new proposition per reasoning step and may not assume anything outside `H` or already taught.

**Claim.** Any valid lesson that teaches `g` teaches every proposition in `Need(g)`. Conversely, `Need(g)` in topological order is a valid lesson. Therefore the minimum number of reasoning steps from `H` to `g` is exactly `|Need(g)|`, and the minimum lesson content is unique.

**Proof (necessity).** Induction on distance to `g`. `g∉H` so it must be taught. Suppose every node of `Need(g)` at distance < d from `g` is taught; take `v∈Need(g)` at distance d, and let `c` be its child on a path to `g`. Then `c∈Need(g)` at distance d−1, so `c` is taught. To teach `c`, every parent of `c` must be held or taught before `c`; `v` is a parent; if `v∉H`, then `v∈Need(g)` and must be taught. (If `v∈H`, then `Need(v)=∅` and `v∉Need(g)` — contradiction.) Hence all `Need(g)` are taught: `|steps| ≥ |Need(g)|`.

**Proof (sufficiency & optimality).** Topologically sort `Need(g)` (DAG). Teach each node once, in order: by construction every parent is either in `H` or already taught. One new proposition per step and one step per proposition → `|Need(g)|` steps. So the lower bound is achieved and is optimal.

**Corollary (our corpus).** From zero, `Need(g)` = the topic's prerequisite terms + its step chain. On average `985/200 + 1056/200 = 10.2` nodes (5.3 steps + 4.9 prereq terms). If a probe marks 3 of 5 prereq terms held, the lesson shrinks by 3 nodes. No honest lesson can do fewer.
**When it breaks.** OR-prerequisites (alternative explanations) make the problem a directed Steiner-tree / set-cover problem (NP-hard); we do not put OR edges in the planner in v1. False-positive "held" from a bad probe prunes a necessary node — so probe accuracy is the ceiling on plan minimality (this is why probe is short & checked, with a "start from zero" escape).

### Proof 2 — checking after each step bounds compounded failure

**Model.** A chain of `d` reasoning steps. Each step, after a first exposure, is genuinely held with probability `q=1−p` independently. A failed step that is not detected cannot be repaired and therefore the goal is not held (assume all steps needed — Proof 1).

- **No checks** until the end: `P(goal held) = q^d`. For `p=0.20, d=6`: `0.8^6 = 0.262` → **74% of attempts would fail**.
- **Ideal check after each step** (detects failure with probability 1, repair succeeds): every failure is caught at its own step, the lesson continues only after repair; expected number of repairs = `d·p` (linear). For the same numbers: `1.2` repairs expected.
- **Imperfect checks** (sensitivity `s`, false-pass `f`): after a check the step remains unmastered with probability `ε = (1−q)(1−s) + q·f`; `P(goal) = (1−ε)^d` at best. So check quality matters: an MCQ that a guesser can pass at rate `g` has `f ≥ g` for a non-mastered learner — e.g. 4 options → a pure guesser gets `f≈0.25`; asking a **second, differently-phrased variant** when a check is passed quickly/unsurely lowers `f` to `g₁·g₂ = 0.0625` **if** two independent 4-option guesses (optional in Phase 5).
- **Cost trade-off:** a check costs `c_c` (a few seconds); a late failed subtree costs `T` re-teaching steps. Checking is worth it when `p·T > c_c`; for any multi-step lesson with `T ≥ 1` and `p` non-trivial this holds easily.

*This is a model, not an empirical estimate: `p` is unknown per learner; the conclusion is qualitative — **don't build on unchecked steps**, exactly LearnHarness's locked rule.*

### Proof 3 — where board failures come from (measured, not assumed)

Let a board attempt pass iff **Facts correct ∧ Drawing matches facts ∧ Layout acceptable**. In the whiteboard-ai-tutor blind review: `n=64` boards, `20` failed (31.25%), and **12 of the 20 failures were drawing faults** (6 reversed a direction, 6 misplaced a point ~80 px). So in that sample:

- `P(fail) = 20/64 = 31.25%`; `P(fail due to drawing) = 12/64 = 18.75%`; `P(drawing fault | fail) = 12/20 = 60%`.
- **Counterfactual:** if semantic widget/linter removes those 12 and nothing else changes → `56/64 = 87.5%` pass (remaining `8/64 = 12.5%` are factual/other). Conversely, even perfect facts + perfect layout leave up to ~12.5% residual failure on that sample.
- **Conclusion:** the biggest single lever is *rendering geometry deterministically*; the second is *grounding & checks*. Hence: semantic ops first, linter, and a factual rubric in evaluation. This arithmetic assumes the published sample is representative; it is small (n=64, AI-reviewed) — treat as a prior for design, verify on our own boards.

### Proof 4 — validation + retry: how often can a beat survive?

Let a raw model-generated beat pass schema + semantic validation with probability `q`; up to `k` attempts with error feedback; assume attempts independent (optimistic — in practice errors correlate, so measure `q`). Then:

`P(beat invalid after k attempts) = (1−q)^k`, and for a lesson of `b=12` beats:
`P(all beats valid) = [1 − (1−q)^k]^b`.

| raw validity q | k=1 | k=2 | k=3 |
|---:|---:|---:|---:|
| 0.70 | 1.4% | 32.2% | 72.0% |
| 0.80 | 6.9% | 61.3% | 90.8% |
| 0.85 | 14.2% | 76.1% | **96.0%** |
| 0.90 | 28.2% | 88.6% | **98.8%** |
| 0.95 | 54.0% | 97.0% | 99.9% |

**Design consequence:** we need a model whose raw validity `q ≥ ~0.90` and **k=3** (or a schema-constrained output mode) — a single attempt at q=0.8 gives only a 6.9% chance the whole 12-beat lesson is valid. Additionally: the linter repairs geometry, and any beat that still fails is skipped rather than shown; a demo fallback covers total failure. **Measure q in the Phase 3 pilot and report it.**

### Proof 5 — the latency budget forces per-beat streaming

`T_first = TTFT + N_first / R_out + T_render`. Target **T_first ≤ 3.5 s** (median), p90 ≤ 8 s.

- Per-beat streaming, first beat `N_first ≈ 120–200` tokens, TTFT ≈ 0.4–1.2 s, `R_out ≈ 150–300` tok/s → `0.4 + 0.6…1.3 + 0.15 ≈ 1.1–2.7 s` → **passes**.
- Waiting for the full lesson (~1,500 tokens) before drawing: `0.8 + 1500/150 = 10.8 s` → **fails**. So streaming beats is an architectural requirement, not polish.
- Published medians (11 models): 2.2–11.7 s for first step; fastest 2.2–2.4 s. Our target is ambitious but in line with the fastest models; fall back to the **cached script** (latency ≈ 0) if the first beat hasn't arrived in 8 s.
- Corollary: the first beat must be **small** (1 simple write/title) so `N_first` is small; planning text should come as a beat of its own (`write` title) not as hidden reasoning. Keep reasoning effort low for first rounds.

### Proof 6 — cost per lesson & the hard cap

`Cost = Σ_calls (I·p_in + O·p_out)/10^6` (plus optional TTS).

- Typical lesson: 4 calls × 3.5k input + 2.5k total output: at illustrative $0.15/M in, $0.60/M out → `4·3500·0.15/1e6 + 2500·0.6/1e6 = $0.0021 + $0.0015 = $0.0036` per lesson (≈ $0.7 for all 200). Published benchmark: $0.001–$0.031 per lesson across 11 models — consistent.
- Even with 2 repairs: ≈ $0.005. **Hard cap:** `maxCalls=8`, `maxOutputTokens=20,000` per session → worst case with the same rates `≈ 8·4500·0.15/1e6 + 20000·0.6/1e6 = $0.0054 + $0.012 = $0.0174` per lesson; reject further calls (`error: budget`) — the student keeps the static lesson + demo script. Cache prebuilt scripts → 0 LLM cost for the default playback.

### Proof 7 — how many boards must the blind review score?

Let the true pass rate be `p`. To test `H0: p ≤ 0.80` against `H1: p = 0.90`, one-sided α = 0.05, power ≥ 0.80 — exact binomial gives **n = 90 boards** with acceptance `x ≥ 79` (α = 0.038, power = 0.814 at p=0.90; for n=83: 0.041 / 0.795; n=100: α=.047, power .876). We will review **≥ 90 boards** (e.g. 30 topics × 3 scenarios) for the go/no-go gate.
At n=60 with 54 pass (90%), the 95% Wilson CI is **79.9%–95.3%** — a single run of 60 cannot claim “≥ 90%” with certainty; report the CI. (For reference, the published 64-board benchmark's 44/64 = 68.75% pass has a wide interval — don't over-rank models from tiny n.)

### Proof 8 (sanity) — exact conservation in the forecasts still holds

New feature must not disturb the existing guarantees: 1,690 labelled questions, forecast 65.0 Q/100 marks sums; 26/26 tests must keep passing. Any new data file gets a vitest assertion; any change to existing files is checked by `git diff` + the old tests.

---

## 9. Audio & voice (speak + listen)

The request: “explain with text and audio too … when I ask a question it understands”. Audio is **two** problems — output (TTS) and input (STT).

### 9.1 Text-to-speech (AI speaks)

**Phase 4a — browser SpeechSynthesis (default; free, no key):**
- `SpeechQueue` over `window.speechSynthesis`; one utterance per beat's `say`; choose a voice from `getVoices()` preferring `en-IN` → `en-GB` → `en-US`, fallback any English; `rate 0.95–1.05`; `volume` from settings; `lang` set on utterance.
- **Pacing:** start TTS when the beat's first stroke appears; next beat starts on `utterance.onend` (or 15 s safety timeout); `speechSynthesis.cancel()` on Pause/Mute/Back/End/mic-press. Do not queue the whole lesson ahead of the student.
- **Autoplay policy:** audio only starts after a user gesture. The “Start class” button is that gesture; a clear “Start without sound” path is always offered; a global Mute toggle is persisted (`localStorage`).
- **Voice availability:** browsers differ wildly (Windows voices vs Chrome cloud voices). Show a voice picker in settings with a 5-second test button; if `getVoices()` is empty → text-only fallback, no error.
- **`say` is written for speech:** no markdown, no LaTeX commands, no symbols → words: the prompt tells the model to write narration the way a teacher speaks (e.g. “log base two of eight is three”, not “log₂ 8 = 3”); formulas live on the board as KaTeX.
- **Barge-in:** pressing/holding the mic or sending a typed message **immediately cancels TTS** and pauses the animation. After the answer, the student chooses “Continue” (or it resumes automatically with audio on the next beat).
- Captions always: the say text appears in the chat thread + a visible subtitle strip over the board (`aria-live="polite"`).

**Phase 4b (optional upgrade) — premium TTS server route:**
- `POST /api/tutor/tts` `{text, voice}` → audio; provider key in Vercel env only; cache by `sha256(voice|text)` so repeated playbacks cost 0; max chars per utterance.
- Evaluate naturalness vs cost; **never a blocker**: if the key is missing, use browser TTS.
- Stats: `TTS_cost = Σ chars/1e6 × price_per_M` per lesson (~600–800 words ≈ 4–5k chars); compare before enabling. (We saw Groq list Orpheus TTS models on the account; **probe before relying**; ElevenLabs / OpenAI / Gemini / Azure are alternatives. Browser TTS stays the zero-dependency default.)

### 9.2 Speech-to-text (student talks to the AI)

- **Hold-to-talk button** (`pointerdown` → listen, `pointerup` → stop). States: idle → listening → transcribing → editable transcript → Send. A waveform/level indicator shows recording; a 60 s cap; cancel on swipe away.
- **Path A (Chromium/Edge):** `window.SpeechRecognition || webkitSpeechRecognition` with `lang='en-IN'`, `interimResults=true` → live partial transcript in the composer; user can edit before Send. (Browser-dependent; may require network.)
- **Path B (fallback/cross-browser):** `MediaRecorder` (`audio/webm;codecs=opus`) → `POST /api/tutor/stt` (multipart ≤ 25 MB, ≤ 60 s) → **Groq `whisper-large-v3`** (we confirmed this model exists on the account; OpenAI-compatible `audio/transcriptions` endpoint) → `{text, durationMs}`. Key server-side. No audio stored. If both fail → “Couldn't hear that — type it instead”.
- **What the student can say:** any question about the current board, “go slower”, “explain again”, “give an example”, “what is a stack?”, “next”, “quiz me”. The transcript is treated as normal user text.
- **Privacy:** mic permission is requested only on the first press; audio is not logged; recordings are not persisted (only transcript text).
- **No mic?** text field is always present and equal; no feature is audio-only.

### 9.3 Audio design rules (from Game-Anything `ga-audio` where relevant)

- One AudioContext for games/widgets; resume on trusted gesture; *ramp* gain; limit voices; stop on unmount.
- **Never make essential information sound-only**: every cue has a visual equivalent (captions, colour + label).
- Mute must be one tap and remembered. No autoplay loops.
- For future languages (Hindi/Hinglish): pass `recognition.lang` / TTS language; keep English first; text always fallback.

---

## 10. Game-Anything layer: "Play" challenges

The request: add the **Game-Anything concepts** too. Not a port of their 459 MB engine — we take the **knowledge-to-game contract** and the **verification method**, and build a handful of *genuinely educational* playable challenges that reuse our labs.

### 10.1 The contract every challenge must satisfy (`learning/out/game_contracts/<topic>.json`)

Borrowed from Game-Anything `design/knowledge.json` + `requirements.json` + `env-card.md`:

```jsonc
{
  "topicId": "mt_…",                       // e.g. Cache Block Size…
  "goal": "Pick the block size and read the resulting tag/index/offset bits correctly.",
  "rules": [
    {
      "id": "K1", "kind": "skill",
      "statement": "For a fixed number of sets, doubling block size adds one offset bit and removes one tag bit.",
      "boundary": "12-bit address, 3 index bits fixed; cache capacity changes with block size",
      "misconception": "A bigger block always leaves the same tag bits.",
      "dependsOn": [],
      "mechanic": "The player picks block size; the bit-field bar splits automatically; a scripted access must resolve to the right set/byte to score.",
      "verification": "R1: 12-bit address, 8 sets -> block 4: tag 7, index 3, offset 2; block 8: tag 6, index 3, offset 3. Informed policy passes both; ablated policy applying the misconception picks tag 8 and fails R1."
    }
  ],
  "requirements": [ {"id":"R1","check":"tag bits for both settings","expected":"…"}, … ],
  "ablatedPolicy": "uses only the misconception; must fail at least one requirement",
  "informedPolicy": "uses the true rules; must pass all",
  "randomPolicy": "baseline; must score clearly below informed"
}
```

**Three properties we verify (this is the Game-Anything lesson):**
1. **Reachability / no soft-lock:** at least one path to win exists (BFS/DFS over the deterministic state space, or constructive policy).
2. **Discrimination:** `score(informed) = max`; `score(ablated) < threshold`; `score(random) < score(informed)` — otherwise the “lesson” is decoration.
3. **No memorisation:** requirements test at least two different situations / a *relation* (ga-game-design: “change the relationship; if the old tactic still wins, change the rule”), not a fixed answer.

### 10.2 Examples (start with 5, reusing labs)

| Challenge | Reuses | What the player does | Core misconception it punishes |
|---|---|---|---|
| **Recursion Stack** | RecursionLab trace | predict what `fact(4)` returns / how many frames, step by step | “the call happens after the return”, “base case unnecessary” |
| **Pipeline Garage** | PipelineLab | choose K/stages/config to hit a target speedup; watch CPI | “speedup always = number of stages” |
| **Cache Bit-Fitter** | CacheLab | choose block size/sets to satisfy address constraints; access succeeds only if split is right | “block size doesn't change tag bits” |
| **Page Replacer** | PageReplacementLab | choose FIFO/LRU; predict which page is evicted; minimize faults | “FIFO = LRU”; “Belady = LRU” |
| **Graph Explorer** | GraphLab | choose next vertex for BFS/DFS; avoid revisiting; match order | “BFS visits neighbours immediately / DFS is level order” |

- **The loop:** Learn (Tutor Room) → **Play** (challenge) → **Reflect** (the board/chat shows the rule you missed, using your move) → **Improve** (retry; new variant). The tutor can refer to the game: “You lost the Cache challenge because you kept the tag at 8 bits — look at the offset row.”
- **Where it lives:** a `Play` section/tab inside `/tutor/:topicId` (below the lesson), and maybe a “Challenge” button on the lesson page after completion. Each challenge is a self-contained React component (reusing the lab's state reducer). No iframe needed; if we ever embed a standalone HTML game, use sandboxed iframe without `allow-same-origin`.
- **Cost:** 0 LLM at play time (deterministic rules). Authoring 5 challenges ≈ 5–8 dev-days. Not 200 bespoke games.
- **Audio:** only minimal SFX via WebAudio, muted by default? — optional; obey §9.3.
- **How it relates to the 20 labs:** the labs are *exploratory sandboxes*; challenges add a **goal, score, misconception traces, and verification**. Start by upgrading 3 labs (cache, pipeline, recursion) into scored challenges before building new ones.

### 10.3 Why this is the right dose of Game-Anything

- Their full framework is a 459 MB monorepo with Godot/Unity/Unreal pipelines and a Node/Python harness. We do **not** need it to add games; the transferable value is the **knowledge contract + verification protocol**, which is text + tiny deterministic code.
- If we later want AI-generated HTML5 games for a topic, we can call Game-Anything's skills/CLI at authoring time (not shipped), then review the output against our contract and embed only the vetted game.
- Sound-first, rewards for time or streaks are **not** included (Game-Anything's own ga-audio says never attribute sound perception to a screenshot-only player; we keep parity).

---

## 11. Robustness, safety, privacy

### 11.1 Failure-mode → fallback table

| Failure | What the student sees | Recovery |
|---|---|---|
| No API key / offline / Vercel function down | **“Demo lesson”** replays `demo_recursion.json` through the same board renderer; link back to static lesson | automatic; banner “AI unavailable — showing a recorded lesson” |
| Model timeout (30 s) / 5xx | “The teacher is slow — retrying once…” | 1 retry; then skip to cached script or static lesson |
| Invalid JSON / schema fail | (silent; retries) | up to 2 repair calls; skip invalid beat; fallback |
| Model returns a check with bad answer index | that check is omitted; teaching continues | step flagged “unverified” in logs |
| Rate limit / per-session budget hit | “Lesson paused — continue later”; offers static lesson + demo | rate limiter returns `retryAfterMs`; UI shows countdown |
| TTS unavailable / voices empty | captions only; no error popup | settings note |
| Mic unavailable / permission denied | text input remains; “type instead” hint | no permission prompt loop |
| Storage full / corrupted | keep in memory; warn once; state resets safely | `normalize` + backup key (same pattern as `learnProgress.ts`) |
| Student pastes a prompt-injection / weird text | ignored as a role change; answered as a question or politely declined | system prompt; no tools; text treated as data |
| Student asks for a direct answer to the open check | clarifies wording/defines terms; **does not** give the answer | side-chat rule + prompt |
| Board op tries to escape bounds / NaN / huge text | linter clamps/drops; never crashes | deterministic repairs |
| Very large text / long lesson | truncates context, drops oldest history first | context budget code |

### 11.2 Security & privacy

- **Keys:** only in server env (`GROQ_API_KEY` or `TUTOR_API_KEY`; never `VITE_*`, never committed; `.env` is git-ignored). Client never calls a provider directly.
- **Input sanitisation:** board ops are whitelisted objects rendered by React (no `dangerouslySetInnerHTML` except KaTeX's own escaped output); Markdown in chat via our safe renderer (escape HTML, no raw HTML); `path.d` is validated to a small grammar; no remote images/URLs in ops.
- **No tools with side effects** for the model — it only returns text/ops. No shell, no fetch, no file access, no DB writes.
- **Data:** the request contains only the topic's public lesson content, the student's message/board summary and a short history. No names/emails; no audio kept; board state in `localStorage` (the student can **Clear all tutor data** in settings). No server database in v1.
- **Rate limit:** token bucket per IP/session (e.g. capacity 12, refill 6/min → burst 12, sustained 6/min); a per-session hard budget (calls ≤ 8, output tokens ≤ 20k); all counters server-side; HTTP 429 with `Retry-After`.
- **Content moderation:** student inputs are GATE-study text; no need for a separate moderation call; prompt instructs to refuse abuse/off-topic in one line.
- **Licences:** LearnHarness AGPL-3.0 → **prompt fragments + the methodology doc are copied/adapted with attribution** (`focus-flow/src/features/tutor/prompts/NOTICE.md` + `LICENSE-AGPL-3.0.txt`); no LearnHarness application code copied. Game-Anything MIT / whiteboard-ai-tutor MIT / Graphify Apache-2.0 → permitted; we still independently implement. Any copied snippet gets a NOTICE line. (Our repo already has a licence; check before adding third-party code.) **Open obligation:** the prompts directory is an AGPL-3.0 derivative — if the site must stay non-AGPL, rewrite those fragments in our own words before distribution.

### 11.3 Limits & cost controls (server)

- `maxCallsPerSession = 8`, `maxOutputTokens = 20,000`, `maxInputTokens = 6,000` per call; context builder trims; `maxBeatsPerRound = 6`, `maxSteps = 8`.
- On reaching a limit: stop gracefully with what exists; never error out mid-sentence.
- Logging: anonymised counters (`latency_ms`, `tokens_in/out`, `issue_count`, `repair_count`, `model`) — no student text in logs by default.
- Kill switch: env `TUTOR_ENABLED=false` → the button shows demo only.

---

## 12. Implementation phases, files, and gates

Estimates are **focused dev-days** (one agent working; can parallelize P1/P2). The plan is deliberately split so each phase is shippable and testable alone.

| Phase | Scope | Key files | Exit gate | Est. |
|---|---|---|---|---:|
| **P0 — Freeze protocol & groundwork** — ✅ **done** | protocol v1 spec + zod schemas (19 ops); error text; LearnHarness prompt library ported; decisions; Graphify graph; skills copied | `protocol.ts`; `board/{text,lint,state}.ts`; `prompts/*`; `.claude/`; `graphify-out/` | protocol/lint/prompt tests pass (64 total at P2) | 0.5–1 d *(done)* |
| **P1 — Curriculum KG + planner** — ✅ **done** | deterministic graph from lessons; `Need()` closure; vitest | `learning/build_curriculum_graph.py` → `src/data/tutor/curriculum_graph.json`; `features/tutor/graph.ts` | 4,311 nodes / 5,848 edges; closure == brute force on random DAGs | 1–2 d *(done)* |
| **P2 — Board engine + offline demo** — ✅ **done (offline demo)** | ops/layout/linter/renderer/animation; scripted Recursion demo; `/tutor/:id` shell; state machine without API | `board/BoardStage.tsx`, `TutorRoom.tsx`, `demo_recursion.json` | Recursion demo plays 6 beats / 5 steps / 5 checks; linter + room-render tests pass; reduced-motion; mobile CSS | 3–5 d *(done)* |
| **P3 — Live tutor API** — ✅ **done** | `/api/tutor/turn` + `/api/tutor/health`; compact/full prompt profiles; context pack from graph + lesson packs; NDJSON streaming; validation/repair; budgets; 5 pilot scripts; live Q&A UI; live teach fallback; 20-board pilot eval | `api/tutor/*`, `api/_lib/*`; `src/features/tutor/{client,scripts}.ts`; `scripts/*`; `TUTOR_P3.md`; `vercel.json` | **eval: 19/20 schema-first-try (95%), teach 5/5 complete, first-beat p50 875 ms / p90 1,131 ms; no-key demos OK** | 3–5 d *(done)* |
| **P4 — Audio & barge-in** | TTS queue/sync/mute; STT (browser + `/api/tutor/stt` Groq Whisper); captions; audio settings | `useSpeech.ts`, `api/tutor/stt.ts`, settings | mic→transcript→answer; TTS cancels on interrupt; muted path; captions/aria-live | 2–3 d |
| **P5 — Adaptive probe & learner flow** | probe answers gate `Need`; repair loop; summary; persist; knowledge map (optional) | `probeBank.ts`, `persistence.ts`, `KnowledgeMap.tsx` | probe ends at all steps, never blocks; wrong check triggers repair; state restore | 2–4 d |
| **P6 — Game layer** | 5 challenge contracts + informative/ablated verification; Play tab; reflect via tutor | `games/*`, `game_contracts/*`, eval script | informed wins / ablated loses on all 5; no memorisation; no soft-lock | 5–8 d |
| **P7 — Scale, evaluate, harden** | cached scripts Top 40→200; blind review 90 boards; a11y/perf/security; docs; Vercel deploy | scripts, report, docs | §13 gates + §14 review all pass | 3–5 d |

**Pilot topics (P3):** #1 Recursion (hero demo; call-stack board), #3 Pipeline Speedup, #4 Cache Block Size/Tag-Index-Offset, #20 Conditional Probability, #24 DFS. All have a matching lab; they cover 4 subjects and both easy & hard boards.

**Prebuilt whiteboard scripts (cache):**
- Start with the 5 pilots, then **Top 40** (Tier 1), then all 200.
- Generated with the same `/api/tutor/turn` prompt in an offline batch (`learning/generate_board_scripts.py`), validated by the linter and a factual spot-check; stored as `focus-flow/src/data/tutor/scripts/<topicId>.json` (or server static import), loaded lazily per topic.
- A cached script is the **default “Teach me” path** (0 latency, $0); the **live AI is used for questions, interruptions, “simpler/example/quiz”, and regenerating when the learner's probe changes the plan**.
- Cost estimate to pre-generate Top 40 at ~$0.005–$0.03/lesson: **≈ $0.20–$1.2** (use real prices); review time dominates.
- Pre-generation makes the feature robust **and** makes evaluation deterministic (same script for everyone).

**Rollout order:** P0 → P1 → P2 (offline demo, shareable) → P3 (live on pilot) → P4 (audio) → P5 → P6 → P7. Each phase ends with `npx tsc --noEmit`, `npx vitest run`, `npm run build`, and (after P3) a real Vercel preview check of `/learn`, `/tutor/<id>`, `/api/tutor/*`.

**What is next (P0–P3 are done — see §0.2):** **P4 audio & barge-in** (TTS/STT/captions), then P5 probe/repair/persistence/side-chat/widgets, P6 games, P7 scale + blind review.

---

## 13. Acceptance gates (release criteria)

A phase is **done** only when every gate passes and the evidence is recorded.

| # | Gate | Threshold / check |
|---|---|---|
| G1 | Existing product intact | 1,690 Q labels unchanged; 26/26 pre-existing vitest (64 total at P2); `tsc --noEmit` 0 errors; `npm run build` OK; `/learn`, `/learn/:id` still 200 after SPA rewrite; forecast conservation unchanged |
| G2 | Protocol validity | json/zod: ≥ **99%** of displayed beats valid after ≤ 2 repairs; **0** invalid beats ever shown; unknown op / invalid path rejected. **P3 pilot: 20/20 boards complete & valid; 19/20 schema-first-try (95%); invalid beats are rejected/held by construction + tests** |
| G3 | Linter | 100% of beats pass linter after auto-repair; a planted-bad-op suite (out of bounds, overlap, overflowing text, missing id, dangling arrow) is caught (unit test); issue counters logged |
| G4 | First-stroke latency | cached script: < 300 ms; live model: **p50 ≤ 3.5 s, p90 ≤ 8 s** from send to first beat rendered (measured over ≥ 30 turns, same machine, one region; report both). **P3 pilot: first beat p50 875 ms / p90 1,131 ms (n=15); first reply p50 573 ms / p90 1,014 ms (n=20). ≥30-turn measurement still open.** |
| G5 | Lesson cost | ≤ **$0.03 / live lesson** average; hard cap ≤ 8 calls / 20k output tokens per session; cached-script path = $0. **P3 pilot: tokens measured — 72,857 in / 12,017 out over 20 boards (teach avg 3,477 in / 1,508 out); dollar cost pending current price sheet; caps best-effort in memory.** |
| G6 | Blind review quality | **≥ 90%** of ≥ 90 rendered boards pass `factually correct ∧ board matches explanation ∧ layout ≥ 1/2`; factual errors ≤ 5%; interruption must answer the student's question in ≥ 90%; Wilson 95% CI reported. **P3: not run — only the 20-board automated pilot + my review of the 4 generated scripts + fact spot-check tests; blind review remains P7.** |
| G7 | Grounding / no-spoiler | on the 10 golden trap questions (open check / PYQ), the interrupt answer never reveals the answer; off-scope answer says “outside @200” |
| G8 | Audio & barge-in | TTS starts ≤ 500 ms after beat render (when on); mic press within one beat cancels TTS+animation; muted path is silent; captions always visible; mic failure falls back to text |
| G9 | Mobile & a11y | 375×667 & 390×844 usable (no horizontal scroll; all taps ≥ 44 px); keyboard-only completes a whole lesson; axe critical=0; reduced-motion path has 0 animation; contrast ≥ 4.5:1 |
| G10 | Resilience | with API key removed / endpoint 500 / malformed stream / rate-limit: demo script plays or clear error, never blank screen; localStorage cleared → works; corrupt store → safe |
| G11 | Data & graph | curriculum graph counts exactly (200 microtopics, 1,056 steps, …); `Need()` == brute force on 100 random DAGs; no orphan nodes; provenance on every node |
| G12 | Games (P6) | for each of 5: informed policy passes 100% requirements, ablated fails ≥1, random < informed; BFS reachability no soft-lock; no fixed-answer memorisation (≥2 variants) |
| G13 | Performance budget | no growth of the eager entry chunk by > 10 KB gz; `/tutor` route lazy; board render < 16 ms/frame on target; cached script JSON ≤ 60 KB/topic |

---

## 14. Evaluation & statistical protocol

### 14.1 What we measure

**A. Automatic (every run → `eval/results.jsonl`)**
- parse ok; schema valid first try; repairs count; linter issues per beat; beats shown; step count; check count.
- latencies: TTFT, first-beat p50/p90, total lesson; TTS start lag.
- tokens in/out and cost per phase; number of model calls.
- errors: kinds, rate; fallbacks triggered.

**B. Blind board review (the human-meaningful one)**
- Sample: ≥ **90 boards** = **30 topics** stratified across the 12 subjects × **3 scenarios**: (i) “Teach me <topic>” from zero, (ii) interruption mid-lesson (“why …?”), (iii) “Quiz me”.
- IDs anonymised (renumber, no model names); rendered final board + narration text; independent reviewer (vision-capable model, not the teaching model) scores with a fixed rubric; **human spot-check 15 boards**; report agreement rate.
- Rubric per board: `factual` (0/1), `board matches say` (0/1), `layout` (0–2), `interruption answered` (0/1 where applicable), `spoiler?` (must be no), `notes`.
- Pass = factual ∧ board-match ∧ layout ≥ 1.

**C. Optional learning-gain study (later, separate from release)**
- Randomized: whiteboard lesson vs static lesson, pre-test (5 items) → lesson → post-test (5 new items) → delayed post-test after 2 days. Report normalized gain `g = (post−pre)/(1−pre)`, n≈30 per arm gives a pilot signal only; no claims from 10 users. Not a release gate.

### 14.2 Why these sample sizes (math)

- **Gate G6:** exact one-sided binomial test of `H0: p ≤ 0.80` vs `H1: p = 0.90`: at n=90 accept if x ≥ 79 → α = 0.038, power = 0.814. (n=83 gives 0.041 / 0.795; n=100 gives 0.047 / 0.876.) So **90 reviewed boards** is the smallest round number with both errors ≤ 0.20. For n=60 with 54/60, 95% Wilson CI = **[79.9%, 95.3%]** — report the interval; do not say “we proved 90%”.
- **Comparing two models** (e.g. gpt-oss-120b vs qwen3.8): paired per board (same topics), use exact McNemar on discordant pairs; with 30 topics we can detect only large differences (≥ 4–5 boards) — treat ties as ties, choose the cheaper/faster if equal.
- **Pilot Gate (P3):** 20 generated boards (5 topics × 4 requests) for smoke: require ≥ 85% schema first-try; if lower, change the model prompt/schema before continuing.
- **Performance:** measure ≥ 30 turns; report p50/p90/max; discard first 2 warm-ups; note provider/region.
- **Cost:** report average and p90 per lesson from logged tokens × current price sheet; never estimate from memory.

### 14.3 Data files to keep
- `eval/tutor_results.jsonl` — every run's metrics (no raw student text unless synthetic).
- `eval/blind_review.csv` — board id, rubric scores, notes, model mapping (opened only after scoring).
- `eval/report.md` — the gate scorecard.

---

## 15. Risks, non-goals, and what we will not do

| Risk | L / I | Mitigation |
|---|---|---|
| Drawing wrong while text is right (observed as 60% of failures in the public benchmark) | High / High | semantic ops first, linter, snap arrows, KaTeX parse, blind-review gate; fall back to smaller/simpler figures |
| Latency feels slow (first stroke) | Medium / High | per-beat NDJSON streaming; small first beat; prebuilt scripts for default playback; 8 s fallback to cache |
| Model says something wrong | Medium / High | grounding in lesson+PYQs; computed checks; explicit “I'm not sure”; blind factual gate ≤5% errors; tap-to-report |
| Cost creep / quota | Medium / Medium | caches, `maxCalls`, token caps, per-IP bucket, measure cost per lesson; cheap model default |
| Keys leak | Low / High | server env only, never in bundle, never logged; rotate; no client provider calls |
| Audio quality varies by browser / autoplay restrictions | High / Medium | captions always, start-after-gesture, voice picker/test, optional server TTS later, mute persisted |
| Mic STT inconsistent | Medium / Medium | browser recognition + Whisper server fallback; editable transcript; text always available |
| Too many checks annoy the learner | Medium / Medium | checks only after reasoning steps (4–8), a `Skip checks` setting; look at UX in pilot |
| Feature ballooning into a second app | Medium / High | strict scope of this doc; lazy route; phases with gates; no extra dependencies unless justified |
| Student gets passive / just watches | Medium / Medium | checks + `predict` step optional; “try it before reveal”; end with a PYQ |
| Licences / copying | Low / Medium | AGPL prompts/methodology copied with notice + licence; no LearnHarness app code; rewrite prompts if a non-AGPL site is required; attribution for MIT/Apache references |
| Regression of existing site | Low / High | G1: old tests + build + preview routes; no changes to existing data; new route lazy |
| Graph becomes stale / wrong | Medium / Low | deterministic rebuild + hash; tests assert counts; `INFERRED` edges excluded from planner |
| Prompt injection / harmful output | Low / Medium | model has no tools; ops whitelist; text-only; system prompt; rate limit |

**Non-goals (v1):**
- No video generation / no animated manim / no 3D WebGL whiteboard (2D SVG only; the existing 3D ConceptBoard stays as the static overview).
- No replacement of the 200 static lessons; the Tutor Room is an addition.
- No 200 bespoke games; 5 verified challenge templates first.
- No “AI career coach”, general chatbot, or homework answers outside GATE CS 2027 @200.
- No ability scores / rankings / leaderboards (LearnHarness: graph stores propositions, not ratings).
- No mobile native app; no offline *AI* (offline = scripted demo).
- No auto-publishing of generated lesson content to Q.json/taxonomy.

---

## 16. Decisions I need from you (recommended defaults in **bold**)

1. **Audio from day 1?** → **Yes: browser TTS + optional mic (free, no key)**; premium voice later if it feels robotic.
2. **Which model provider should the live tutor start on?** → **your existing Groq keys (gpt-oss-120b), model chosen by the Phase-3 pilot**. To go live on Vercel you'll add one env var server-side (e.g. `GROQ_API_KEY`) — **not** a client-side variable.
3. **First pilot topics** → **#1 Recursion, #3 Pipeline, #4 Cache, #20 Conditional Probability, #24 DFS** (5 topics, 4 subjects, all have labs). Could add #2 Logical Puzzles if you want a diagram-heavy one.
4. **Pre-generate whiteboard scripts for all 200 or only on demand?** → **Top 40 first** (cheap, fast, covers Tier 1), then all 200; live AI for questions.
5. **Language** → **English (India) first**; Hinglish/Hindi voice later (needs another STT/TTS language setting).
6. **Game layer depth** → **5 challenges after the tutor works**; not 200.
7. **Auto-start audio?** → **No**: sound begins after the one “Start lesson” tap; a no-sound option sits next to it.

**Status:** P0–P2 are now implemented (protocol + curriculum graph/planner + Recursion offline demo, plus the LearnHarness prompt library) — see **§0.2**. The answers above are still open for **P3–P5**; the recommended defaults are the working assumptions until you change them.

---

## Appendix A — board ops details & a concrete beat example

### A.1 Semantic op examples (model output → renderer output)

```jsonc
// Address split (Cache lesson): renderer computes the three blocks, colours and labels
{"op":"array","id":"addr","x":120,"y":300,"w":1200,"bits":12,
 "fields":[{"name":"tag","bits":7,"colour":"violet"},
           {"name":"index","bits":3,"colour":"amber"},
           {"name":"offset","bits":2,"colour":"green"}]}

// Formula
{"op":"formula","id":"f1","x":120,"y":480,"latex":"\\text{AMAT}=t_{L1}+m_{L1}\\left(t_{L2}+m_{L2}\\cdot t_{mem}\\right)","size":38}

// Tree for recursion: renderer lays out nodes; arrows child→parent or parent→child auto
{"op":"tree","id":"calltree","x":120,"y":380,"w":1100,"h":420,"layout":"binary",
 "nodes":[{"id":"n1","label":"fact(4)"},{"id":"n2","label":"fact(3)"},{"id":"n3","label":"fact(2)"},
          {"id":"n4","label":"fact(1) = 1","value":1},{"id":"n5","label":"24","value":24}],
 "edges":[{"from":"n1","to":"n2"},{"from":"n2","to":"n3"},{"from":"n3","to":"n4"}],
 "highlight":{"nodes":["n4"]}}

// Widget: embed the existing recursion lab (no redraw)
{"op":"widget","id":"lab","kind":"recursion","x":120,"y":360,"w":1000}

// A flow of the pipeline stages
{"op":"flow","id":"pipe","x":120,"y":260,"w":1200,"h":300,"direction":"LR",
 "nodes":[{"id":"if","label":"IF"},{"id":"id","label":"ID"},{"id":"ex","label":"EX"},{"id":"wb","label":"WB"}],
 "edges":[{"from":"if","to":"id"},{"from":"id","to":"ex"},{"from":"ex","to":"wb"}]}
```

### A.2 Full tiny beat (style guide example)

```json
{"v":1,"beat":1,"step":1,"say":"A cache block is the smallest chunk the cache loads from memory. A bigger block means more offset bits.",
 "ops":[
   {"op":"write","id":"title","x":72,"y":56,"size":46,"weight":700,"text":"Cache block size"},
   {"op":"array","id":"addr","x":100,"y":250,"w":1300,"bits":12,"fields":[{"name":"tag","bits":7,"colour":"violet"},{"name":"index","bits":3,"colour":"amber"},{"name":"offset","bits":2,"colour":"green"}]},
   {"op":"write","id":"offsetLbl","x":1120,"y":330,"size":28,"text":"offset = log2(4) = 2 bits"},
   {"op":"numberLine","id":"nl","x":120,"y":520,"w":920,"min":0,"max":16,"ticks":[0,4,8,12,16],"markers":[{"value":4,"label":"4 B","colour":"green"}]}
 ],
 "check":null}
```

### A.3 Linter checklist (unit-tested cases)

- unknown op; missing required field; non-number coordinate; `NaN`/`Infinity`; negative size.
- box outside `[48,W−48]×[48,H−48]`; text width estimate > canvas; font `< 22`.
- two text boxes overlap > 15%; label overlaps its own marker (allowed if intentional? rule: no).
- `erase` an id that does not exist (ignore, log); duplicate op id (rename suffix).
- `path` invalid syntax; `formula` KaTeX parse error (fallback); `widget` kind unknown (drop).
- > 12 ops in a beat; > 30 total objects (prune old low-priority object only if flagged disposable; else reject with message).
- after each auto-repair, re-run until 0 errors; if unfixable → return errors to model.

---

## Appendix B — prompt skeleton (`api/_lib/prompt.ts`)

> Written as fragments (LearnHarness style: prompts are compressed theory; the full docs hold the reasoning).
>
> **P3 implementation note (28 Dec 2026):** the live code lives in `api/_lib/context.ts` + `src/features/tutor/prompts/` (not `api/_lib/prompt.ts`). On large-context providers it composes the full LearnHarness-derived library (`TUTOR_PROMPT_PROFILE=full`); on Groq's 8k-TPM tier it uses `teacher/compact.md`, a compressed version of the same doctrine with the exact protocol. This skeleton is kept as the design record. `simpler`/`example` may also reply chat-only in the implementation (the plan originally allowed that only for interrupt).

**SYSTEM: "GATE whiteboard teacher"**

```
You are a patient GATE CS teacher writing on a live whiteboard for one student.
Use ONLY the topic pack and graph facts supplied by the app; never invent PYQ years,
answer keys, formulas or statistics. If unsure, say so.

TEACHING METHOD
- Begin from what the student holds. Every step takes them from something already held
  to the next fact by ONE motivated move ("how could I have discovered this?").
- One reasoning step at a time. Never build on a step the student has not demonstrated.
- After each reasoning step, attach exactly one check. Teach first, check second.
- Narration is short (1–2 sentences, <= 30 words), spoken, no markdown, no LaTeX.
- The narration must describe exactly what is drawn in the same beat.
- No meta-talk: never "now I will explain...", never label turns "Step 2 of lesson".
- Is the concept dynamic? use a widget op for the matching lab.
- If you show a formula, define each symbol on the board.

BOARD PROTOCOL v1
- Canvas 1600x900 (or 1000x1250 on phones — given in the request). 48 unit margins.
- Emit NDJSON: one complete beat JSON object per line, nothing else.
  {"v":1,"beat":<n>,"step":<k>,"say":"...","ops":[...],"check":null|{...}}
- Max 12 ops per beat; 1 simple idea per beat; ids unique for the whole session.
- Prefer semantic ops (array, formula, tree, graph, flow, table, stack, code, plot,
  numberLine, widget) over raw coordinates. Allowed raw ops: write, line, rect,
  ellipse, path, highlight, erase. Use only op fields from the schema.
- Text: sizes 46–52 title, 30–34 body, 22–26 labels; never below 22.
- Never place text on lines/text; leave space; nothing outside the board.
- To change an earlier drawing, erase/highlight by id. Never redraw what exists.
- SOUND: "say" is read aloud; plain words for math ("log base two of eight is three").

CHECKS
- On the final beat of a step, add a check: kind mcq (4 options, answer_index 0-3,
  short explain) or nat (numeric answer, tolerance). Distractors should be plausible;
  no "all of the above"; do not give the answer in the question.

WHEN THE STUDENT ASKS
- The request's mode tells you: teach | interrupt | quiz | simpler | example.
- Answer the question directly first. Use the board only if it helps.
  For a definition, a chat line may be enough (no ops). For a concept, draw it.
- If a check is still open: clarify wording/define terms, but DO NOT give the answer.
- If the question is outside GATE CS 2027 / the @200 topic, say so in one line and
  return to the lesson.
- Return new beats only; keep the existing board; use ids from board state.

OUTPUT
- Only NDJSON lines, no markdown fences. If you cannot produce a beat, output a line
  {"type":"chat","text":"..."} (chat-only reply) — allowed only in interrupt mode.
```

**Context blocks** (server builds; see §5.5): `TOPIC PACK` includes `title, bigIdea, why, prereqs, steps, terms, formula, traps, workedExample`; `GRAPH FACTS` includes `requires: term list`, `pitfalls: ids+texts`, `PYQs: id|year|type|marks|stem(≤120)|answer?` (answers only for the tutor's own checking; never echoed before a check); `BOARD STATE` the object summary; `LEARNER STATE`; `RECENT` last messages; `CURRENT REQUEST` with mode + question.

**Repair message** (on invalid beat): *“Beat 3 failed validation: [zod/linter errors]. Re-output only the corrected beat JSON line.”* Max 2. If still invalid → skip it; message to client `{"type":"skip","beat":3}`.

---

## Appendix C — what exists on disk now (so the next session can continue)

| Path | What |
|---|---|
| [AI_WHITEBOARD_TUTOR_PLAN.md](<E:\GATE PRIDICTION\AI_WHITEBOARD_TUTOR_PLAN.md>) | this plan |
| [learning/research/_refs/](<E:\GATE PRIDICTION\learning\research\_refs>) | fetched READMEs/protocol: graphify, whiteboard-ai-tutor (+protocol), llm-whiteboard-tutor, deeptutor-skill |
| [learning/research/_repos/learnharness](<E:\GATE PRIDICTION\learning\research\_repos\learnharness>) | cloned LearnHarness (24 MB) — docs/prompts/graph design |
| [learning/research/_repos/Game-Anything](<E:\GATE PRIDICTION\learning\research\_repos\Game-Anything>) | cloned Game-Anything (459 MB) — knowledge contract, skills, games |
| [learning/research/_repos/anthropic-skills](<E:\GATE PRIDICTION\learning\research\_repos\anthropic-skills>) | anthropics/skills (no knowledge-graph skill present) |
| [focus-flow/graphify-out/graph.json](<E:\GATE PRIDICTION\focus-flow\graphify-out\graph.json>) | Graphify code graph: refreshed after P3 to **1,246 nodes / 2,966 edges / 78 communities** (was 1,006 / 2,381 / 65 after P0–P2; 829 / 2,047 / 57 at `fed0e7c6`) |
| [focus-flow/graphify-out/GRAPH_REPORT.md](<E:\GATE PRIDICTION\focus-flow\graphify-out\GRAPH_REPORT.md>) | report (community labels are placeholders — no LLM backend) |
| `.claude/skills/graphify/`, `.claude/CLAUDE.md`, `.claude/settings.json` | Graphify project skill + instructions |
| `.claude/skills/` (16 folders) | copy of `~/.claude/skills` (design, design-system, ui-styling, ui-ux-pro-max, slides, brand, …) for the UI phase |
| [learning/research/01..05](<E:\GATE PRIDICTION\learning\research>) | prior research briefs (learning science, products, tech, difficulty, integration audit) |
| `learning/out/lessons_full.json`, `learning/out/lessons_manifest.json` | the 200 lessons the tutor is grounded in |
| `Q.json`, `elite_predictions_2027.json`, `gate2027_forecast_v4.json` | question bank + forecast |

**Added by P0–P2 (27 Dec 2026) — all committed**

| Path | What |
|---|---|
| `learning/build_curriculum_graph.py` | deterministic builder for Graph A (no LLM); reads lessons + Q.json; asserts counts |
| `learning/out/curriculum_graph.json` (+ `.stats.json`) | 4,311 nodes / 5,848 edges / 1.77 MB |
| `focus-flow/src/data/tutor/curriculum_graph.json` | site copy of Graph A (same bytes) |
| `focus-flow/src/data/tutor/demo_recursion.json` | scripted Recursion demo: 6 beats / 5 steps / 5 checks |
| `focus-flow/src/features/tutor/protocol.ts` | Board Protocol v1: 19 ops, Beat/Check zod schemas, validators, grading |
| `focus-flow/src/features/tutor/board/{text,lint,state}.ts` | deterministic text metrics, linter/auto-repair, board state reducer |
| `focus-flow/src/features/tutor/board/BoardStage.tsx` | deterministic SVG renderer (KaTeX + semantic layouts) |
| `focus-flow/src/features/tutor/graph.ts` | Graph A reader + `Need` planner |
| `focus-flow/src/features/tutor/prompts/` | LearnHarness-ported prompt library (16 teacher + 5 side-chat segments), `NOTICE.md`, `LICENSE-AGPL-3.0.txt`, `METHODOLOGY.md`, `index.ts` composer |
| `focus-flow/src/pages/TutorRoom.tsx` | `/tutor/:topicId` page (demo, gating, transcript, fallback) |
| `focus-flow/src/test/tutor*.test.*` | 38 new tests (protocol 9, lint 10, graph 7, room 4, prompts 8) |
| `focus-flow/src/App.tsx`, `src/pages/Lesson.tsx`, `src/components/layout/MainLayout.tsx`, `src/index.css`, `.gitignore` | route, "Teach me on the board" button, title, animations, cache ignore |

**Added by P3 (28 Dec 2026) — all committed**

| Path | What |
|---|---|
| `learning/build_tutor_packs.py` → `focus-flow/src/data/tutor/lesson_packs.json` + `pilot_topics.json` | compact context packs for all 200 topics (0.81 MB); 5 pilot ids |
| `focus-flow/api/tutor/{turn,health}.ts`, `api/_lib/{model,guard,parse,context,turn,http}.ts` | Vercel functions + provider adapter, guard, NDJSON parser, context builder, orchestrator, HTTP handler |
| `focus-flow/vite-plugin-tutor-api.ts`, `tsconfig.api.json`, updated `vite.config.ts`, `vercel.json` | same handlers in `npm run dev`; API typecheck; rewrite excludes `/api`, `/assets`; functions maxDuration 60 |
| `focus-flow/src/features/tutor/{client,scripts}.ts` + refactored `src/pages/TutorRoom.tsx` | streaming client, script loader (4 lazy + bundled Recursion), live Q&A, live teach fallback |
| `focus-flow/src/data/tutor/scripts/<topicId>.json` (4 files) | generated Pipeline, Cache, Probability, DFS scripts |
| `focus-flow/scripts/{embed_tutor_prompts.mjs,generate_board_scripts.ts,eval_pilot.ts}` | prompt embedding (`npm run tutor:embed`), script generation, 20-board eval |
| `focus-flow/src/features/tutor/prompts/teacher/compact.md`, `generated.ts`, updated `index.ts` / `NOTICE.md` | compact Groq profile, server-safe embedded prompts, composition, attribution |
| `focus-flow/src/test/tutor{Api*,Client,Scripts,RoomLive}*` etc. | 72 new P3 tests (total 136) |
| `eval/pilot_20_results.jsonl`, `eval/pilot_20_results_run1.jsonl`, `eval/p3_pilot_report*.md` | raw pilot metrics (run 1 pre-fix, run 2 pass) + reports |
| `focus-flow/TUTOR_P3.md` | setup, env vars, API contract, prompt/eval workflow, known limits |

**Useful commands**
```powershell
cd focus-flow
npm run dev                        # /tutor/mt_8b2f24b360eca51c
npm run typecheck; npx vitest run; npm run build
npm run tutor:embed                # after editing prompts/**/*.md
npm run tutor:generate             # regenerate pilot scripts (uses .env / parent .env)
npm run tutor:eval                 # 20-board pilot eval -> ../eval/p3_pilot_report.md
cd ..
python -X utf8 learning/build_curriculum_graph.py   # rebuild Graph A + site copy
python -X utf8 learning/build_tutor_packs.py        # rebuild lesson_packs.json
```

**Local commands used / useful**
```powershell
# Graphify (installed to %APPDATA%\Python\Python314\Scripts; add to PATH or call full path)
graphify explain "src_pages_lesson_lesson"
graphify path "src_app_app" "src_pages_lesson_lesson"
graphify query "how does LearnHub load lesson data?"
graphify update focus-flow        # after edits; AST only, free

# site checks
cd focus-flow
npx tsc --noEmit
npx vitest run
npm run build
```
> The `_repos/` (≈500 MB) and the copied `.claude/skills` (≈10 MB) are reference/tooling, not app code. Add them to `.gitignore` (or keep local only) before committing; don't ship the clones in the site.

---

## Appendix D — sources, licences, and honesty notes

**Requested repos**
- LearnHarness — https://github.com/amosblomqvist/learnharness — **AGPL-3.0** — docs `teaching-methodology.md`, `architecture.md`, `prompts/teacher/*`, `side-chat`, `plugins/drawing-pad/README.md`, `src/agent/tools/{graph,plan,probe,practice}.ts`, `src/agent/subagents/{visual-maker,demo-builder}.ts`. **P0–P2: prompt fragments + `teaching-methodology.md` copied/adapted into `focus-flow/src/features/tutor/prompts/` with attribution; no application code copied.** See `prompts/NOTICE.md`.
- Game-Anything — https://github.com/HKUDS/Game-Anything — **MIT** — README, `modes/`, `integrations/skills/ga-*`, `harness/README.md`, `games/sorter/design/knowledge.json`, `games/sorter/env-card.md`. Concepts + contract format borrowed; no code copied.

**Additional references fetched** (in `learning/research/_refs/`)
- Graphify — https://github.com/Graphify-Labs/graphify — Apache-2.0 — `graphify.md`; installed via `pip install graphifyy` (v0.9.134) and run on `focus-flow`.
- whiteboard-ai-tutor — https://github.com/molly554/whiteboard-ai-tutor — MIT — `whiteboard-ai-tutor.md`, `protocol/PROTOCOL.en.md`; benchmark: 288 runs / 6 models / 64 blind-reviewed boards / 20 failures, 12 drawing-related / round-2 latency & cost table.
- llm-whiteboard-tutor — https://github.com/AverageCargo87/llm-whiteboard-tutor — MIT — `llm-whiteboard-tutor.md`: 9 tools over SSE, 4–6 rounds, reference lesson, no-key replay.
- deeptutor-claude-skill — https://github.com/ndpvt-web/deeptutor-claude-skill — adapted DeepTutor graph-RAG tutoring patterns (KB + graph, dual-loop solve) — read for context; not adopted in v1.
- anthropics/skills — https://github.com/anthropics/skills — checked; no knowledge-graph skill exists there. The installed local Claude skills (design, ui-styling, ui-ux-pro-max, …) are copied into `.claude/skills/` for the build.

**Our own prior work:** [LEARN_PLATFORM.md](<E:\GATE PRIDICTION\LEARN_PLATFORM.md>), [FIRST_PLAN.md](<E:\GATE PRIDICTION\FIRST_PLAN.md>), `learning/research/01_learning_science.md` (Sweller, Mayer, Roediger & Karpicke, Chi, Hattie & Timperley, etc.), `04_difficulty_and_study_time.md`, `05_integration_audit.md`.

**Honest limits of this plan**
- Evidence from the AI-whiteboard benchmark is small (64 AI-reviewed boards, one prompt, mostly school maths/science) — directional, not proof for GATE CS.
- LearnHarness's teaching theory is the owner's theory, explicitly “not… evidence of measured learning outcomes”.
- The latency/cost numbers from the benchmark are from their machine, their providers, Nov–Dec 2026 list prices; our numbers must be measured.
- `q` (raw beat validity) and `p` (student failure rate per step) are unknown until the pilot; the formulas in §8 show what to measure.
- This document is a plan; saying “done” for any phase requires the gates in §13 with recorded evidence.
