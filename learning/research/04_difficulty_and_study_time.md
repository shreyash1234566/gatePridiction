# Difficulty and Study-Time Model for the @200 GATE CS 2027 Micro-Topics

**Status.** A transparent feature-based rubric for the 200 highest-ranked active micro-topics. It is a *construct-definition and prioritisation aid*, not a calibrated estimate of candidate success; difficulty is norm-referenced to this @200 cohort. Basis: `Q.json` (1,690 rows) joined to `elite_predictions_2027.json` on `concept_id == id`. The @200 contain 1,288 tagged rows (n = 1–21, median 5; 37 topics have n < 4).

## 1. Two different difficulties

- **Learn Difficulty (L, 1–5)** asks: *how much new schema, prerequisite knowledge and worked practice does a beginner need to reach a first competent understanding?* It is about first acquisition: understanding the idea, following and then producing a solution.
- **Exam Difficulty (E, 1–5)** asks: *conditional on the topic appearing, how hard is it to convert that understanding into marks in GATE conditions?* It includes multi-step demand, response construction, mark stakes and how predictable/stable the topic's pattern is.

**Recursion** (rank 1) is L5/E2: call-stack tracing is slow to learn, but 21 stable PYQs, 79% NAT and no MSQ give abundant practice. **Rice's theorem** is L4/E5: the statement is short, but recent/possible MSQ and 2-mark applications make it easy to lose marks. Neither score includes `expected_marks`, `p_my_shift` or rank: yield is a separate priority axis. High yield must not be displayed as "hard".

## 2. Measurement frame and GATE stakes

For an item, classical test theory gives difficulty \(p_j=\Pr(\text{correct})\) and discrimination (item–total point-biserial). In IRT, Rasch is \(\Pr(X_{ij}=1)=\operatorname{logit}^{-1}(\theta_i-b_j)\); 2PL adds \(a_j\), with information \(a_j^2P(1-P)\). These are **not estimable here**: no candidate × item response matrix exists, each topic has only 1–21 items (1–2 per year across 26 non-equated papers), and topic aggregates mix heterogeneous items. Keyword scores are not p-values, and 1–21 occurrences are not 21 examinees.

We borrow that pooling logic now: shrink each raw topic score to its subject prior with \(\kappa=2\) pseudo-topics (Section 4). This regularises a feature composite, not a fitted psychometric model; 37 topics are flagged **provisional**.

GATE CS is 65 questions / 100 marks / 180 minutes, **2.77 min/question** on average. One- and 2-mark items double reward and stakes. Under the usual scheme, a 1-mark MCQ loses 1/3 for wrong and a 2-mark MCQ 2/3; NAT has no negative marking; MSQ uses partial credit/no-negative recently—verify the actual paper instructions, since the 2026 rows in `Q.json` contain MSQ penalties unlike earlier years. Blind guessing on a four-option MCQ has expected value 0 under both penalties; elimination, confidence and time drive difficulty. NAT demands exact numerical production; MSQ demands option-by-option judgement. These demands and 2-mark share enter \(F\), not an arbitrary penalty.

**Elo-style calibration, once outcome data exist.** Seed \(R_i^0=400+8\,EDI_i\) (400–1200 scale). For learner ability \(A_u\), expected success is \(E_{ui}=1/(1+10^{(R_i-A_u)/400})\). After item \(q\), update \(R_i \leftarrow R_i + 16\,m_q(s_q-E_{ui})\), with \(m_q\in\{1,2\}\) and \(s_q=\mathrm{clip}(\text{raw score}_q/m_q,0,1)\) (0 for a wrong MCQ, partial fraction for MSQ). Doubling \(m_q\) counts a 2-mark item twice; clipping handles negative scores. This is future calibration only.

## 3. Feature construction

For topic \(i\): \(n_i=\text{hist\_questions}_i\), \(s2_i=\text{hist\_marks}_i/n_i-1\) (share of 2-mark items), and \(m_i,t_i\) are `pct_msq/100`, `pct_nat/100` (forecast shares; smoothed for small n).

