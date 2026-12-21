# Learn @200 — Integration Board Audit

**Reviewer:** integration-board (read-only review)  
**Date:** 2026-12-21  
**Scope:** routing/wiring, `LearnHub`, `Lesson`, `ConceptBoard`, 9 lab components, progress store/hooks, 200-lesson data, PYQ links, tests/build. Only this report was written.

## Verdict

**No Critical routing/build/integration bug found.** Routes, IDs, CTAs and progress wiring are coherent, TypeScript passes, and the production build succeeds.

**Not release-ready.** The feature is blocked by real content defects a beginner will hit (wrong quick-check keys, contradictory explanations, broken worked-example reasoning, 9 PYQs with blank answers) and by a currently failing test suite (`22/24` passing, contradicting `LEARN_PLATFORM.md:227`). Treat the content issues as High, not cosmetic.

## Command evidence

| Check | Result |
|---|---|
| `npx tsc --noEmit` | **PASS** — exit 0, no output |
| `npx vitest run` | **FAIL** — 2 failed, 22 passed (3 files). `learn.test.ts` 19/19 pass; `example.test.ts` 1/1 pass; `learnRender.test.tsx` 2/4 fail. |
| `npm run build` | **PASS** — 2,384 modules, 8.28 s. Chunks: main 5,799.26 kB (gz 1,368.18), `LearnHub` 115.60 kB (gz 29.75), `Lesson` 1,086.45 kB (gz 316.13), `DifficultyDots` 5.12 kB. Only chunk-size/Browserslist warnings. |

The two render failures are **test defects**, not evidence of a broken page:
- `learnRender.test.tsx:25-26` counts every `a[href^="/learn/mt_"]` and gets 201: it includes the hero CTA "Start lesson #1" plus the 200 result cards. Fix: count `article` cards or scope to the results grid (or expect 201).
- `learnRender.test.tsx:61-62` calls raw `.click()` without `act`/`fireEvent`/`findBy*`, so React 18 has not flushed the "Show solution" update when `getByText` runs (Vitest also emits the "not wrapped in act" warning). Fix: `fireEvent.click(...)` then `screen.findByText(...)`. The page's reveal logic itself works.

---

## High

### H1. Quick-check keys are wrong or non-unique (at least 10 lessons)
All refs are `focus-flow/src/data/learn/lessons_full.json`; the lesson's starting line is given. Fix in `learning/repair_quickchecks.py` / source packet then rebuild; add the numeric checks below as regression assertions.

| Lesson | Line | Defect (verified independently) | Correct answer / fix |
|---|---:|---|---|
| #16 Cache AMAT | 2482 | Key **B 3.44 ns**; AMAT = `2 + 0.08·(10 + 0.15·80) = 3.76 ns`, which is not an option. Explanation even derives 3.76 then says "≈3.44". | Replace options/key with 3.76 ns (or fix the inputs). |
| #27 Master Theorem | 4234 | Key B. Both `T(n)=3T(n/3)+log n` (Master Theorem case 1 → Θ(n)) and `T(n)=T(n-1)+1` are Θ(n). Explanation wrongly says A is "n with extra log factor". | Make one option not Θ(n), or change "which" stem to select all / unique. |
| #48 4×1 MUX | 7628 | Key **C `[1,1,x′,x]`**. For `f=Σm(0,1,3,4,5,6)` with selects y,z, the data inputs are `[1,1,x,x′]` = option **B**. C fails on m2, m3, m6 and m7. | Key B; regenerate explanation. |
| #78 BCNF | 12400 | Key **C "3NF but not BCNF"**. `Y→Z` has non-prime RHS and `Y` is not a superkey, so it violates 3NF too (`X` is the only candidate key). | Key **B "Neither BCNF nor 3NF"**; rewrite explanation. |
| #86 Cube net | 13678 | Key **B 3**, but explanation says "Square 6 becomes the back face, opposite the centre 1." Correct opposite of 1 is **6 = D**. | Key D. |
| #97 SDT | 15412 | Key **C "E num +"**; explanation concludes "Output: num E +" (D), and no option lists the actual bottom-up output `num E num +`. | Replace options and explanation with a consistent, verified output. |
| #102 Independence | 16190 | Key **B dependent**. X=heart, Y=queen: `P(Y|X)=1/13`, `P(Y)=4/52=1/13` → **independent**. Options A, C and D are all true. | Key A; remove duplicate-true C/D or change the events. |
| #120 Pumping lemma (CFL) | 18987 | Asks to prove `{w w^R | w∈{a,b}*}` is "NOT context-free" using `a^p b^p a^p b^p`. That language is the even-length palindromes and **is a CFL** (`S→aSa | bSb | ε`); its pumping argument is invalid. | Replace question; this is a false premise, not just a bad key. |
| #123 Sliding window | 19434 | Key **B 16**; `U=5W/100`, so W=15 already gives 75%. Explanation says "smallest integer is 15, option index 2", but option 2 (C) is 14; option **A is 15**. | Key A (or change required utilization to >75%). |
| #66 BFS | 10546 | Key B `1,4,2,3`. Option C `1,2,4,3` is equally valid when 2 is enqueued before 4; explanation says "2 is dequeued before 4, so 1,2,4,3 is impossible" (backwards). | Accept both B and C or specify adjacency order; rewrite explanation. |

