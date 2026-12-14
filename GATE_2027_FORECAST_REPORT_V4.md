# GATE CS 2027 Atomic Micro-Topic Forecast & Study ROI Report (v4)

- **Model:** `v4_MultiResolution_BMA_PitmanYor_SemanticCredibility_SplitMoM`
- **Learned Multi-Resolution BMA Weights (`1L, 2L, 3L, 4L`):** `[19.4%, 23.3%, 22.6%, 34.8%]` (fitted strictly on `< 2027` CBT papers from symmetric `[25%, 25%, 25%, 25%]` prior)
- **Active Syllabus Universe:** `496` atomic micro-topics across `12` subjects, `78` topics, and `201` skill groups
- **Exact Conservation Check:** `65.00` questions (`10.00` GA + `55.00` CS) | `100.00` marks (`15.00` GA + `85.00` CS)
- **Split-Section Underdispersion Calibration:** `k_GA = 4.130`, `k_CS = 1.536` -> forecast `E[unique MTs] = 61.76` (`8.84` GA + `52.91` CS)

## 1. Cumulative Expected Yield by Study Budget

| Top-K Atomic MTs | Expected Qs Covered | Expected Q-Cov (%) | Expected Marks Covered (/ 100) |
|---:|---:|---:|---:|
| Top **20** | 10.17 / 65 | 15.64% | **16.52** |
| Top **40** | 17.13 / 65 | 26.35% | **27.08** |
| Top **65** | 23.75 / 65 | 36.54% | **37.41** |
| Top **100** | 31.16 / 65 | 47.93% | **48.86** |
| Top **150** | 39.54 / 65 | 60.83% | **61.68** |
| Top **160** | 40.98 / 65 | 63.05% | **63.89** |
| Top **200** | 46.21 / 65 | 71.10% | **71.83** |
| Top **496** | 65.00 / 65 | 100.00% | **100.00** |

## 2. Subject Quota & Marks Forecast (`12` Active Subjects)

| Section | Subject | Active MTs | Expected Qs | Expected Marks |
|---|---|---:|---:|---:|
| GA | General Aptitude | 45 | 10.00 | **15.00** |
| CS | Programming and Data Structures | 50 | 6.49 | **9.93** |
| CS | Operating Systems | 51 | 5.35 | **8.71** |
| CS | Computer Organization and Architecture | 35 | 4.97 | **8.08** |
| CS | Engineering Mathematics | 37 | 5.49 | **7.91** |
| CS | Algorithms | 44 | 5.09 | **7.89** |
| CS | Databases | 46 | 4.86 | **7.50** |
| CS | Theory of Computation | 32 | 4.78 | **7.48** |
| CS | Computer Networks | 37 | 4.77 | **7.48** |
| CS | Discrete Mathematics | 42 | 4.81 | **7.38** |
| CS | Digital Logic | 41 | 4.52 | **6.72** |
| CS | Compiler Design | 36 | 3.86 | **5.91** |

## 3. Tier 1 — High-Probability Core (Top 40 Atomic Micro-Topics by Expected Marks)

