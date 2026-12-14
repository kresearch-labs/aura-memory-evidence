# Memory benchmark report — s7

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.197009

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 86% (6/7) |
| multi-session | 92% (11/12) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 83% (5/6) |
| temporal-reasoning | 92% (11/12) |
| ALL | 91% (41/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 75% | 69% | 75% | 73.1% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 89% (8/9) | 89% (8/9) | 100% (9/9) | 89% (8/9) | 23% (3/13) | 91% (10/11) | 0.80 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 4 |
| lme:pass | 41 |
| meme:in_view_but_wrong | 14 |
| meme:pass | 79 |
| stale:in_view_but_wrong | 29 |
| stale:pass | 79 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1025 | 59,236,398 | 0 | 1,290,647 | $0.00 |
| aura_index_after_answer | 236 | 230,572 | 0 | 103,177 | $0.00 |
| aura_ingest | 398 | 7,353,318 | 0 | 2,712,597 | $0.00 |
| judge | 165 | 131,001 | 0 | 73,514 | $0.00 |

