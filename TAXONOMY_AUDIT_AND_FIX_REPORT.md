# Taxonomy Audit & Lossless Atomic Micro-Topic Fix Report (v3)

- **Date:** 2026-12-12
- **Backup of Previous v1 Taxonomy:** [golden_taxonomy_v1_backup.json](file:///e:/GATE%20PRIDICTION/golden_taxonomy_v1_backup.json)
- **Updated Canonical Atomic Taxonomy (v3):** [golden_taxonomy.json](file:///e:/GATE%20PRIDICTION/golden_taxonomy.json)
- **Companion Metadata + `skill_group` Roll-Up (v3):** [taxonomy_metadata.json](file:///e:/GATE%20PRIDICTION/taxonomy_metadata.json)
- **Parent Roadmap:** [FIRST_PLAN.md](file:///e:/GATE%20PRIDICTION/FIRST_PLAN.md)

---

## 1. Mathematical Proof: Why v2 (244 Umbrella Buckets) Was Rejected for v3 (529 Atomic Micro-Topics + 214 `skill_group` Roll-Ups)

Let $Z_{\text{atomic}}$ be the exact micro-topic a question tests (e.g., `2's Complement Representation` or `Bayes' Theorem`), and let $Z_{\text{bundle}} = f(Z_{\text{atomic}})$ be a merged umbrella bucket (e.g., `"Latches and Flip-Flops (SR, D, JK, T)"`).

1. **Irreversible Information Loss (Data Processing Inequality / Conditional Entropy):**
   When $Z_{\text{bundle}}$ merges $m > 1$ distinct atomic concepts into one stored string in `Q.json`:
   $$H(Z_{\text{atomic}} \mid Z_{\text{bundle}}) > 0$$
   Once `Q.json` is labeled using $Z_{\text{bundle}}$, you **cannot recover** whether a question tested `T Flip-Flop` vs. `D Flip-Flop` or `Dijkstra` vs. `Floyd-Warshall` without re-reading every question from scratch. That violates the primary requirement: knowing the **exact** topic and micro-topic each question came from.

2. **Lossless Deterministic Roll-Up (`Atomic First, Shrinkage Second`):**
   If we store exact atomic micro-topics $Z_{\text{atomic}}$ in [golden_taxonomy.json](file:///e:/GATE%20PRIDICTION/golden_taxonomy.json) ($K_{\text{atomic}} = 529$) and define a deterministic many-to-one mapping $g : Z_{\text{atomic}} \to Z_{\text{group}}$ in [taxonomy_metadata.json](file:///e:/GATE%20PRIDICTION/taxonomy_metadata.json) ($K_{\text{group}} = 214$):
   $$H(Z_{\text{group}} \mid Z_{\text{atomic}}) = 0$$
   - **Zero information loss:** Every question keeps its exact atomic micro-topic label.
   - **Better prediction via James–Stein / Hierarchical Empirical-Bayes shrinkage:** During forecasting, the model first estimates stable rates at the `skill_group` level ($K_{\text{group}} = 214$, $\bar{\lambda} = 65/214 = \mathbf{0.304}$, $\sqrt{K/1556} = \mathbf{0.371}$), then shrinks atomic micro-topic shares inside each `skill_group` toward their group distribution.

---

## 2. Before vs. After Summary (v1 → v3)

| Metric | v1 (`golden_taxonomy_v1_backup.json`) | v3 (`golden_taxonomy.json` + `taxonomy_metadata.json`) | Impact |
|---|---:|---:|---|
| **Subjects** | 14 | **14** | Preserves all `audit_pipeline` subject keys & historical compatibility |
| **Topics** | 97 | **89** | Removes bloated/redundant topic splits while keeping crisp syllabus topics |
| **Atomic Micro-Topics ($K_{\text{atomic}}$)** | 622 *(noisy)* | **529** *(496 active 2027 + 7 dropped in 2027 + 26 historical)* | 100% atomic single-skill coverage; zero true synonym duplicates |
| **Prediction `skill_group`s ($K_{\text{group}}$)** | 86 *(over-collapsed in `canonical_taxonomy.json`)* | **214** *(in `taxonomy_metadata.json`)* | Eliminates 71% single-concept collapse; $\bar{\lambda}_{\text{group}} = 0.304$, $\sqrt{K/1556} = 0.371$ |
| **`audit.taxonomy_issues` Pairs** | 16 *(mostly real synonym collisions)* | **6** *(0 true synonyms; all 6 are distinct GATE skills)* | Verified zero duplicate micro-topics |
| **Compact Catalog Size** | 39,592 bytes | **38,155 bytes** | And **~250 tokens** per question under 3-Stage Hierarchical Routing |

### Note on the 6 Pairs Flagged by `audit.taxonomy_issues()` (`sim >= 0.87`)
All 6 remaining pairs in v3 are **intentionally distinct atomic GATE concepts** (confirmed false positives of string-edit similarity, **not** duplicates):
1. `Bisection Method for Root Finding` ↔ `Secant Method for Root Finding` (`0.873`)
2. `Multiplexers (MUX)` ↔ `Demultiplexers (DEMUX)` (`0.882`)
3. `Finite State Machine (Mealy Model)` ↔ `Finite State Machine (Moore Model)` (`0.893`)
4. `1's Complement Representation` ↔ `2's Complement Representation` (`0.962`)
5. `Heap File Organization` ↔ `Hash File Organization` (`0.900`)
6. `Data Interpretation: Bar Charts` ↔ `Data Interpretation: Pie Charts` (`0.889`)

---

## 3. Defects Found & Fixed from v1 `golden_taxonomy.json`

Every v1 branch was audited against the official [CS_2027_Syllabus.pdf](file:///e:/GATE%20PRIDICTION/audit_pipeline/work/sources/CS_2027_Syllabus.pdf) (IIT Madras), [CS_2026_Syllabus.pdf](file:///e:/GATE%20PRIDICTION/audit_pipeline/work/sources/CS_2026_Syllabus.pdf) (IIT Guwahati), [GA_2027_Syllabus.pdf](file:///e:/GATE%20PRIDICTION/audit_pipeline/work/sources/GA_2027_Syllabus.pdf), and [historical_scope.json](file:///e:/GATE%20PRIDICTION/audit_pipeline/historical_scope.json).

### 3.1 True Synonym Duplicates & Redundant Overlaps Removed
- **Programming in C:** Merged `"Loops: for, while, do-while in C"` ↔ `"Loops in C: for, while, do-while"`, `"Structures in C"` ↔ `"Structures and Unions in C"`, and overlapping pointer/array variants into 18 clean atomic C micro-topics.
- **Data Structures:** Merged `"Stack Operations: Push, Pop, Peek"` ↔ `"Stack: Push, Pop, Peek Operations"`, `"Inorder, Preorder, Postorder Traversals"` ↔ `"Pre-order and Post-order Traversal"` ↔ `"Binary Tree Traversal: Inorder, Preorder, Postorder"`, `"Adjacency List Representation"` ↔ `"Graph Representation: Adjacency List"`, `"Complete Binary Tree"` ↔ `"Full Binary Tree and Complete Binary Tree"`, `"B+ Tree Insertion"` ↔ `"B+ Trees: Properties and Operations"`.
- **Digital Logic:** Merged `"Asynchronous Counters (Ripple Counters)"` ↔ `"Asynchronous (Ripple) Counters"`, `"State Diagram and State Table"` ↔ `"State Table and State Diagram"`, `"Overflow Detection"` ↔ `"Overflow Detection in Arithmetic"`.
- **Compiler Design:** Merged `"FIRST and FOLLOW Sets"` ↔ `"FOLLOW Sets"`, `"Left Recursion Removal"` ↔ `"Left Recursion Elimination"`, `"Parse Trees"` ↔ `"Parse Trees and Derivations"`, `"Activation Record (Stack Frame) Structure"` ↔ `"Activation Records (Stack Frames)"`, `"Static and Dynamic Scoping"` ↔ `"Dynamic Scoping"`, `"LR(0) Items and Canonical Collection"` ↔ `"LR(0) Parsing and Items"`, `"Syntax-Directed Translation Schemes (SDT)"` ↔ `"Translation Schemes"`, and overlapping `"Synthesized Attributes"` / `"Inherited Attributes"` pairs.
- **Databases, OS, CN, Math, GA:** Merged `"Relational Tuple Calculus"` ↔ `"Tuple Relational Calculus"`, `"Two-Phase Locking (2PL) Protocol"` ↔ `"Two-Phase Locking (2PL)"`, `"Deadlock in Transactions (Wait-for Graph)"` ↔ `"Deadlock in DBMS"`, `"SQL SELECT Queries"` ↔ `"SQL SELECT and FROM Clauses"`, `"ICMP Protocol"` ↔ `"ICMP Protocol and Ping"`, `"Stop-and-Wait ARQ"` ↔ `"Stop-and-Wait Protocol"`, `"Framing Techniques: Character Stuffing, Bit Stuffing"` ↔ `"Framing: Bit Stuffing and Byte Stuffing"`, `"Groups: Definition, Axioms, Properties, Abelian Groups"` ↔ `"Groups: Definition, Axioms, Properties"`, `"Independent and Dependent Events"` ↔ `"Independent Events"`, `"Set Theory in Aptitude (Venn Diagrams)"` ↔ `"Set Theory: Venn Diagrams (Aptitude)"`, `"Speed, Distance, and Time"` ↔ `"Time, Speed and Distance"`, `"Sequences and Series (AP, GP, HP)"` ↔ `"Sequences and Series (AP and GP)"`, `"Turing Machine: Definition and Computation"` ↔ `"Turing Machine: Definition and Components"`, `"Pipeline Forwarding (Data Bypassing)"` ↔ `"Data Forwarding (Bypassing)"`.

### 3.2 Misplaced Topics Corrected
- **`LU Decomposition`** moved from `Engineering Mathematics -> Numerical Methods (Historical CS)` back into active **`Engineering Mathematics -> Systems of Linear Equations`** (explicitly in GATE 2026 & 2027 Section 1 Linear Algebra).
- **`B+ Trees`** consolidated under **`Databases -> File Organization and Indexing`** instead of `Programming and Data Structures -> Trees and Binary Search Trees`.
- **`Huffman Coding`** moved from `Programming and Data Structures -> Trees` into **`Algorithms -> Algorithm Design: Greedy`**.
- **`Disk Structure & Disk I/O Scheduling (FCFS, SSTF, SCAN, C-SCAN, LOOK)`** moved out of `Operating Systems -> File Systems` into **`Operating Systems -> I/O Scheduling`** (matching official Section 8: *"CPU and I/O scheduling"*).
- **`Complexity Classes (P, NP, NP-Complete, NP-Hard, Cook-Levin)`** separated out of `Asymptotic Analysis` into **`Algorithms -> Computational Complexity (Historical CS)`**.
- **`Graph Traversals (BFS, DFS)` & `Hashing`** consolidated cleanly under `Algorithms` (`Graph Algorithms` and `Hashing`), while `Programming and Data Structures` retains `Graphs (Data Structures)` representations.
- **`DHCP Protocol`** moved out of `Application Layer` into **`Computer Networks -> IP Support Protocols (ARP, DHCP, ICMP)`**.
- **`CFL Pumping Lemma`** moved out of `Context-Free Grammars` into **`Theory of Computation -> Context-Free Languages`**.

### 3.3 Missing Official GATE 2026 / 2027 Atomic Micro-Topics Added
- **Engineering Math & Discrete Math:** `Mean Value Theorems (Rolle's, Lagrange, Cauchy)`, `Joint Probability Distributions, Covariance, and Correlation`, `Maxima, Minima, and Saddle Points (Multivariable)`, `Lattices (Bounded, Distributive, Complemented)`, `Pigeonhole Principle`, `Principle of Inclusion-Exclusion`, `Group Homomorphisms and Isomorphisms`, `Bijective Functions and Inverse Functions`, `Function Composition`, `Closure of Relations`.
- **Digital Logic & COA:** `Half Adder and Full Adder`, `Ripple-Carry Adder and Carry-Lookahead Adder (CLA)`, `Demultiplexers (DEMUX)`, `Magnitude Comparators and Code Converters`, `T Flip-Flop`, `Flip-Flop Excitation Tables and Conversions`, `Finite State Machine (Moore Model)`, `Memory Interfacing and Chip Address Decoding`, `Structural Hazards in Pipelining`, `Data Hazards (RAW, WAR, WAW)`, `Booth's Multiplication and Division Algorithms`, `Memory-Mapped I/O vs Isolated I/O`.
- **PDS & Algorithms:** `Multi-Dimensional Arrays (Row-Major and Column-Major Layout)`, `Sparse Matrix Representation`, `Adjacency Matrix Representation`, `Tree Reconstruction from Traversals`, `Linked List Cycle Detection and Middle-Element Algorithms`, `Build-Heap (O(n) Analysis) and Heapify`, `Big-O Notation (O)`, `Little-o and Little-omega Notations`, `Recurrence Relations and Master Theorem`, `Space Complexity Analysis`, `Insertion Sort`, `Linear-Time Sorting (Counting, Radix, Bucket Sort)`, `Sorting Stability and Comparison-Sort Lower Bound (Ω(n log n))`, `Collision Handling: Linear Probing`, `Collision Handling: Quadratic Probing`, `Order Statistics and Median Finding`, `Edit Distance`.
- **TOC & Compiler Design:** `Deterministic Pushdown Automata (DPDA) and DCFLs`, `Equivalence of Context-Free Grammars and Pushdown Automata`, `Greibach Normal Form (GNF)`, `Closure Properties of CFLs and DCFLs`, `Closure Properties of Recursive and RE Languages`, `Mealy and Moore Finite State Transducers`, `Countability and Cantor's Diagonalization`, `Left Factoring and Grammar Disambiguation`, `Shift-Reduce and Reduce-Reduce Conflicts`, `Intermediate Code Generation for Control Flow (Backpatching)`, `Constant Propagation (Data Flow Analysis)`.
- **OS, Databases, CN, GA:** `Inter-Process Communication: Pipes and Message Passing`, `Inter-Process Communication: Shared Memory`, `Monitors and Condition Variables`, `Classical Synchronization Problems`, `Software/Hardware Synchronization (Peterson/Test-and-Set)`, `Deadlock Prevention`, `Multi-Level and Inverted Page Tables`, `Clock (Second-Chance) Page Replacement`, `Belady's Anomaly`, `Thrashing and Working Set Model`, `ER-to-Relational Schema Mapping`, `Second Normal Form (2NF)`, `Dependency-Preserving Decomposition`, `B-Tree Indexing`, `Timestamp Ordering Protocol`, `Ethernet Bridging, Switching, and Spanning Tree Protocol`, `CSMA/CA`, `IP Forwarding and Longest Prefix Matching`, `TCP Congestion Control (Slow Start, Congestion Avoidance, Fast Recovery)`, `English Grammar: Tenses and Verb Forms`, `English Grammar: Adjectives, Adverbs, and Parts of Speech`, `Powers, Exponents, and Logarithms`, `Data Interpretation: 2D/3D Plots and Maps`, `Elementary Statistics and Venn Diagrams (Aptitude)`, `Syllogisms` / `Deductive and Inductive Logic`.

### 3.4 GATE 2027 Explicit Syllabus Status in `taxonomy_metadata.json`
- **`active_2027` (`496` atomic MTs):** Explicitly covered in GATE 2027 (`CS_2027_Syllabus.pdf` + `GA_2027_Syllabus.pdf`).
- **`dropped_in_2027` (`7` atomic MTs):** Present in GATE 2026 (`CS_2026_Syllabus.pdf`) but dropped from explicit GATE 2027 syllabus text — `Secondary Storage Organization (HDD and SSD)`, `ARP Protocol`, `ICMP Protocol and Ping`, `DHCP Protocol`, `UDP Protocol`, `Email Protocols (SMTP, POP3/IMAP, Architecture)`, `FTP Protocol`.
- **`historical_pre2020` (`26` atomic MTs):** Pre-2020 / 2015 GATE CS topics (`Numerical Methods (Historical CS)` [5], `Computational Complexity (Historical CS)` [3], `CSMA/CA & Wi-Fi` [1], `Token Ring` [1], `Network Security (Historical CS)` [3], `Information Systems and Software Engineering` [10], `Web Technologies` [3]).

---

## 4. Audit of Existing Labeling Agents (What Works vs. What Fails)

### 4.1 `audit_pipeline/` (Chrome Extension + `chrome_bridge.cjs` + `audit.py`)
- **Strengths:** Hides old `Q.json` labels (`audit.py:prompt()`), enforces exact `evidence_quotes` substring checks, locks manifest hashes, and already linked **193 visual-cue / reconstructed page PNGs** (`0` unresolved visual locators).
- **Bottlenecks:** Sending 3–5 blind browser tabs for 1,625 questions + 89 topics = **5,000+ browser chats**; extension halts before sending any question with a linked PNG because automated image attachment is not enabled.

### 4.2 `groq_audit_agent.py` (5 Groq API Keys Configured in `.env`)
- **Strengths:** Fast API throughput with 5-key rotation (`GROQ_API_KEY_1..5` verified present in `.env`) and atomic per-question checkpointing.
- **Failures in earlier Aug 18 run (`groq_validation_report.json`: 200/200 `blocked`):**
  - **Code crash:** Logged 200/200 `AttributeError: 'dict' object has no attribute 'lower'` when handling `APIStatusError.body` (a `isinstance(body_raw, str)` guard was later added at lines 295–297 of `groq_audit_agent.py`).
  - **413 TPM Limit:** Stuffing the entire taxonomy into every single prompt exceeded Groq's 8,000 TPM limit.
  - **Anchoring bias:** `make_prompt()` leaks `SOURCE LABEL (possibly wrong): ...` to the model.
  - **No multi-model voting & no vision:** Single model (`openai/gpt-oss-120b`) with no support for the 193 visual-cue PNGs.

---

## 5. Best Way to Fix All 1,625 Micro-Topics in `Q.json` (2-Stage Top-2-Subject + Escape-Hatch Routing)

1. **Tier 1 — Text Questions (~1,432 Qs) via 2-Stage Top-2-Subject + Escape-Hatch Blind Groq Classification:**
   - **Why not 3-Stage Hard Top-1 or TF-IDF Pre-Filter:** Empirical testing on the 200-Q [gold_set_labeled.json](file:///e:/GATE%20PRIDICTION/gold_set_labeled.json) showed `6.5%` cross-subject boundary ambiguity (`13/200` cases) and only `91.5%` Top-3 recall from zero-LLM TF-IDF (`8.5%` lock-out). Hard Top-1 Stage A routing compounds boundary errors and takes $3\times$ API calls.
   - **Stage 1 (Top-2 Subject Router, ~150 tokens):** Blind LLM reads the question + choices (old `Q.json` labels hidden) and selects the **Top-2 plausible Subjects** out of `14`.
   - **Stage 2 (Joint Atomic Micro-Topic Selector, ~815 catalog tokens):** Blind LLM sees the full `Topic → Atomic Micro-Topic` subtree for **BOTH Top-2 Subjects** plus an `outside_shortlist` escape flag (triggers full-catalog fallback if neither subject fits), returning an exact `id`, `tested_skill`, and substring `evidence_quotes`.
   - Run **2 independent blind Groq models** using the 5 configured `.env` keys; calibrate first on the 200-question [gold_set_labeled.json](file:///e:/GATE%20PRIDICTION/gold_set_labeled.json) (remapped to v3 atomic paths) to verify $\ge 95\%$ agreement. Auto-accept unanimous validated matches (~80–85%).

2. **Tier 2 — Disagreements & Abstentions (~15–20% ≈ 220–280 Qs) via Browser Ensemble:**
   - Escalate **only** disagreements / `taxonomy_gap` / `ambiguous` records to the browser ensemble (`web_chatgpt` / `web_deepseek` / `web_claude`) via `audit_pipeline/`. Cuts browser chats from **5,300+ down to ~500** (>10× speedup).

3. **Tier 3 — Visual-Cue PNGs (193 Qs) + 69 Blank Records + 2017 Set 2 Draft (65 Qs):**
   - Route the 193 records with linked PNGs in `assets/source_pages/` (including the 65 blank 2016 Set 1 reconstructions) through a **vision-capable model** receiving the actual page PNG.
   - Verify the 65 draft records in `audit_pipeline/work/reconstruction/GATE_CS_2017_2_candidates.json` against their page PNGs before insertion.
   - Aggregate all votes through `audit_pipeline/audit.py report` and publish to `Q_audited.json` without overwriting raw backups (`Q_original_backup.json`).
