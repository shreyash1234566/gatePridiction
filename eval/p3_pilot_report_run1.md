# P3 pilot evaluation — 5 topics × 4 requests

- **When:** 2026-12-27T19:47:12.654Z
- **Model / provider:** `openai/gpt-oss-120b` via groq (prompt profile: compact)
- **Boards:** 20 (5 pilot topics × teach / interrupt / simpler / example)
- **Complete & schema-valid:** 20/20
- **First-try (1 model call, no repair, complete):** 13/20 = 65.0%
- **Teach boards complete (5 steps / 5 checks):** 5/5
- **First beat latency:** p50 1026 ms · p90 1464 ms (n=15)
- **First reply latency (chat or beat):** p50 798 ms · p90 1423 ms (n=20)
- **Tokens:** input 79852 · output 12372 (sum of done.usage across boards)
- **Pilot gate (≥85% first-try on 20 boards):** NOT MET — see rows

> Note: Groq's on-demand tier allows 8,000 tokens/minute per key; the eval rotates the five available keys and retries rate-limited calls. `attempts` counts those transport retries (not schema repairs); `modelCalls` counts teacher/repair model calls inside the accepted attempt. A board is *first-try* only if attempts=1, modelCalls=1, and the board is complete.

| # | Topic | Request | Beats | Steps | Checks | Chat | First beat ms | First reply ms | Total ms | Model calls | First-try | Valid |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | Recursion | teach from zero | 9 | 5/5 | 5 | 0 | 1190 | 1190 | 2291 | 1 | ✅ | ✅ |
| 1 | Recursion | interrupt | 0 | 0/— | 0 | 1 | — | 447 | 448 | 1 | ✅ | ✅ |
| 1 | Recursion | simpler | 1 | 1/— | 0 | 0 | 674 | 674 | 674 | 1 | ✅ | ✅ |
| 1 | Recursion | worked example | 2 | 1/— | 0 | 0 | 938 | 938 | 1909 | 2 | — | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | teach from zero | 10 | 5/5 | 5 | 0 | 1186 | 1186 | 2779 | 1 | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | interrupt | 0 | 0/— | 0 | 1 | — | 782 | 782 | 1 | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | simpler | 2 | 1/— | 0 | 0 | 1174 | 1174 | 1174 | 1 | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | worked example | 2 | 1/— | 0 | 0 | 1026 | 1026 | 1038 | 1 | ✅ | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | teach from zero | 10 | 5/5 | 5 | 0 | 1423 | 1423 | 2760 | 1 | ✅ | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | interrupt | 0 | 0/— | 0 | 1 | — | 439 | 439 | 1 | — | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | simpler | 2 | 1/— | 0 | 0 | 964 | 964 | 1063 | 1 | — | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | worked example | 2 | 1/— | 0 | 0 | 666 | 666 | 796 | 1 | ✅ | ✅ |
| 20 | Conditional Probability and Law of Total Probability | teach from zero | 10 | 5/5 | 5 | 0 | 1106 | 1106 | 2309 | 1 | ✅ | ✅ |
| 20 | Conditional Probability and Law of Total Probability | interrupt | 0 | 0/— | 0 | 1 | — | 585 | 585 | 1 | ✅ | ✅ |
| 20 | Conditional Probability and Law of Total Probability | simpler | 2 | 1/— | 0 | 0 | 798 | 798 | 930 | 1 | ✅ | ✅ |
| 20 | Conditional Probability and Law of Total Probability | worked example | 2 | 1/— | 0 | 0 | 657 | 657 | 757 | 1 | — | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | teach from zero | 5 | 5/5 | 5 | 0 | 1464 | 1464 | 3157 | 2 | — | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | interrupt | 0 | 0/— | 0 | 1 | — | 414 | 414 | 1 | ✅ | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | simpler | 2 | 1/— | 0 | 0 | 1758 | 1758 | 1759 | 2 | — | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | worked example | 1 | 1/— | 0 | 0 | 640 | 640 | 1087 | 2 | — | ✅ |

Raw rows: `eval/pilot_20_results.jsonl` (no keys or secrets; tokens, latency, counts only).