### H2. Quick-check explanations contradict their own option position/answer
These make a correctly-reasoned beginner doubt the key. Fix the explanation (or key where noted) and add an ordinal/letter audit (the existing regex only catches `option B`/`choice B`, not "third option").

- **#3** (`lessons_full.json:341`): key D=2.81; explanation says "matching the third option" (C=3.0) and calls 2.8 (B) slightly low. Correct math is 2.81 → say "option D / 2.81".
- **#6** (`:830`): key D=7; explanation says "the second option is correct" (B=5).
- **#34** (`:5386`): key D=26; explanation says "the third option" (C=30).
- **#46** (`:7300`): key D=0.32 s; explanation says "matching the second option" (B=0.34 s).
- **#138** (`:21707`): key D=regular; explanation says "C satisfies a simple modulo condition" (C is `a^n b^n`).
- **#145** (`:22764`): key C=1.11 GHz; explanation says "matching the second option" (B=1.00 GHz).
- **#194** (`:30197`): key C=helmet reduces force; explanation calls it "the first one" (A=comfortable).
- **#196** (`:30496`): key C=Product B; explanation ends "so answer B" (B is Product A).
- **#197** (`:30655`): key A; explanation ends "making option 2 correct" (B is wrong).
- **#179** (`:27890`): key C (`n(n−1)/2·(n−2)/3`); explanation criticises "Option 2" though B is the late-division form.
- **#199** (`:30963`): key 19000 is achievable as `A1(A2(A3A4))` = 600+300+600, but explanation computes "1500, 600, 100 → total 1500" (actually 2200) and says k=2 gives 19000 when its own k=2 line gives 44000. Rewrite derivation.
- **#152** (`:23801`): answer 10 is right (5 original + 2 x-versions + 3 y-versions), but "distinct versions" list contains 13 items (`u1,t1,x1,v1,y1,w1,x2,y2,t2,z1,y3,x3,y4`). Replace explanation.
- **#155** (`:24245`): coefficient `a3` is 16, not 15; `a3−a0=15` still gives B. Fix the intermediate values.
- **#184** (`:29082`): D is correct, but "Antisymmetry holds only when a=b" is false; the divides relation on {1,2,3} **is** antisymmetric. Rewrite.

### H3. Embedded option letters conflict with the rendered options
- **#100** (`lessons_full.json:15885`): stem lists `A) 1  B) 2  C) 3  D) 4`, but rendered options are A=1, B=4, C=3, D=2. A student choosing "B) 2" is shown as wrong; key A=1. 
- **#182** (`:28357`): stem lists A) "data is", B) "data are", C) "data was", D) "data were"; rendered options are A="were", B="are", C="is", D="was". Key C maps to the stem's A. 
- **#70** (`:14313`): stem uses A)/B)/C) for routing-table rows while the answer options use A–D for interfaces; only accidentally coherent because C=I3 matches row C. 
- **Fix:** strip any `A)…D)` block from the stem before shuffling options, or do not reuse A–D for both. Add a validator that rejects option labels embedded in `quickCheck.question`.