| Rank | Subject | Atomic Micro-Topic | E[Marks] | E[Q] | P(My Shift) | P(Either Shift) | Profile (MCQ/MSQ/NAT) | Last Seen |
|---:|---|---|---:|---:|---:|---:|---|---:|
| 1 | Programming and Data Structures | Recursion: Base Case, Recursive Case, and Call Stack Tracing | **1.24** | 0.700 | **60.7%** | 84.6% | 20/2/79 | 2026 |
| 2 | General Aptitude | Logical Puzzles, Seating Arrangements, and Blood Relations | **1.11** | 0.642 | **50.2%** | 75.2% | 100/0/0 | 2026 |
| 3 | Computer Organization and Architecture | Pipeline Speedup, Throughput, and CPI Analysis | **1.09** | 0.580 | **51.7%** | 76.7% | 6/6/88 | 2026 |
| 4 | Computer Organization and Architecture | Cache Block Size and Tag/Index/Offset Sizing | **1.08** | 0.620 | **54.8%** | 79.6% | 43/10/47 | 2026 |
| 5 | Algorithms | Kruskal's Algorithm (Minimum Spanning Tree) | **1.05** | 0.582 | **51.9%** | 76.8% | 30/33/37 | 2026 |
| 6 | Engineering Mathematics | Eigenvalues and Eigenvectors | **0.94** | 0.622 | **55.0%** | 79.7% | 55/20/25 | 2026 |
| 7 | General Aptitude | Permutations, Combinations, and Probability (Aptitude) | **0.92** | 0.548 | **44.5%** | 69.2% | 100/0/0 | 2026 |
| 8 | General Aptitude | Reading Comprehension | **0.91** | 0.492 | **40.8%** | 64.9% | 100/0/0 | 2026 |
| 9 | Theory of Computation | Regular Expressions: Syntax, Identities, and Equivalence with FA | **0.85** | 0.554 | **49.7%** | 74.7% | 54/25/21 | 2025 |
| 10 | General Aptitude | Algebra: Linear and Quadratic Equations | **0.83** | 0.574 | **46.1%** | 71.0% | 100/0/0 | 2026 |
| 11 | General Aptitude | Deductive and Inductive Logic (Statements and Inferences) | **0.73** | 0.443 | **37.4%** | 60.9% | 100/0/0 | 2026 |
| 12 | Theory of Computation | Context-Free Grammar (CFG): Definition, Derivations, and Parse Trees | **0.69** | 0.415 | **38.3%** | 62.0% | 36/58/6 | 2026 |
| 13 | Computer Organization and Architecture | Instruction Formats and Expanding Opcodes | **0.68** | 0.401 | **37.2%** | 60.5% | 43/18/39 | 2026 |
| 14 | Theory of Computation | Deterministic Finite Automata (DFA): Definition and Language Acceptance | **0.68** | 0.391 | **36.3%** | 59.5% | 25/35/40 | 2026 |
| 15 | Databases | Conflict Serializability and Precedence Graphs | **0.68** | 0.389 | **36.1%** | 59.2% | 62/34/4 | 2026 |
| 16 | Computer Organization and Architecture | Cache Hit Rate, Miss Rate, and AMAT | **0.66** | 0.392 | **36.4%** | 59.5% | 16/12/72 | 2025 |
| 17 | Programming and Data Structures | Pointers and Pointer Arithmetic in C | **0.63** | 0.399 | **37.0%** | 60.3% | 49/5/45 | 2026 |
| 18 | Programming and Data Structures | Scope, Lifetime, and Storage Classes (auto, static, extern, register) | **0.59** | 0.424 | **39.1%** | 62.9% | 42/6/52 | 2026 |
| 19 | Digital Logic | IEEE 754 Floating-Point Representation (Single and Double Precision) | **0.59** | 0.404 | **37.4%** | 60.9% | 53/20/27 | 2026 |
| 20 | Engineering Mathematics | Conditional Probability and Law of Total Probability | **0.58** | 0.354 | **33.1%** | 55.2% | 42/9/48 | 2026 |
| 21 | Computer Networks | IPv4 Fragmentation and Reassembly | **0.58** | 0.360 | **33.6%** | 55.9% | 25/39/36 | 2025 |
| 22 | Digital Logic | Karnaugh Map (K-Map) Minimization | **0.58** | 0.306 | **28.9%** | 49.5% | 40/39/21 | 2026 |
| 23 | Engineering Mathematics | Sample Space, Events, and Classical Probability | **0.57** | 0.372 | **34.7%** | 57.4% | 34/25/41 | 2025 |
| 24 | Algorithms | Depth-First Search (DFS) and Edge Classification | **0.57** | 0.332 | **31.2%** | 52.7% | 13/66/21 | 2026 |
| 25 | General Aptitude | Vocabulary: Words in Context, Synonyms, and Antonyms | **0.56** | 0.525 | **43.0%** | 67.5% | 100/0/0 | 2026 |
| 26 | Engineering Mathematics | Expectation, Variance, and Moments | **0.56** | 0.318 | **30.0%** | 51.0% | 47/5/48 | 2026 |
| 27 | Algorithms | Recurrence Relations and Master Theorem | **0.56** | 0.395 | **36.6%** | 59.8% | 78/19/3 | 2026 |
| 28 | Programming and Data Structures | Loops in C (for, while, do-while) | **0.55** | 0.339 | **31.8%** | 53.5% | 49/18/33 | 2025 |
| 29 | Digital Logic | Synchronous Counters | **0.54** | 0.309 | **29.2%** | 49.8% | 73/9/18 | 2026 |
| 30 | Programming and Data Structures | Binary Search Tree (BST): Properties and Search/Height Analysis | **0.54** | 0.368 | **34.3%** | 56.9% | 41/29/30 | 2026 |
| 31 | Compiler Design | Live Variable Analysis and Register Allocation by Graph Coloring | **0.52** | 0.296 | **28.0%** | 48.2% | 87/4/9 | 2026 |
| 32 | Programming and Data Structures | Min-Heap and Max-Heap Properties and Array Indexing | **0.52** | 0.363 | **33.9%** | 56.4% | 60/17/23 | 2026 |
| 33 | General Aptitude | Mensuration: Area, Perimeter, Surface Area, and Volume | **0.51** | 0.302 | **26.9%** | 46.5% | 100/0/0 | 2025 |
| 34 | General Aptitude | Paper Folding and Cutting | **0.50** | 0.319 | **28.2%** | 48.5% | 100/0/0 | 2025 |
| 35 | Engineering Mathematics | Definite Integrals and Properties | **0.50** | 0.395 | **36.7%** | 59.9% | 46/24/30 | 2026 |
| 36 | General Aptitude | Shape Assembly and Grouping | **0.49** | 0.332 | **29.2%** | 49.9% | 100/0/0 | 2026 |
| 37 | Operating Systems | Semaphores (Binary, Counting, Wait/Signal) | **0.49** | 0.268 | **25.5%** | 44.6% | 42/49/9 | 2026 |
| 38 | Discrete Mathematics | Graph Fundamentals: Vertices, Edges, and Special Graphs | **0.48** | 0.257 | **24.5%** | 43.0% | 35/51/14 | 2026 |
| 39 | General Aptitude | Sentence Completion and Fill in the Blanks | **0.48** | 0.448 | **37.7%** | 61.2% | 100/0/0 | 2025 |
| 40 | Theory of Computation | Closure Properties of Regular Languages | **0.47** | 0.329 | **31.0%** | 52.4% | 32/63/5 | 2026 |