**Cognitive demand \(D_i\)** is the mean of item scores \(d_q\in[0,1]\). Take the highest-priority cue family, then apply floors and bonuses:

| Cue family (examples) | Bloom / Webb DoK target | Base \(b_q\) |
|---|---|---:|
| define, state, list, identify, match, called, role | Remember–Understand / 1 | 0.10 |
| No cue matched | Understand / 2 (default) | 0.20 |
| compute, find, determine, trace, output, number of, value, probability, matrix/eigen | Apply / 2 | 0.35 |
| prove, derive, compare, why, minimum/maximum, optimal, undecidable, regular/CFL, recursion/call-stack, "which statements are true/correct" | Analyse–Evaluate / 3 | 0.55 |
| design, construct, propose, synthesise, give/write an algorithm | Create / 4 | 0.70 |

Floors: code or formal mathematical notation raises \(b_q\) to at least 0.35; multi-statement or true/false evaluation wording, or MSQ, raises it to at least 0.55. Then

\[
d_q=\min\!\left(1,\; b_q+0.08(I_{\text{code}}+I_{\text{MSQ}}+I_{\text{formal/multi}})+0.05(I_{\text{NAT}}+I_{2\text{-mark}}+I_{\text{long}})\right),
\]

where `long` means >300 characters. This ordinal rubric is not a validated six-level Bloom classifier; "why" triggers evaluation. It is a heuristic proxy for cognitive demand: code tracing, formal notation and selecting all true options are multi-step/DoK-3 signals.

**Concept load \(C_i\)** proxies breadth, not depth: \(f_i\) counts comma/semicolon/slash/ampersand/"and" chunks in `micro_topic`; \(w_i\) is its non-stopword token count. \(C_i=\min(1,(f_i-1)/4+w_i/40)\). It counts named sub-skills, not actual prerequisites—a limitation.

**Format/stakes \(F_i\)** uses the forecast mix and 2-mark share:

\[
F_i=\min\!\left(1,\max\!\left(0,\frac{0.45s2_i+0.30m_i+0.25t_i}{0.75}\right)\right).
\]

\(F=0\) for an all-1-mark-MCQ topic; all-2-mark-MSQ approaches 1. Weights are transparent judgement, not regression estimates.

**Unpredictability \(V_i\)** uses target year 2027, age \(=\max(0,2027-\text{last\_seen})\) and frequency:

\[
V_i=\min\!\left(1,\;0.40\,\mathbf{1}[\text{trend}\ne\text{Stable}]+0.20\,\frac{\min(\text{age},10)}{10}+0.40\left(1-\frac{\ln(1+n_i)}{\ln 22}\right)\right).
\]

Frequency is not difficulty: \(V\) gives a small penalty only for thin, stale or unstable evidence (n=21 gives zero frequency term; n=1 gives 0.776).

## 4. Scores, pooling and rounding

\[
LD^{raw}_i=100(0.70D_i+0.20C_i+0.10s2_i),\qquad
ED^{raw}_i=100(0.55D_i+0.30F_i+0.15V_i).
\]

Let \(\mu_{LD,s}\), \(\mu_{ED,s}\) be the mean raw scores of the 200 topics in subject \(s(i)\). Empirical-Bayes-style pooling with \(\kappa=2\):

\[
LD^*_i=\frac{n_iLD^{raw}_i+2\mu_{LD,s(i)}}{n_i+2},\qquad
ED^*_i=\frac{n_iED^{raw}_i+2\mu_{ED,s(i)}}{n_i+2}.
\]