### H4. Worked examples expose raw self-correction and sometimes the wrong answer
These are rendered verbatim in Lesson §4, directly violating the beginner-first promise. Source: `lessons_full.json`.

- **#59 Functions/parameter passing** (`:9417`): key **6561 is wrong**. Tracing `f(5,5)` gives `6·7·8·9·1 = 3024`, not 6561. Step 3 literally says "Product = … = 30240 … Wait … answer key says 6561 … correct trace yields 6561." Replace lesson worked example with a correct trace (and check the quick-check source too).
- **#193 Topological sorting** (`:30028`): answer "PSRQ and SPRQ" — **both are invalid** for edges P→Q, P→R, R→Q, R→S, Q→S (R must precede Q must precede S). Only P,R,Q,S is valid; steps end "…swapped as P R Q S? Actually…". Replace.
- **#178 Load factor** (`:27746`): 2,000 elements / 25 slots gives α = 80 = **8000%**, not 80%. Steps end "80*100? Wait 2000/25=80, so α=80%." Fix question numbers or answer/units.
- **#179 Operator precedence** (`:27890`): answer **9** is not derived; steps end "-27 → absolute value 27?" after "original question answer was 9". Recompute with the stated precedence table and rewrite or replace.
- **#148 Pie chart** (`:23212`): assumes 72 students, gets 9.33 female Civil and 7.2 Mechanical, then ends "Difference = 9 - 3 = 6 → multiply by ?". Answer 32 has no valid derivation. Replace worked example (or supply missing chart data).
- **#129 DMA** (`:20333`): answer 456 happens to match 29,854,  0? /65,536, but steps contain "29,854,  0?", "need 1 request?", "Wrong. Use given answer 456…". Rewrite cleanly with 29,853,696 bytes.
- **#172 Forwarding** (`:26838`): answer **13** is justified only by "The correct answer given by GATE is 13"; preceding reasoning derives 7 then "Wait… Actually…". Step 6 is empty. Verify against the original GATE key and replace the whole example.
- **#199 Matrix chain** (`:30963`), **#64 Profit/loss** (`:10242`), **#32 Max-heap** (`:5067`), **#136 Overflow** (not mapped here): each contains "Wait/actually/recompute" or an aside ("17≥10 ok, but…"). Answers #199/#64/#32 are correct but the reasoning is not teachable; rewrite.
- **Empty solution steps:** #8 Reading Comprehension (`:1165`, step 5) and #172 (`:26838`, step 6) are `""`, rendering a blank numbered step. Add non-empty string validation.

**Fix:** block publication unless every `workedExample.solution_steps[*]` is non-empty and matches `/^(?!.*\b(wait|actually|recompute|answer key|given answer|original question answer)\b)/i`-style heuristics; queue all flagged examples for regeneration and human spot-check. The current quality gate checks only length/count.

### H5. Real-PYQ payload is incomplete, unusable or ambiguous in several lessons
All in `lessons_full.json`.

- **9 blank answers** → "Reveal answer" shows nothing for a MCQ/NAT:
  #22 K-Map (`:3618` in pyq[0]), #35 Definite Integrals (`:5675`), #45 Trees (`:7293`), #107 Keys (`:17130`), #145 Pipelining (`:22903`), #159 SQL (`:25002`), #173 Undecidability (`:27121`), #183 Vector Spaces (`:28647`), #188 Set Operations (`:29419`). Fill from the verified answer key (e.g. #45 = C `n−k`, #183 = 2, #22 = A `QS′+Q′S`, #107 = B, #173 = A), or omit those PYQs. Note `LEARN_PLATFORM.md:101` claims all 275 have answers — false.
