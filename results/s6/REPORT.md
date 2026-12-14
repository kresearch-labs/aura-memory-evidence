# Memory benchmark report — s6

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.237087

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 67% (8/12) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 75% (9/12) |
| ALL | 84% (38/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 72% | 58% | 78% | 69.4% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 100% (9/9) | 89% (8/9) | 100% (9/9) | 89% (8/9) | 29% (4/14) | 92% (11/12) | 0.83 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 6 |
| lme:never_looked | 1 |
| lme:pass | 38 |
| meme:in_view_but_wrong | 14 |
| meme:pass | 83 |
| stale:in_view_but_wrong | 33 |
| stale:pass | 75 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1032 | 58,600,497 | 0 | 1,269,956 | $0.00 |
| aura_index_after_answer | 239 | 234,650 | 0 | 107,782 | $0.00 |
| aura_ingest | 401 | 7,335,680 | 0 | 2,528,812 | $0.00 |
| judge | 169 | 130,623 | 0 | 80,558 | $0.00 |