## 4. Top 30 Skill Groups (Roll-Up Layer)

| Rank | Subject | Skill Group | Active MTs | E[Qs] | E[Marks] | P(>=1 My Shift) | Leading Atomic MTs |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | Computer Organization and Architecture | Cache Mapping & Tag Sizing | 4 | 0.93 | **1.65** | 67.4% | Cache Block Size and Tag/Index/Offset Sizing (54.8% | 1.08m); Direct Mapped Cache (14.9% | 0.28m) |
| 2 | Computer Organization and Architecture | Pipeline Stages, Speedup & CPI | 2 | 0.71 | **1.32** | 57.7% | Pipeline Speedup, Throughput, and CPI Analysis (51.7% | 1.09m); Instruction Pipelining: Concept and Stages (12.4% | 0.23m) |
| 3 | Programming and Data Structures | Recursion & Call Stack | 2 | 0.75 | **1.32** | 62.6% | Recursion: Base Case, Recursive Case, and Call Stack Tracing (60.7% | 1.24m); Tail Recursion (4.6% | 0.08m) |
| 4 | General Aptitude | Counting, Probability & Statistics (GA) | 2 | 0.77 | **1.27** | 55.8% | Permutations, Combinations, and Probability (Aptitude) (44.5% | 0.92m); Elementary Statistics and Venn Diagrams (Aptitude) (20.5% | 0.35m) |
| 5 | General Aptitude | Vocabulary, Idioms & Verbal Analogies | 3 | 1.07 | **1.22** | 67.8% | Vocabulary: Words in Context, Synonyms, and Antonyms (43.0% | 0.56m); Verbal Analogies (34.1% | 0.46m) |
| 6 | Digital Logic | Boolean Algebra & Canonical Forms | 4 | 0.85 | **1.22** | 60.4% | Boolean Algebra Axioms, Identities, and Duality (27.6% | 0.40m); Algebraic Boolean Function Simplification (27.0% | 0.38m) |
| 7 | Algorithms | Minimum Spanning Trees | 2 | 0.66 | **1.18** | 55.4% | Kruskal's Algorithm (Minimum Spanning Tree) (51.9% | 1.05m); Prim's Algorithm (Minimum Spanning Tree) (7.2% | 0.13m) |
| 8 | General Aptitude | Reading Comprehension & Narrative Sequencing | 2 | 0.61 | **1.12** | 47.3% | Reading Comprehension (40.8% | 0.91m); Narrative Sequencing and Paragraph Coherence (11.1% | 0.21m) |
| 9 | Engineering Mathematics | Eigenvalues, Diagonalization & Cayley-Hamilton | 3 | 0.74 | **1.11** | 60.1% | Eigenvalues and Eigenvectors (55.0% | 0.94m); Diagonalization of Matrices (6.0% | 0.09m) |
| 10 | General Aptitude | Logical Puzzles & Blood Relations | 1 | 0.64 | **1.11** | 50.2% | Logical Puzzles, Seating Arrangements, and Blood Relations (50.2% | 1.11m) |
| 11 | General Aptitude | Data Interpretation | 5 | 0.62 | **1.09** | 47.0% | Data Interpretation: 2D/3D Plots and Maps (16.1% | 0.28m); Data Interpretation: Line Graphs (13.3% | 0.25m) |
| 12 | Computer Networks | IPv4 Addressing, Subnetting & CIDR | 4 | 0.61 | **1.06** | 47.8% | IP Forwarding and Longest Prefix Matching (18.9% | 0.36m); CIDR and Route Aggregation (Supernetting) (17.1% | 0.32m) |
| 13 | Computer Networks | ARQ, Sliding Window & ALOHA | 5 | 0.56 | **1.01** | 44.6% | Stop-and-Wait ARQ (20.0% | 0.36m); Sliding Window Protocol Efficiency (13.6% | 0.26m) |
| 14 | General Aptitude | Algebra & Sequences (GA) | 2 | 0.69 | **1.00** | 52.0% | Algebra: Linear and Quadratic Equations (46.1% | 0.83m); Sequences and Series (AP, GP, HP) (10.9% | 0.17m) |
| 15 | Theory of Computation | DFA & NFA Design | 3 | 0.61 | **1.00** | 49.5% | Deterministic Finite Automata (DFA): Definition and Language Acceptance (36.3% | 0.68m); NFA to DFA Conversion (Subset Construction) (13.6% | 0.19m) |
| 16 | Programming and Data Structures | Binary Heaps (Properties & Operations) | 3 | 0.65 | **0.98** | 51.2% | Min-Heap and Max-Heap Properties and Array Indexing (33.9% | 0.52m); Heap Insertion (Swim Up) and Deletion (Extract-Min/Max) (17.4% | 0.29m) |
| 17 | Programming and Data Structures | C Functions, Scope & Storage | 2 | 0.73 | **0.97** | 56.6% | Scope, Lifetime, and Storage Classes (auto, static, extern, register) (39.1% | 0.59m); Functions and Parameter Passing (Call by Value / Reference) in C (28.8% | 0.38m) |
| 18 | General Aptitude | Shape Assembly & 2D/3D Patterns | 2 | 0.61 | **0.94** | 47.0% | Shape Assembly and Grouping (29.2% | 0.49m); 2D and 3D Pattern Recognition and Figure Completion (25.1% | 0.45m) |
| 19 | General Aptitude | Geometry & Mensuration (GA) | 2 | 0.56 | **0.94** | 44.1% | Mensuration: Area, Perimeter, Surface Area, and Volume (26.9% | 0.51m); Geometry: Lines, Angles, Triangles, and Circles (23.5% | 0.43m) |
| 20 | Algorithms | Graph Traversals (BFS & DFS) | 2 | 0.55 | **0.93** | 45.5% | Depth-First Search (DFS) and Edge Classification (31.2% | 0.57m); Breadth-First Search (BFS) (20.7% | 0.36m) |
| 21 | Computer Organization and Architecture | Instruction Formats & Types | 2 | 0.54 | **0.93** | 45.6% | Instruction Formats and Expanding Opcodes (37.2% | 0.68m); Instruction Types (Data Transfer, Arithmetic, Logic, Control) (13.3% | 0.24m) |
| 22 | Operating Systems | Disk Access Time & Scheduling | 5 | 0.48 | **0.89** | 39.5% | Disk Structure (Tracks, Sectors, Cylinders) and Access Time (21.9% | 0.44m); SSTF Disk Scheduling (12.9% | 0.24m) |
| 23 | Discrete Mathematics | Graph Fundamentals, Degree & Isomorphism | 3 | 0.50 | **0.89** | 41.1% | Graph Fundamentals: Vertices, Edges, and Special Graphs (24.5% | 0.48m); Degree Sequences and Handshaking Lemma (14.2% | 0.24m) |
| 24 | General Aptitude | Ratios, Percentages, Profit/Loss & Interest | 4 | 0.58 | **0.88** | 44.8% | Profit, Loss, and Discount (21.6% | 0.38m); Ratios and Proportions (15.5% | 0.23m) |
| 25 | Theory of Computation | CFG Design & Ambiguity | 2 | 0.55 | **0.88** | 46.6% | Context-Free Grammar (CFG): Definition, Derivations, and Parse Trees (38.3% | 0.69m); Ambiguous Grammars and Inherent Ambiguity (13.4% | 0.20m) |
| 26 | General Aptitude | Deductive/Inductive Logic & Syllogisms | 2 | 0.53 | **0.88** | 42.5% | Deductive and Inductive Logic (Statements and Inferences) (37.4% | 0.73m); Syllogisms (8.1% | 0.14m) |
| 27 | Operating Systems | Preemptive CPU Scheduling | 4 | 0.53 | **0.87** | 43.0% | Shortest Remaining Time First (SRTF) Scheduling (23.4% | 0.39m); Round Robin (RR) Scheduling (12.7% | 0.22m) |
| 28 | Engineering Mathematics | Classical Probability & Independence | 2 | 0.56 | **0.86** | 46.7% | Sample Space, Events, and Classical Probability (34.7% | 0.57m); Independent and Dependent Events (18.3% | 0.29m) |
| 29 | Computer Networks | IPv4 Header & Fragmentation | 2 | 0.58 | **0.86** | 47.7% | IPv4 Fragmentation and Reassembly (33.6% | 0.58m); IPv4 Header Fields and Structure (21.2% | 0.29m) |
| 30 | Theory of Computation | Regular Expressions | 1 | 0.55 | **0.85** | 49.7% | Regular Expressions: Syntax, Identities, and Equivalence with FA (49.7% | 0.85m) |