- **#14 DFA** (`:2142`): PYQ choices are literally `["Option A","Option B","Option C","Option D"]` and answer `"Option A"` — the DFA diagrams are missing, so the item is unanswerable. Remove until a figure/option is available.
- **#86 Cube/dice** (`:13678`): image-based question has choices `["(A)","(B)","(C)","(D)"]` and answer `"(A)"`; no figures exist in the app. Remove/replace.
- **#52 Inverted page tables** (`:8259`): option 2 ends "…will always be presen" and option 4 "…memory access time of these" — truncated mid-word.
- **"Option X" answers against unlabeled choices:** #33 (`:5220`), #54 (`:8579`), #98 (`:15569`), #101 (`:16037`) show plain bullet options with no A–D markers and the answer "Option D/B/B/C"; a learner must count bullets. Render A–D labels on every choice and/or normalise the answer to the option text. (#14 is the degenerate placeholder case above.)
- **Fix:** add data-pipeline assertions for `pyqs[*].answer.trim().length > 0`, `choices` non-placeholder, no `^\s*Option [A-D]$`-only choices, no mid-sentence truncation; for figure-dependent questions, exclude them from text-only lessons. In Lesson, render letter indices before choices so all formats line up.

### H6. Test suite and verification document are out of sync
- `npx vitest run` fails 2/24 as shown above; `LEARN_PLATFORM.md:227` claims "24/24 passing"; `:229` claims "no option-letter/ordinal references" while H2/H3 show many; `:101` claims "all with answer" while H5 has nine blanks; `:148` claims explanations never name option positions. 
- **Fix:** fix the two test implementations, add semantic/answer-value assertions and reference/ordinal/label checks to `learn.test.ts`/`learnRender.test.tsx`, and update the docs to the actual result. Do not report the QA checklist as complete until green.

---

## Medium

### M1. Old lesson toggles flash on the next lesson before the reset effect runs
`focus-flow/src/pages/Lesson.tsx:61-76`: `showSolution`, `selected` and `checked` reset in a post-paint `useEffect([topicId])`. On navigating via Prev/Next, the first render of the new lesson still has the old values: the previous solution stays open, and if `checked && oldSelected === newQc.answer_index`, the new lesson briefs "Correct" before the learner answered. Then the effect snaps it closed. **Fix:** key the route element by `topicId` (e.g. `<LessonRoute key={topicId}/>`), or derive state per lesson id + reset synchronously; same for `ConceptBoard` (its own effect at `ConceptBoard.tsx:39-43`). A transient flash that shows a false "Correct" state is a trust bug for beginners.

### M2. "Instant" scroll reset is actually smooth because global CSS overrides `auto`
`Lesson.tsx:70` uses `window.scrollTo({top:0, behavior:"auto"})`, but `src/index.css:177-180` sets `html { scroll-behavior: smooth; }`. CSSOM defines `auto` as "use the CSS `scroll-behavior`", so Prev/Next from the bottom of a long lesson triggers a smooth scroll from bottom to top after the new content paints. **Fix:** use `behavior: "instant"` (supported in current browsers), or temporarily set `document.documentElement.style.scrollBehavior = "auto"`, or remove global smooth scrolling. Also test hash/back-forward: no hash anchors exist in Learn pages; browser restoration is otherwise unaided.

### M3. ConceptBoard state bugs
`focus-flow/src/components/learn/ConceptBoard.tsx`
- **Play at the last step looks broken:** pressing Play when `index === steps.length-1` sets `playing=true`; the first 5.2 s tick sees the end, clears itself and turns Play off. Nothing moves. **Fix:** in the Play handler, if at the end set index 0 before starting, and/or label it "Replay".
- **Reduced-motion toggle mid-play leaves a disabled "Pause":** effect lines 66-79 returns early when `reduced` is true but never clears `playing`; button stays `Pause` and `disabled` while no timer runs (and autoplay resumes if the OS setting turns off). **Fix:** add an effect `if (reduced) setPlaying(false)` or derive `effectivePlaying = playing && !reduced` and show "Play".
- **Cursor not re-measured when switching lessons if `index` stays 0 and step count is unchanged:** `useLayoutEffect` deps are `[index, steps.length]` (line 63); `topicTitle` reset (lines 40-43) does not trigger it if state values are unchanged. Long titles wrap differently, leaving the pointer at the old coordinates. Also `getBoundingClientRect` is the axis-aligned bbox of a rotated 3D card, not its projected quad, so the 78% point can miss; a resize observer/deps `[index, steps, topicTitle]` reduces drift. Low-medium visual only.
- No crash today: data has 4–8 steps; still guard `if (!active) return null` before `active.title` (line 86/184).

