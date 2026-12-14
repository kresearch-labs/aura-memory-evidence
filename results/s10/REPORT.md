# Memory benchmark report — s10

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.238023

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 92% (12/13) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (2/2) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 75% (9/12) |
| ALL | 91% (41/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 67% | 61% | 86% | 71.3% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 100% (9/9) | 89% (8/9) | 89% (8/9) | 100% (9/9) | 43% (6/14) | 60% (6/10) | 0.80 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 4 |
| lme:pass | 41 |
| meme:in_view_but_wrong | 12 |
| meme:never_looked | 2 |
| meme:pass | 79 |
| stale:in_view_but_wrong | 29 |
| stale:never_looked | 2 |
| stale:pass | 77 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1009 | 58,141,587 | 0 | 1,238,582 | $0.00 |
| aura_index_after_answer | 242 | 234,471 | 0 | 98,300 | $0.00 |
| aura_ingest | 401 | 7,292,918 | 0 | 2,533,631 | $0.00 |
| judge | 165 | 130,382 | 0 | 77,871 | $0.00 |

