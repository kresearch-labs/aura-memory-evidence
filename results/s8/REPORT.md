# Memory benchmark report — s8

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196582

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 92% (11/12) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (6/6) |
| temporal-reasoning | 83% (10/12) |
| ALL | 93% (42/45) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 78% | 64% | 75% | 72.2% | 36 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 78% (7/9) | 67% (6/9) | 100% (9/9) | 89% (8/9) | 35% (6/17) | 91% (10/11) | 0.77 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 3 |
| lme:pass | 42 |
| meme:in_view_but_wrong | 16 |
| meme:never_looked | 2 |
| meme:pass | 83 |
| stale:in_view_but_wrong | 29 |
| stale:never_looked | 1 |
| stale:pass | 78 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1052 | 59,845,011 | 0 | 1,265,401 | $0.00 |
| aura_index_after_answer | 247 | 239,155 | 0 | 95,317 | $0.00 |
| aura_ingest | 401 | 7,339,683 | 0 | 2,435,672 | $0.00 |
| judge | 173 | 131,656 | 0 | 64,429 | $0.00 |