### M4. Lab correctness / edge cases
- **ProbabilityLab** (`src/components/learn/labs/ProbabilityLab.tsx:12-30, 88-105`): headline shows exact posterior but grid/legend use rounded integer people; at the extreme default-range values (prior 1%, sens 50%, FPR 1%) TP=1, FP=1 → exact **33.6%**, grid **50.0%**. Copy says "the answer you want is green ÷ (green + amber)" = 50%, directly contradicting the big number. Fix: show grid-based posterior as the headline (or label both explicitly), or use fractional shading / larger population; at minimum do not claim exact equal to the rounded grid.
- **PageReplacementLab** (`.../labs/PageReplacementLab.tsx:59-60, 142-145`): the final "Done" step hardcodes `accessIndex = REF.length-1` and `fault:false`. For the default FIFO/3-frame run the last access (page 1) is actually a **fault** (15 faults/5 hits), yet the Done state shows a green frame and "HIT" badge. Fix: carry the real last access's `fault`/`evicted` into the done step, or hide the HIT/FAULT badge and hit highlighting on the summary step.
- **CacheLab** (`.../labs/CacheLab.tsx:27-35,123-127`): treats `tagBits === 0` as invalid ("Not enough address bits"). E.g. 8-bit addresses, 16-byte blocks, 16 sets leaves 0 tag bits and is a valid cache (one block per set; valid bit suffices). Change `valid` to `tagBits >= 0` and handle the zero-width tag cell/copy.
- **Lab–topic mismatches** (data `labKind` itself; doc `LEARN_PLATFORM.md:177` says matched by exact intent): #7 Permutations/Combinations gets a Bayes medical-test grid (unrelated); #16 AMAT gets a tag/index/offset splitter (not AMAT); #147 write policies gets the splitter (not write-through/write-back); #113 Optimal Page Replacement gets a FIFO/LRU-only lab with no Optimal option; #144/#172/#195 hazards/forwarding/control get a generic pipeline diagram with no hazard or branch model; #80 canonical forms gets a 2-input gates table. Either restrict labKind to genuinely matching topics or retitle/parameterise the labs. At minimum fix #7/#16/#147/#113.
- Things that are **safe**: CacheLab clamps address; Pipeline `instructions>=1` avoids `/0`; Probability ranges keep the denominator non-zero; GraphLab is fixed at 6 nodes with `settled.size < 6`; Recursion n∈{2..5}; PageReplacement frames 3/4 and bounded REF; Automata input capped at 24 symbols; NumberBase clamps input to 0–255, no infinite loops/rAF. `NumberBaseLab` stores un-clamped `n` while displaying clamped `value`, a minor value-state drift only.

### M5. Progress-store robustness
`focus-flow/src/lib/learnProgress.ts` / `hooks/useLearnProgress.ts`
- **Stale streak:** `normalizeLearnState`/`getLearnSnapshot` keep `streak.current` even if `streak.lastDate` is days ago; `LearnHub.tsx:92-96` will show "5-day streak" after a week away until the next completion. Derive an effective current streak (0 unless lastDate is today or yesterday) for display.
- **Completed count can exceed 200:** `useLearnProgress.ts:48` counts every key in `state.completed`; `normalizeLearnState:65-67` keeps unknown/stale lesson ids. After the corpus/rank changes or manual data, hero shows e.g. 204/200 and `pct>100`. Count only ids in the manifest/known set, or drop unknown ids at load.
- **Cross-tab can stay stale on remount:** `refreshLearnFromStorage` (learnProgress.ts:206-209) is exposed, but the storage listener (`useLearnProgress.ts:21-28`) only exists while a Learn component is mounted; `getLearnSnapshot` (learnProgress.ts:190-193) returns the cached module snapshot. If another tab writes while this tab is on Dashboard/Practice, then this tab opens Learn, it gets the old cached state until another storage event/reload. Refresh on mount and `visibilitychange`.
- Storage failure handling itself is **OK**: corrupt JSON, schema mismatch backup, disabled/quota writes all fall back cleanly to in-memory state; reducer tests pass.

