# Memory benchmark report — s5

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196082

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 92% (11/12) |
| single-session-assistant | 100% (6/6) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 92% (11/12) |
| ALL | 96% (44/46) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 78% | 61% | 83% | 74.1% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 100% (9/9) | 78% (7/9) | 100% (9/9) | 100% (9/9) | 15% (2/13) | 55% (6/11) | 0.75 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 2 |
| lme:pass | 44 |
| meme:in_view_but_wrong | 18 |
| meme:never_looked | 1 |
| meme:pass | 74 |
| stale:in_view_but_wrong | 27 |
| stale:never_looked | 1 |
| stale:pass | 80 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1022 | 59,284,755 | 0 | 1,242,733 | $0.00 |
| aura_index_after_answer | 244 | 236,077 | 0 | 97,395 | $0.00 |
| aura_ingest | 410 | 7,466,230 | 0 | 2,587,414 | $0.00 |
| judge | 166 | 126,860 | 0 | 73,556 | $0.00 |