## 5. Zero-Leakage Individual-Paper Walk-Forward Backtest (`v4` vs `v3` & Baselines)

### Window: `17P_2016_2026` (17 Individual 65-Q Test Papers)

| Model | Pois NLL | Bern NLL | Brier x 1000 | AUROC | ECE | Q-Cov@65 | Q-Cov@100 | Q-Cov@150 | Q-Cov@200 | Marks@100 | Marks@200 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1L_Flat_Poisson` | 184.454 | 171.115 | 99.228 | 0.7146 | 0.0143 | 34.84% | 46.52% | 58.55% | 68.96% | 47.06% | 69.65% |
| `2L_S_MT_Poisson` | 186.441 | 172.949 | 99.474 | 0.7125 | 0.0160 | 35.38% | 46.43% | 58.28% | 68.33% | 46.41% | 68.88% |
| `3L_S_T_MT_Poisson` | 183.896 | 170.754 | 99.333 | 0.7124 | 0.0084 | 33.94% | 46.06% | 58.28% | 68.51% | 46.65% | 68.71% |
| `v3_4L_MoM_Binom` | 183.851 | 170.640 | 99.274 | 0.7122 | 0.0045 | 34.57% | 46.06% | 58.37% | 68.42% | 46.65% | 68.71% |
| `v4_MultiRes_Credibility` | 183.374 | 170.101 | 99.020 | 0.7149 | 0.0070 | 34.66% | 46.15% | 59.10% | 68.33% | 47.18% | 70.35% |

- **`v4` vs `v3` Paired Significance:** Pois NLL `13/17` (`t p = 0.0043`); Bern NLL `15/17` (`sign p = 0.0024, t p = 0.0021`); Brier `14/17` (`t p = 0.0036`); AUROC `13/17` (`t p = 0.0227`).

### Window: `13P_2018_2026` (13 Individual 65-Q Test Papers)

| Model | Pois NLL | Bern NLL | Brier x 1000 | AUROC | ECE | Q-Cov@65 | Q-Cov@100 | Q-Cov@150 | Q-Cov@200 | Marks@100 | Marks@200 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1L_Flat_Poisson` | 184.342 | 172.554 | 100.236 | 0.7145 | 0.0176 | 35.86% | 44.85% | 57.63% | 68.28% | 46.08% | 69.54% |
| `2L_S_MT_Poisson` | 186.192 | 174.253 | 100.458 | 0.7141 | 0.0191 | 35.98% | 45.09% | 57.63% | 68.52% | 46.08% | 69.23% |
| `3L_S_T_MT_Poisson` | 183.381 | 171.829 | 100.261 | 0.7143 | 0.0130 | 34.44% | 44.85% | 57.40% | 68.17% | 46.08% | 69.15% |
| `v3_4L_MoM_Binom` | 183.349 | 171.772 | 100.231 | 0.7138 | 0.0079 | 35.27% | 45.21% | 57.40% | 68.17% | 46.31% | 68.69% |
| `v4_MultiRes_Credibility` | 182.978 | 171.265 | 99.959 | 0.7164 | 0.0098 | 35.74% | 44.85% | 58.11% | 68.28% | 46.23% | 70.77% |

