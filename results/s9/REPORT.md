# Memory benchmark report — s9

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196992

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 86% (6/7) |
| multi-session | 92% (12/13) |
| single-session-assistant | 80% (4/5) |
| single-session-preference | 50% (1/2) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 83% (10/12) |
| ALL | 87% (39/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 61% | 53% | 75% | 63.0% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 89% (8/9) | 67% (6/9) | 100% (9/9) | 100% (9/9) | 33% (5/15) | 100% (10/10) | 0.81 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 5 |
| lme:never_looked | 1 |
| lme:pass | 39 |
| meme:in_view_but_wrong | 14 |
| meme:never_looked | 1 |
| meme:pass | 80 |
| stale:in_view_but_wrong | 39 |
| stale:never_looked | 1 |
| stale:pass | 68 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1022 | 58,778,655 | 0 | 1,280,677 | $0.00 |
| aura_index_after_answer | 245 | 238,886 | 0 | 98,886 | $0.00 |
| aura_ingest | 395 | 7,321,797 | 0 | 2,639,265 | $0.00 |
| judge | 167 | 128,890 | 0 | 72,518 | $0.00 |