Convert each pooled score to a percentile within the 200: \(P_i=100\,(\#\{j:S^*_j<S^*_i\}+0.5\#\{j:S^*_j=S^*_i\})/200\), rounded to the nearest integer. Then \(L_i=\min(5,1+\lfloor P^{LD}_i/20\rfloor)\), and similarly \(E_i\). Bands: **1 = 0–19 (Light), 2 = 20–39 (Moderate), 3 = 40–59 (Substantial), 4 = 60–79 (Hard), 5 = 80–100 (Very hard)**. This is a cohort quintile, not an absolute pass rate. Each grade contains about 40 topics (actual 39–41). Compute at full precision; round \(d_q,D,C,F,V\) to 3 decimals for display, raw scores to 1 decimal, percentiles to integers.

**Worked example: Common Subexpression Elimination (CSE), rank 198.** n=2; both 2-mark MCQs; forecast mix 82.5% MCQ / 6.0% MSQ / 11.5% NAT; `expected_marks` 0.179, `p_my_shift` 9.6, last seen 2026, Rising. Item demand: 0.73 (2021: 0.55 + 0.08 code + 0.05 2-mark + 0.05 long) and 0.76 (2026: 0.55 + 0.08 code + 0.08 formal/multi + 0.05 2-mark) → \(D=0.745\). Label has one chunk and 4 content words → \(C=0.10\). \(s2=1\), \(F=(0.45+0.30(0.06)+0.25(0.115))/0.75=0.6623\). age=1, Rising, n=2 → \(V=0.678\). Thus \(LD^{raw}=64.15\), \(ED^{raw}=71.01\). Compiler Design priors are 56.55 and 57.74, so \(LD^*=(2(64.15)+2(56.55))/4=60.35\), \(ED^*=(2(71.01)+2(57.74))/4=64.37\). Percentiles 77 and 86 → **L4/E5**. Time: \(20+0.60(77)+0.40(86)=100.6\) → **100 min**.

Other results: Role of Lexical Analyzer L1/E1; Eigenvalues L2/E2; Conditional Probability L3/E3; Sample-Space Probability L4/E3; Undecidability Proofs L5/E5; Rice's Theorem L4/E5; Dynamic Programming L5/E5; Recursion L5/E2; Matrix Chain Multiplication L5/E5.

## 5. Study-time estimator and the 55-day plan

\[
B_i=\mathrm{clip}\!\left(5\operatorname{round}\!\left(\frac{20+0.60P^{LD}_i+0.40P^{ED}_i}{5}\right),30,120\right).
\]

Then budget **50% first pass, 25% retrieval practice, 25% PYQ drilling**: e.g. CSE 100 → 50/25/25 min; a 30-min topic → 15/10/5. Round parts to nearest 5 min and put the remainder in PYQ. First pass includes the micro-lesson, prerequisite refresh and worked examples (not just a 15-minute card). Retrieval is total across at least three spaced contacts (Day 1, 3 and 7–14), not one cram; PYQ includes attempting and reviewing tagged items, not re-teaching. Add 15–20% for a true beginner's errors and reviews.

Across @200: mean **70.6 min/topic** (median 70; range 30–120); total **14,115 min = 235.3 h** = **4.28 h/day for 55 days**, before buffer (~4.9 h/day with 15%). At 2 h/day (~110 h) a beginner can cover only about the top 90 topics; at 3 h/day (~165 h), about 135. For comparison, top 100 costs 119 h and covers 48.9 of the 71.83 forecast marks; top 150 costs 179 h (61.7 marks); all 200 cost 235 h. The 55-day @200 plan is therefore a full-time beginner plan. If time is limited, cut by **expected marks per hour**, not by difficulty rating; L and E allocate time *within* the chosen set.

## 6. Validation without student data

1. **Inter-rater check (to run):** two raters independently assign L and E to a stratified 30-topic sample using only the definitions and evidence; target quadratic weighted κ ≥ 0.60 and no systematic subject bias; adjudicate disagreements. No inter-rater statistic is claimed here—only the protocol.
2. **Face validity:** a pre-specified hard group (undecidability/reductions, pumping, DP, matrix-chain, CSE/liveness) averages L=4.56, E=4.67; five probability topics average L=3.2, E=3.2; eight recall-heavy basics average L=1.5, E=1.25. This is an expert-judgement check, not external validation. Known misses: broad labels can overrate list-heavy topics (Set Operations L5), and short labels can underrate prerequisite-heavy ones (Bottom-Up Shift-Reduce Parsing L1). Expert override should be expected.
3. **Sensitivity:** moving \(\pm0.10\) weight between \(D\) and \(C\)/\(s2\) (or \(D\) and \(F\)/\(V\)) gives Spearman ρ ≥ 0.945 for L and ≥ 0.985 for E, with most grades unchanged and at most 2 bands moved. Removing shrinkage changes 34 of 400 labels and moves at most 3 bands. The ordering is fairly stable; review borderline topics.

**Limits.** There are no response data, so true item difficulty, discrimination, p-values, time-on-task and learning gains are unobserved. Label facets are not prerequisites; keyword matching misses formal/visual items and is English-biased. One cohort percentile is not a universal standard; shared questions count in each tagged topic; 37 topics rest on <4 PYQs. Use these badges to sort and set budgets, never to tell a learner they will fail.

## 7. What the lesson page should display

Use plain labels and round numbers; keep yield separate from difficulty:

| Field (JSON key) | Example (CSE) | Display rule |
|---|---|---|
| `learn_difficulty` | `{level:4,label:"Hard",percentile:77}` | Badge "Learn 4/5 · Hard"; tooltip "first-time effort" |
| `exam_difficulty` | `{level:5,label:"Very hard",percentile:86}` | Badge "Exam 5/5 · Very hard"; "under time, conditional on appearing" |
| `difficulty_note` | "Takes time to learn and is tricky under time." | Auto-text from L−E: ≥2 "slow to learn, predictable once drilled"; ≤−2 "quick to learn, risky under time"; else aligned |
| `exam_ready_minutes` | 100 | "≈100 min to exam-ready" |
| `time_split_minutes` | `{first_pass:50,retrieval:25,pyq:25}` | "50 learn · 25 retrieve · 25 PYQs; spread over ≥3 sessions" |
| `what_gate_expects` | `{hist_questions:2,expected_marks:0.179,p_my_shift:9.6,two_mark_pct:100,last_seen:2026,trend:"Rising"}` | "2 PYQs; forecast 0.18 marks; 9.6% chance in your shift; 100% two-mark" |
| `question_types` | `{mcq_pct:82.5,msq_pct:6.0,nat_pct:11.5}` | Small bar; label **forecast mix**; add "both past items were 2-mark MCQ" when history differs |
| `depth` | `{subskills:[...],subskill_count:1,step_depth:3,prereq_depth:3,prereq_chips:["control-flow graphs","available expressions"]}` | "1 sub-skill · up to 3 linked steps · 2 refreshers"; `step_depth=1+floor(3D)`; `prereq_depth`/chips are curated by an expert (1=school basics, 4=proof-heavy), not inferred from label length |
| `evidence` | `{n_pyq:2,provisional:true,note:"2 PYQs only"}` | Show "Provisional" chip when n<4; always show n and last seen |
| `first_action`, `mastery_check` | "Trace one CSE pass; mark redundant expressions." / "Solve both PYQs unaided." | One concrete start and one pass/fail check per topic |

Keep `rank`, `expected_marks`, `p_my_shift` in a separate **Yield** chip; never merge them into difficulty badges. Avoid raw 0–100 composites, false precision and "easy" for E1 (use *Light*). Header: **"Learn 4/5 · Exam 5/5 · ≈100 min — 2 PYQs, both 2-mark; forecast 0.18 marks."** Subtitle: *"Identify redundant expressions and count the surviving operations; refresher: available expressions."*

*References:* Anderson & Krathwohl (2001) revised Bloom; Webb (2002) DoK; Lord (1980), Rasch (1960), Hambleton & Swaminathan (1985) CTT/IRT; Efron & Morris (1975) empirical Bayes; Elo (1978) ratings.
