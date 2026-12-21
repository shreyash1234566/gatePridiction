# Learn @200 — from zero to GATE-ready

> A beginner-first teaching layer for the 200 highest-yield GATE CS 2026/2027 micro-topics.
> Built on the clean v3 question bank (1,690 PYQs) and the v4 forecast
> (`gate2027_forecast_v4.json`). Live route: `/learn` (and `/learn/:id`).

---

## 1. What a student gets

The sidebar now has **Learn @200** (and the Dashboard has a banner; every @200 row in
Micro-topics / the Today list in Roadmap links to its lesson).

| Screen | What it does |
|---|---|
| `/learn` — Learn hub | Progress (`x/200`), streak, "continue where you left off", search, subject chips, difficulty / tier filters, sort. 200 cards → each lesson. |
| `/learn/:id` — lesson | 7 blocks, in learning-science order (see below), 27 interactive labs, quick check, real PYQs, next/prev, mark complete. |

### The lesson page, block by block

1. **The ladder from zero** — 3–7 prerequisite ideas, ordered from simplest to closest
   to the topic, each in ≤30 plain words. This is the "explain the term inside the
   definition" rule made concrete.
2. **The concept board** — a CSS-3D board of step cards with a moving cursor; Prev /
   Next / Play (opt-in) + flat caption. A `<details>` text version is one tap away.
   Reduced-motion users get a flat static board (JS `matchMedia`, not just CSS).
3. **Words you just met** — the topic glossary + the one rule/formula to remember +
   a memory hook.
4. **Worked example** — a concrete question, step-by-step reasoning hidden behind
   "Show solution" (retrieval first), then the answer.
5. **How GATE asks it** — exam lens, Learn / Exam difficulty (1–5 with percentile),
   ≈minutes to exam-ready with 50/25/25 split, expected marks, one-shift probability,
   MCQ/MSQ/NAT mix from past papers, number of PYQs, last seen, trend, provisional flag.
6. **Play with it** — an interactive lab for 20 topics (see §5); the other 180 still
   get the concept board.
7. **Quick check → real GATE questions** — one retrieval question with feedback and
   explanation; then up to 4 real 2011–2026 PYQs (reveal answer) and a button to
   practise all N PYQs for that topic in the exam interface.

Progress is stored locally under **`gate2027_v4_learn`** (separate from Roadmap keys):
seen, completed, quiz attempts, streak, last lesson. Corrupt/newer data is preserved
to a backup key rather than overwritten.

---

## 2. The research behind it (4 briefs, 4 subagents)

All four briefs are in [`learning/research/`](learning/research):

| File | Question | What we took from it |
|---|---|---|
| [`01_learning_science.md`](learning/research/01_learning_science.md) | How do beginners actually learn & remember? | Worked examples first then fade; pretrain vocabulary; one idea per card; retrieval before reveal; explanatory feedback; mastery gate not time gate; SDT motivation without dark patterns. |
| [`02_interactive_learning_products.md`](learning/research/02_interactive_learning_products.md) | What works in Duolingo / Brilliant / Khan / PhET / Mathigon / 3Blue1Brown / explorables? | Predict → manipulate → explain; one knob & linked views; I-do → we-do → you-do; hint ladder; guided sandbox; "Show me" spotlight; avoid 3D/cursor theatre and streak guilt. |
| [`03_interactive_tech_architecture.md`](learning/research/03_interactive_tech_architecture.md) | How to build it in this React/Vite stack? | **CSS 3D instead of three.js** (0 deps, ~2–4 KB); inline SVG + React state for labs; in-house guided tour; lazy routes + per-topic JSON; own storage key; tests. |
| [`04_difficulty_and_study_time.md`](learning/research/04_difficulty_and_study_time.md) | How difficult is each topic, how long will it take? | Ordinal demand rubric (Bloom/DoK cues + floors + bonuses), concept load, format, unpredictability → subject-pooled → percentile → 1–5 quintiles; time = 20 + 0.6·P_learn + 0.4·P_exam, 50/25/25. |

Notes on honesty from the briefs (kept in the docs): learning-styles matching is
unsupported; the "10% retention pyramid" is a myth; Bloom's taxonomy is an objectives
grid, not a study method; Feynman/productive failure/gamification are useful heuristics
but weaker evidence than retrieval & spacing. There is no single canonical "3D cursor
board" product; we copied the *essence* (spotlight + moving focus + learner-paced
steps) rather than a literal 3D scene.