### M6. Accessibility / keyboard
- `LearnHub.tsx:291`: every lesson card link has `focus-visible:outline-none` with no replacement focus style (hover-only transform/border). Keyboard users cannot see which card is focused. Add `focus-visible:ring-2 focus-visible:ring-primary` on the link/article.
- Filter chips (subject `:165-189`, difficulty/scope `:193-229`) expose visual selection but no `aria-pressed`; screen-reader users cannot tell active filters. Add `aria-pressed={...}`.
- Quick-check feedback (`Lesson.tsx:438-462`) is not `aria-live`/`role="status"`, and the focused Check button is removed when checked; announce the correct/incorrect result and explanation. Options using `disabled` + `aria-pressed` are otherwise labelled; labels A–D and check/X icons are visual only.
- Positive: `DifficultyDots` has sr-only text and aria-hidden dots; ConceptBoard uses real buttons, `aria-current="step"`, `aria-live` caption with full sentence; decorative cursor is aria-hidden; `prefers-reduced-motion` is honoured in both CSS and JS; `<details>` provides complete text fallback.
- Radio-group semantics would be better than `aria-pressed` buttons for the single-choice quick check (optional).

### M7. Lazy-load failure has no recovery
`App.tsx:19-20,24-31,50`: a Suspense fallback exists, but there is no ErrorBoundary. If the hashed `Lesson` chunk fails to load (offline/stale deployment after cache invalidation), the route throws and the whole app goes blank, with no retry button. Also the fallback text "Loading lesson…" is shown for the hub too. Add a small error boundary around `<Routes>` with a reload/retry link and neutral "Loading Learn @200…" copy. (Build/code-split itself is correct; chunks are only loaded on /learn.)

### M8. Test coverage gaps
`src/test/learn.test.ts` checks structural counts/shape, but not: PYQ `answer` non-empty, placeholder choices, `answered option matches key`, quick-check correctness/unique answer, explanation references, worked-example self-correction/empty steps. That is why H1–H5 are green under the current suite. Add data-level assertions in `learn.test.ts` and fix the two render tests.

---

## Low

- **Type drift:** `LearnLesson extends Omit<LearnManifestEntry,"hook">` (`learnTypes.ts:68`) requires `minutes`, but full lessons have no `minutes` (only manifest does); `hook` is also absent while the type says only `Omit<...,"hook">`; the `as unknown as LearnLesson[]` casts in `Lesson.tsx:19` hide this. Align `LearnLesson` with the JSON shape (or stop casting through `unknown`) to prevent a future `lesson.minutes` → `undefined`.
- `LearnHub.tsx:39,143`: Continue falls back correctly if `lastLessonId` is unknown, and `MANIFEST[0]` is rank 1. Hardcoded "Start here" title/minutes (`:139-140`) drift if content regenerates; use the manifest record.
- `Lesson.tsx:179`: "Quick check: best {correct}/{attempts} attempts" is misleading; it is cumulative correct attempts / total attempts, not a best score. Say "Correct on X of Y attempts". `recordQuiz` counts each retry (including after seeing the answer), so the stat is not a first-attempt mastery measure; label it accordingly or only record first attempts.
- `Lesson.tsx:96/102-111`: quick-check retry logic is functionally OK (wrong → checked with explanation → "Try again" clears selected and checked; each check records one attempt). `correct` cannot stay true after retry. No loop in `markSeen` (stable `lesson` via useMemo, stable callback, idempotent `withSeen`; app has no StrictMode).
- `LearnHub.tsx` "has lab" is shown for every non-generic kind; fine. `totalMinutes` = 14,055 = 234 h; all 200 cards render from manifest; 27 labs match data count, only the *mapping* is questionable (M4).
- `ConceptBoard` Play/Pause button shows `Pause` only while `playing`; interval clears itself at end (aside from M3 cases). Autoplay is opt-in as documented.

---

## Verified OK (explicit)

