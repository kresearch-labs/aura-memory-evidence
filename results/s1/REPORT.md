# Memory benchmark report — s1

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196152

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 100% (12/12) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (7/7) |
| temporal-reasoning | 75% (9/12) |
| ALL | 93% (43/46) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 73% | 59% | 68% | 66.7% | 37 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 90% (9/10) | 70% (7/10) | 100% (10/10) | 90% (9/10) | 24% (4/17) | 85% (11/13) | 0.76 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 3 |
| lme:pass | 43 |
| meme:in_view_but_wrong | 19 |
| meme:never_looked | 1 |
| meme:pass | 90 |
| stale:in_view_but_wrong | 34 |
| stale:never_looked | 3 |
| stale:pass | 74 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1098 | 61,742,590 | 0 | 1,375,571 | $0.00 |
| aura_index_after_answer | 270 | 263,446 | 0 | 114,707 | $0.00 |
| aura_ingest | 412 | 7,571,021 | 0 | 2,647,766 | $0.00 |
| judge | 183 | 139,331 | 0 | 87,779 | $0.00 |