---

## 3. The 200 lessons: how the content was made

```
Q.json (1,690 PYQs) + elite_predictions_2027.json (top 200)
        │
        ▼  learning/build_packets.py
learning/out/topic_packets.json     200 packets: id, slug, rank, forecast stats,
                                     question mix, all years, up to 4 real PYQs
        │
        ▼  learning/generate_lessons.py      Groq · openai/gpt-oss-120b · reasoning_effort=low
learning/out/lessons_raw.jsonl       1 lesson per topic, validated JSON, crash-safe resume
        │        (~496k tokens first pass; 5 existing Groq keys; no new provider needed)
        ▼  learning/repair_quickchecks.py    focused re-generation of flagged quick checks
        ▼  learning/build_lessons.py         difficulty model + lab assignment + option shuffle
learning/out/lessons_full.json        200 lessons, 1.18 MB
learning/out/lessons_manifest.json    compact index, 119 KB
        │
        ▼ copied into focus-flow/src/data/learn/  (lazy-loaded only on /learn routes)
```

Each generated lesson contains: `big_idea`, `why_it_matters`, `prereqs` (4–6),
`steps` (5–7, each 30–75 words), `terms`, `formula` (optional), `traps`, `exam_lens`,
`difficulty_why`, `memory_hook`, `worked_example` (often a real PYQ), `quick_check`.

**Prompt constraints**: total beginner assumed; every technical term explained in
plain words (chain of learning); concrete before abstract; accuracy over fluency;
no invented statistics; quick check must be solvable from the lesson alone; JSON
schema enforced, retries on validation failure.

### Facts about the corpus

| Metric | Value |
|---|---:|
| Lessons | **200 / 200** top-200 ids (exact id match) |
| PYQs analysed for difficulty | **1,288** (all PYQs of the top 200; 1–21 per topic) |
| Real PYQs embedded in lessons | 229 self-contained PYQs (up to 4/topic after filtering: blank keys, placeholder choices and figure-based questions removed; 3 figure-only GA topics show none as text cards — their full sets open via Practice) |
| Core lesson words (median) | 331 (min 247, max 518) |
| Prerequisites per lesson | 4–6; 55 words of plain definitions on average |
| Formula / rule present | 140 / 200 |
| Topics with <4 PYQs (Provisional) | 37 |
| Total exam-ready time | **14,055 min ≈ 234 h** (mean 70 min, range 30–120) |
| Neither lab nor board? | none — all 200 get the concept board; 20 also get a lab |

**Lesson difficulty** (cohort quintile, ~40 per band): Light 39 · Moderate 40 ·
Substantial 40 · Hard 40 · Very hard 41.
**Exam difficulty**: same distribution by construction.

### Difficulty model (implemented in `learning/build_lessons.py`)

For topic i with PYQs q:
- item demand `d_q` from cue families (remember .10 / default .20 / apply .35 /
  analyse .55 / create .70) + code/formal & MSQ/multi-statement floors + bonuses
  (code, MSQ, formal/multi .08 each; NAT, 2-mark, long .05 each), D = mean d_q.
- concept load `C = min(1,(f−1)/4 + w/40)`; format/stakes
  `F = clip((.45·s2 + .30·msq + .25·nat)/.75, 0, 1)`; unpredictability
  `V = clip(.40·1[trend≠Stable] + .20·min(age,10)/10 + .40·(1−ln(1+n)/ln22), 0,1)`.
- `LD_raw = 100(.70D+.20C+.10s2)`; `ED_raw = 100(.55D+.30F+.15V)`; shrink to
  subject mean with κ=2 → percentile within 200 → `1+floor(P/20)` → 1–5.
- time `B = clip(round5(20+.60·P_LD+.40·P_ED), 30, 120)`; split 50% first pass,
  25% retrieval, 25% PYQ drilling.

**Limits (stated on the hub too)**: no response data → no true p-values or IRT fit;
this is a transparent rubric, a cohort quintile, not a pass probability. Keyword
cues can misread formal/visual questions; some band labels may surprise (e.g. a broad
label can rate as Hard because of concept load). Use as a planning aid.

### Quality control on the quick checks

