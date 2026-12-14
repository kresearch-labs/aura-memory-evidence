# Memory benchmark report — s11

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.238291

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 86% (6/7) |
| multi-session | 85% (11/13) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (2/2) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 92% (11/12) |
| ALL | 91% (41/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 69% | 67% | 75% | 70.4% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 100% (9/9) | 100% (9/9) | 100% (9/9) | 89% (8/9) | 29% (5/17) | 90% (9/10) | 0.85 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 2 |
| lme:never_looked | 2 |
| lme:pass | 41 |
| meme:in_view_but_wrong | 15 |
| meme:pass | 84 |
| stale:in_view_but_wrong | 32 |
| stale:pass | 76 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1050 | 59,863,436 | 0 | 1,244,929 | $0.00 |
| aura_index_after_answer | 243 | 232,368 | 0 | 91,658 | $0.00 |
| aura_ingest | 400 | 7,405,281 | 0 | 2,617,188 | $0.00 |
| judge | 171 | 129,770 | 0 | 72,071 | $0.00 |