- **`v4` vs `v3` Paired Significance:** Pois NLL `9/13` (`t p = 0.0446`); Bern NLL `11/13` (`sign p = 0.0225, t p = 0.0174`); Brier `11/13` (`t p = 0.0117`); AUROC `10/13` (`t p = 0.0554`).

### Window: `10P_Era3_2021_2026` (10 Individual 65-Q Test Papers)

| Model | Pois NLL | Bern NLL | Brier x 1000 | AUROC | ECE | Q-Cov@65 | Q-Cov@100 | Q-Cov@150 | Q-Cov@200 | Marks@100 | Marks@200 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1L_Flat_Poisson` | 183.705 | 172.166 | 100.214 | 0.7194 | 0.0166 | 36.00% | 46.15% | 58.46% | 68.00% | 47.00% | 69.60% |
| `2L_S_MT_Poisson` | 185.500 | 173.802 | 100.422 | 0.7173 | 0.0173 | 36.00% | 46.15% | 58.77% | 68.15% | 47.20% | 69.10% |
| `3L_S_T_MT_Poisson` | 183.066 | 171.818 | 100.338 | 0.7178 | 0.0120 | 35.08% | 46.00% | 57.69% | 68.00% | 47.40% | 68.90% |
| `v3_4L_MoM_Binom` | 182.931 | 171.596 | 100.260 | 0.7182 | 0.0078 | 35.85% | 46.15% | 58.00% | 67.85% | 47.00% | 68.90% |
| `v4_MultiRes_Credibility` | 182.585 | 171.125 | 100.001 | 0.7207 | 0.0082 | 35.69% | 45.85% | 58.46% | 68.00% | 47.00% | 71.30% |

- **`v4` vs `v3` Paired Significance:** Pois NLL `7/10` (`t p = 0.1316`); Bern NLL `8/10` (`sign p = 0.1094, t p = 0.0685`); Brier `8/10` (`t p = 0.0404`); AUROC `7/10` (`t p = 0.1501`).

### Window: `6P_Recent_2024_2026` (6 Individual 65-Q Test Papers)

| Model | Pois NLL | Bern NLL | Brier x 1000 | AUROC | ECE | Q-Cov@65 | Q-Cov@100 | Q-Cov@150 | Q-Cov@200 | Marks@100 | Marks@200 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1L_Flat_Poisson` | 180.357 | 168.140 | 98.463 | 0.7391 | 0.0144 | 37.44% | 47.44% | 60.26% | 70.51% | 50.17% | 72.33% |
| `2L_S_MT_Poisson` | 181.522 | 169.115 | 98.552 | 0.7374 | 0.0153 | 37.44% | 47.95% | 60.77% | 70.51% | 50.17% | 71.83% |
| `3L_S_T_MT_Poisson` | 180.094 | 168.211 | 98.773 | 0.7397 | 0.0150 | 36.15% | 46.67% | 60.51% | 71.28% | 49.17% | 72.33% |
| `v3_4L_MoM_Binom` | 179.995 | 167.889 | 98.497 | 0.7399 | 0.0086 | 36.92% | 47.44% | 60.51% | 70.77% | 49.33% | 72.00% |
| `v4_MultiRes_Credibility` | 179.789 | 167.544 | 98.270 | 0.7412 | 0.0124 | 37.44% | 46.67% | 61.03% | 70.77% | 49.00% | 74.00% |