LLM-generated retrieval questions occasionally get an answer key wrong. We treated
this as a real defect:

1. Structural + language audit: self-correcting wording ("wait, actually…"), "none
   match", references to "option B", "second option", "all/none of the above",
   duplicate stems. **78** quick checks were re-generated by a focused repair pass, then **38** were hand-replaced after the verifier and the integration audit found wrong keys / ambiguous stems.
2. **Independent cross-family verification**: `qwen/qwen3.8-27b` (Alibaba) solved all
   200 answer keys blind; results in `learning/out/quickcheck_verification.json`.
3. Every disagreement was **adjudicated by hand** (not blindly trusted): verifier
   mistakes were rejected (e.g. it used 0-indexing for a heap question); genuine wrong
   keys / ambiguous / figure-dependent questions were replaced with clean,
   hand-verified ones (**25** replacements, `quickcheck_adjudicated`), then rebuilt.
4. Option order is deterministically shuffled per lesson (seed = SHA-256 of slug) so
   the answer position is balanced: **51 / 42 / 53 / 54** across A–D. Explanations never
   name option letters or ordinal positions.
5. **Vitest guard rails** (`src/test/learn.test.ts` + `learnRender.test.tsx`): 200-id
   coverage vs the forecast, unique ids/slugs/ranks, required blocks, quick-check shape
   + no letter references, answer-position balance, difficulty/time invariants, progress
   reducers, plus render smoke tests: the hub renders 200 lesson links, the lesson page
   shows all blocks, "Show solution" works, and unknown ids get an in-page 404.

Remaining honest caveat: one quick check per topic and no human subject-matter review
of every sentence; verification reduces but cannot eliminate error. The 200 lessons
should be treated as a strong first draft, not a peer-reviewed textbook.

---

## 4. Frontend architecture

- **Routes** `App.tsx`: `/learn` and `/learn/:topicId` are `React.lazy` + a `<Suspense>`
  fallback. Result (build output): main bundle unchanged at ~5.8 MB; `LearnHub` chunk
  115 KB raw / 30 KB gz; `Lesson` chunk 1.08 MB raw / 316 KB gz (includes the 200-lesson
  corpus, loaded only on a lesson page). No new npm dependency.
- **`ConceptBoard`** (`src/components/learn/ConceptBoard.tsx`): `perspective` +
  `preserve-3d` + `translateZ`; a sibling overlay cursor measured from
  `getBoundingClientRect`; cards are buttons; `aria-live` caption; Play is opt-in;
  CSS reduced-motion disables the tilt, JS `usePrefersReducedMotion` disables
  autoplay/cursor animation.
- **Labs** (`src/components/learn/labs/`): plain React + inline SVG, no canvas.
  `RecursionLab` (call stack trace), `PipelineLab` (cycle diagram + speedup),
  `CacheLab` (tag/index/offset splitter), `ProbabilityLab` (100-square Bayes grid),
  `GraphLab` (BFS/DFS/Dijkstra stepper), `LogicGatesLab` + `NumberBaseLab`,
  `PageReplacementLab` (FIFO/LRU), `AutomataLab` (DFA simulator).
  Only 20 topics get a lab (matched by exact topic intent after the integration audit narrowed over-broad matches); 180 use the concept board.
- **Progress** (`src/lib/learnProgress.ts`): pure reducers (`withSeen`, `withComplete`,
  `withQuiz`, `normalizeLearnState`) + `useSyncExternalStore` hook. Local YYYY-MM-DD
  streak, idempotent completion, corrupt/newer-version safe, cross-tab `storage` sync.
- **Links**: Micro-topics table/card "Learn" button for @200 rows, Roadmap Today card
  "Learn from zero", Dashboard banner, sidebar item.
- **Tests**: `npm test` now works (the old vitest config resolved `./src/test/setup.ts`
  against the parent folder because of a spaced path + ESM; fixed by absolute path).

---

## 5. Interactive labs (20 topics)

Only where the widget teaches the exact skill. (The integration audit correctly flagged
over-broad matches such as a Bayes grid on a Permutations lesson or an address-splitter
on an AMAT lesson; those were removed in favour of the concept board.)