- **Route resolution:** `/learn` and `/learn/:topicId` registered before catch-all (`App.tsx:59-62`); all generated links target `/learn/${id}` or `/learn`; sidebar, Dashboard banner, MicroTopics table/card and Roadmap `Learn from zero` all use paths covered by the router; no stale `/learn` references; unknown id renders an in-page 404 with a working `/learn` link.
- **ID/slug/rank integrity:** `lessons_full.json` and `lessons_manifest.json` each have 200 entries; unique ids, slugs, titles; ranks exactly 1..200. `getTop200MicroTopics()` (rawData) yields 200 entries with ranks 1..200 and 200 `in_top_200` flags; **all 200 lesson ids match exactly, zero missing and zero orphans**; manifest/full ids, slugs and ranks agree one-to-one; `elite_predictions_2027.json` ids/flags match rawData. Sort order of `MANIFEST` is rank order.
- **Link fields:** MicroTopics gates Learn links on `inTop200 && micro.id` and builds `/learn/${micro.id}` (table `MicroTopics.tsx:649-654`, cards `:843-848`); Roadmap gets top200 from `getTop200MicroTopics()` and builds `/learn/${m.id}` (`Roadmap.tsx:613-619`); ids are `mt_` hashes, not titles or fallback composite keys. `getMtKey` id path is the same id used by Learn progress.
- **PYQ practice links:** all 1,288 `nPyq` sum equals exact `(subject, topic, micro_topic)` matches in `rawData.questions.all`; every lesson has ≥1 match; the 275 embedded `pyqs` are a subset (1–3 shown) of those real matches; `Practice` reads `subject`/`topic`/`microTopic` query params and filters exactly by all three (`useQuestions.ts:72-73`), so "Practice all N PYQs" does resolve to N questions (subject to H5 display defects).
- **Manifest/aggregate figures:** 1,288 total PYQs, 14,055 exam-ready minutes (manifest `minutes` equals `examReadyMinutes` for all 200; 234 h), 1–21 PYQs/topic; 27 lab assignments, 173 generic; 12 subjects; prereqs 3–7, steps 4–8; quick-check answer positions balanced (test passes).
- **Build/lazy split:** `npx tsc --noEmit` clean; Vite build clean; Learn routes are lazy and split into separate `LearnHub`/`Lesson` chunks (main bundle does not import lessons data); Suspense fallback present.
- **Progress core:** separate key `gate2027_v4_learn`, schema versioning, corrupt/newer-schema backup, in-memory fallback on failed localStorage, pure reducers idempotent, local-date streak logic, quiz accumulation, cross-tab handler — all 19 `learn.test.ts` cases pass. `markSeen` effect does not loop.
- **Data shape:** every lesson has all required teaching blocks, non-empty fields apart from the listed exceptions; `steps` 4–8, `prereqs` 3–7, `terms` etc.; quick-check shape valid (4 options, index 0–3, explanation non-empty, no leading `A)` options per the test); 12 subjects/subject icons resolve.
- **Labs edge safety:** no division-by-zero/infinite loop/array-bounds crash found in normal controls (details in M4); GraphLab steps clamp safely across algorithm switches; Recursion/PageReplacement index math clamps; Automata caps input at 24; Probability denominator non-zero; cache address clamped.
- **Reduced motion core:** CSS media query flattens 3D/nukes transitions (`index.css:184-195,226-233`); JS `matchMedia` hook disables autoplay and cursor transitions; controls remain usable; flat caption and `<details>` do not depend on 3D.
- **Responsive checks:** LearnHub grid collapses 1→2→3→4 columns; chips scroll horizontally; long PYQ text uses `break-anywhere`, formula `break-words`; wide lab tables/diagrams use `overflow-x-auto` with min widths; no obvious page-level horizontal overflow in the new pages.
- **No duplicate lessons/titles/quick-check stems/worked questions;** one repeated PYQ stem ("Which one … FALSE?") is a shared generic stem for two distinct questions, not duplicate content.

## Suggested fix order

1. **Regenerate/repair data** for H1–H5 (quick-check keys, worked examples, PYQ answers/placeholders/choice labels); add data assertions so these fail CI.
2. **Fix the two render tests** and docs (H6); rerun `npx tsc --noEmit`, `npx vitest run`, `npm run build`.
3. **Code fixes:** Lesson reset/key + instant scroll (M1–M2), ConceptBoard (M3), Probability/PageReplacement/Cache edge bugs + lab assignment (M4), progress robustness (M5), a11y (M6), error boundary (M7).