- **`v4` vs `v3` Paired Significance:** Pois NLL `4/6` (`t p = 0.4068`); Bern NLL `5/6` (`sign p = 0.2188, t p = 0.2427`); Brier `5/6` (`t p = 0.1363`); AUROC `4/6` (`t p = 0.2284`).

### Exam-Wise `v4` Zero-Leakage Performance (`17` Papers, `2016–2026`)

| Year | Paper ID | Uniq MTs | Hits@200 | Q-Cov@65 | Q-Cov@100 | Q-Cov@150 | Q-Cov@200 | Marks@100 | Marks@200 | Pois NLL | Bern NLL |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | `GATE_CS_2016_1` | 58 | 36/58 | 33.85% | 49.23% | 58.46% | 64.62% | 54.0 | 65.0 | 185.68 | 165.01 |
| 2016 | `GATE_CS_2016_B` | 62 | 44/62 | 30.77% | 47.69% | 69.23% | 72.31% | 45.0 | 73.0 | 181.11 | 167.72 |
| 2017 | `GATE_CS_2017_1` | 59 | 36/59 | 27.69% | 49.23% | 53.85% | 63.08% | 51.0 | 60.0 | 192.32 | 171.81 |
| 2017 | `GATE_CS_2017_2` | 60 | 43/60 | 32.31% | 55.38% | 67.69% | 73.85% | 51.0 | 78.0 | 179.54 | 160.73 |
| 2018 | `GATE_CS_2018_3` | 60 | 40/60 | 35.38% | 40.00% | 58.46% | 69.23% | 44.0 | 70.0 | 182.89 | 167.08 |
| 2019 | `GATE_CS_2019_2` | 62 | 40/62 | 36.92% | 44.62% | 53.85% | 66.15% | 44.0 | 65.0 | 186.88 | 174.03 |
| 2020 | `GATE_CS_2020` | 63 | 45/63 | 35.38% | 40.00% | 58.46% | 72.31% | 43.0 | 72.0 | 183.10 | 174.09 |
| 2021 | `GATE_CS_2021_1` | 65 | 35/65 | 27.69% | 38.46% | 47.69% | 53.85% | 38.0 | 60.0 | 193.47 | 186.90 |
| 2021 | `GATE_CS_2021_2` | 64 | 42/64 | 36.92% | 46.15% | 53.85% | 66.15% | 43.0 | 65.0 | 185.44 | 177.47 |
| 2022 | `GATE_CS_2022_1` | 60 | 37/60 | 30.77% | 44.62% | 55.38% | 64.62% | 47.0 | 70.0 | 189.35 | 172.44 |
| 2023 | `GATE_CS_2023` | 63 | 44/63 | 36.92% | 49.23% | 61.54% | 70.77% | 48.0 | 74.0 | 178.85 | 169.18 |
| 2024 | `GATE_CS_2024_1` | 62 | 46/62 | 32.31% | 40.00% | 58.46% | 75.38% | 46.0 | 75.0 | 183.95 | 170.46 |
| 2024 | `GATE_CS_2024_2` | 62 | 43/62 | 36.92% | 50.77% | 66.15% | 70.77% | 50.0 | 79.0 | 179.52 | 167.65 |
| 2025 | `GATE_CS_2025_1` | 64 | 45/64 | 41.54% | 46.15% | 60.00% | 69.23% | 50.0 | 74.0 | 176.13 | 166.14 |
| 2025 | `GATE_CS_2025_2` | 63 | 47/63 | 40.00% | 49.23% | 64.62% | 73.85% | 56.0 | 78.0 | 176.81 | 164.11 |
| 2026 | `GATE_CS1_2026` | 63 | 45/63 | 35.38% | 43.08% | 56.92% | 70.77% | 44.0 | 71.0 | 180.21 | 167.92 |
| 2026 | `GATE_CS2_2026` | 62 | 40/62 | 38.46% | 50.77% | 60.00% | 64.62% | 48.0 | 67.0 | 182.12 | 168.99 |