| Lab | Topics |
|---|---|
| Recursion call stack | #1 Recursion: Base case / recursive case / call stack |
| Pipeline cycle diagram + speedup/CPI | #3 Pipeline Speedup, Throughput, CPI · #145 Instruction Pipelining: Concept and Stages |
| Cache tag/index/offset splitter | #4 Cache Block Size…, #111 Direct Mapped Cache, #167 Set-Associative Cache |
| Bayes 100-square grid | #20 Conditional Probability, #23 Sample Space, #102 Independent/Dependent Events, #139 Bayes' Theorem |
| BFS / DFS / Dijkstra | #24 DFS, #66 BFS |
| Logic gates + truth table | #56, #63, #80, #151, #156 (Boolean / propositional topics) |
| Number base converter | #57 Number Base Conversion |
| FIFO / LRU page replacement | #119 LRU Page Replacement |
| DFA simulator | #14 DFA: Definition and Language Acceptance |

---

## 6. How to regenerate / edit content

```powershell
cd 'E:\GATE PRIDICTION'
python learning\build_packets.py          # 200 packets from Q.json + forecast
python learning\generate_lessons.py --workers 5   # resumable Groq generation
python learning\repair_quickchecks.py     # re-do flagged quick checks
python learning\build_lessons.py          # difficulty + labs + shuffle -> site data
python learning\validate_lessons.py       # corpus assertions
```

- Copies land in `focus-flow/src/data/learn/`; rebuild with `npm --prefix focus-flow run build`.
- Keys: Groq keys already in `.env` (`GROQ_API_KEY_1..5`); no new provider was needed.
  The generator is a plain OpenAI-compatible client, so a different endpoint
  (e.g. NVIDIA NIM / Bedrock gateway) can be substituted by editing `call_groq`.
- Regeneration is resumable (`lessons_raw.jsonl` is appended and skipped).

## 7. Verification checklist

- [x] 200 / 200 top-200 ids covered; slugs/ranks unique; no orphans (`learn.test.ts`).
- [x] Every lesson has prereqs, 5–7 steps, terms, traps, worked example, quick check.
- [x] `npx tsc --noEmit` — 0 errors.
- [x] `npm run build` — 2384 modules, success; Learn chunks lazy (main bundle unchanged).
- [x] `npm test` — 26/26 passing (21 unit + 4 render smoke + 1 example).
- [x] Difficulty bands 39–41 each; time split sums; provisional flags correct.
- [x] Quick-check answer positions balanced; no option-letter/ordinal references.
- [x] Cross-family verification recorded; disagreements adjudicated.
- [ ] Manual subject-expert read of all 200 lessons (not done; recommended over time).
- [x] Integration-board audit (`learning/research/05_integration_audit.md`) findings addressed:
  wrong quick-check keys (#16 AMAT, #48 MUX, #78 BCNF, #86 cube, #102 independence, #120 pumping,
  #123 sliding window, #27 Master Theorem, #66 BFS…), contradictory explanation wording,
  embedded option letters (#100, #182, #70), 12 broken worked examples, blank-answer /
  placeholder / truncated PYQs, stale quiz state on Prev/Next, smooth-scroll override,
  ConceptBoard Play/reduced-motion edge cases, ProbabilityLab rounding copy,
  PageReplacementLab summary HIT badge, CacheLab 0-bit tag, over-broad lab matches,
  stale streak, unknown-id completion count, cross-tab refresh, focus ring, aria-pressed,
  aria-live feedback, lazy-chunk error boundary, type drift.

## 8. Known limitations (honest)

- **One quick check per topic** and no sentence-by-sentence human expert review of all 200
  lessons. Two AI checking passes + the integration audit caught many errors; more may
  remain. Treat the corpus as a strong, QA'd first draft.
- **Figure-based PYQs** are not rendered in the app (pre-existing Practice behaviour);
  Learn excludes them from its text cards. Three purely visual GA topics therefore show
  no inline PYQ card (the Practice link still opens their question set).
- **Difficulty** is a transparent rubric without response data — a cohort quintile, not a
  pass probability. 37 topics have fewer than 4 historical questions (flagged "Provisional").
- The **main bundle is still ~5.8 MB** (pre-existing). Learn adds no eager bytes (lazy
  chunks only), but the whole app would benefit from lazy-loading the other routes too.
- `npm test` passes 26/26; React Router prints its pre-existing v7 future-flag warnings.


