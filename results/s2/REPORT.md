# Memory benchmark report — s2

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196177

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 58% (7/12) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 67% (2/3) |
| single-session-user | 100% (7/7) |
| temporal-reasoning | 100% (12/12) |
| ALL | 87% (40/46) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 68% | 51% | 81% | 66.7% | 37 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 100% (9/9) | 89% (8/9) | 100% (9/9) | 89% (8/9) | 20% (3/15) | 78% (7/9) | 0.79 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 6 |
| lme:pass | 40 |
| meme:in_view_but_wrong | 16 |
| meme:pass | 77 |
| stale:in_view_but_wrong | 37 |
| stale:pass | 74 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1037 | 60,888,784 | 0 | 1,274,964 | $0.00 |
| aura_index_after_answer | 244 | 238,513 | 0 | 94,581 | $0.00 |
| aura_ingest | 411 | 7,535,007 | 0 | 2,547,564 | $0.00 |
| judge | 167 | 133,422 | 0 | 72,138 | $0.00 |

