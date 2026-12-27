# P3 pilot evaluation — 5 topics × 4 requests

- **When:** 2026-12-27T19:54:11.970Z
- **Model / provider:** `openai/gpt-oss-120b` via groq (prompt profile: compact)
- **Boards:** 20 (5 pilot topics × teach / interrupt / simpler / example)
- **Complete & schema-valid:** 20/20
- **Schema first-try (1 model call, no repair, complete; transport rate-limit retries ignored):** 19/20 = 95.0%
- **Single-attempt first-try (also no transport retry):** 14/20 = 70.0%
- **Teach boards complete (5 steps / 5 checks):** 5/5
- **First beat latency:** p50 875 ms · p90 1131 ms (n=15)
- **First reply latency (chat or beat):** p50 573 ms · p90 1014 ms (n=20)
- **Tokens:** input 72857 · output 12017 (sum of done.usage across boards)
- **Pilot gate (≥85% schema first-try on 20 boards, all teach boards complete):** PASS

> Note: Groq's on-demand tier allows 8,000 tokens/minute per key; the eval rotates the five available keys and retries rate-limited calls. `attempts` counts those transport retries (not schema repairs); `modelCalls` counts teacher/repair model calls inside the accepted attempt. *Schema first-try* = modelCalls=1 + complete; *single-attempt first-try* also requires attempts=1.

| # | Topic | Request | Beats | Steps | Checks | Chat | First beat ms | First reply ms | Total ms | Model calls | Attempts | Schema 1st | Single-attempt 1st | Valid |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | Recursion | teach from zero | 10 | 5/5 | 5 | 0 | 876 | 876 | 2230 | 1 | 1 | ✅ | ✅ | ✅ |
| 1 | Recursion | interrupt | 0 | 0/— | 0 | 1 | — | 460 | 460 | 1 | 1 | ✅ | ✅ | ✅ |
| 1 | Recursion | simpler | 2 | 1/— | 0 | 0 | 428 | 428 | 619 | 1 | 1 | ✅ | ✅ | ✅ |
| 1 | Recursion | worked example | 2 | 1/— | 0 | 0 | 875 | 875 | 1172 | 1 | 1 | ✅ | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | teach from zero | 10 | 5/5 | 5 | 0 | 1013 | 1013 | 2255 | 1 | 1 | ✅ | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | interrupt | 0 | 0/— | 0 | 1 | — | 380 | 380 | 1 | 1 | ✅ | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | simpler | 1 | 1/— | 0 | 0 | 512 | 512 | 512 | 1 | 1 | ✅ | ✅ | ✅ |
| 3 | Pipeline Speedup, Throughput, and CPI Analysis | worked example | 2 | 1/— | 0 | 0 | 506 | 506 | 681 | 1 | 1 | ✅ | ✅ | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | teach from zero | 10 | 5/5 | 5 | 0 | 1004 | 1004 | 2146 | 1 | 1 | ✅ | ✅ | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | interrupt | 0 | 0/— | 0 | 1 | — | 414 | 414 | 1 | 2 | ✅ | — | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | simpler | 2 | 1/— | 0 | 0 | 433 | 433 | 594 | 1 | 1 | ✅ | ✅ | ✅ |
| 4 | Cache Block Size and Tag/Index/Offset Sizing | worked example | 2 | 1/— | 0 | 0 | 476 | 476 | 605 | 1 | 1 | ✅ | ✅ | ✅ |
| 20 | Conditional Probability and Law of Total Probability | teach from zero | 10 | 5/5 | 5 | 0 | 1131 | 1131 | 2037 | 1 | 2 | ✅ | — | ✅ |
| 20 | Conditional Probability and Law of Total Probability | interrupt | 0 | 0/— | 0 | 1 | — | 573 | 573 | 1 | 2 | ✅ | — | ✅ |
| 20 | Conditional Probability and Law of Total Probability | simpler | 2 | 1/— | 0 | 0 | 713 | 713 | 864 | 1 | 4 | ✅ | — | ✅ |
| 20 | Conditional Probability and Law of Total Probability | worked example | 2 | 1/— | 0 | 0 | 886 | 886 | 1076 | 1 | 1 | ✅ | ✅ | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | teach from zero | 10 | 5/5 | 5 | 0 | 1821 | 1821 | 2844 | 1 | 1 | ✅ | ✅ | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | interrupt | 0 | 0/— | 0 | 1 | — | 605 | 605 | 1 | 1 | ✅ | ✅ | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | simpler | 2 | 1/— | 0 | 0 | 498 | 498 | 1295 | 2 | 2 | — | — | ✅ |
| 24 | Depth-First Search (DFS) and Edge Classification | worked example | 2 | 1/— | 0 | 0 | 1014 | 1014 | 1157 | 1 | 2 | ✅ | — | ✅ |

Raw rows: `eval/pilot_20_results.jsonl` (no keys or secrets; tokens, latency, counts only).
