# Memory benchmark report — s4

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.236588

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 88% (7/8) |
| multi-session | 73% (8/11) |
| single-session-assistant | 80% (4/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (7/7) |
| temporal-reasoning | 92% (11/12) |
| ALL | 87% (40/46) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 70% | 73% | 84% | 75.7% | 37 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 78% (7/9) | 78% (7/9) | 89% (8/9) | 78% (7/9) | 8% (1/13) | 89% (8/9) | 0.70 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 5 |
| lme:never_looked | 1 |
| lme:pass | 40 |
| meme:in_view_but_wrong | 19 |
| meme:never_looked | 1 |
| meme:pass | 69 |
| stale:in_view_but_wrong | 27 |
| stale:pass | 84 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1018 | 59,701,517 | 0 | 1,310,940 | $0.00 |
| aura_index_after_answer | 245 | 240,078 | 0 | 95,108 | $0.00 |
| aura_ingest | 409 | 7,493,742 | 0 | 2,575,993 | $0.00 |
| judge | 163 | 131,257 | 0 | 72,317 | $0.00 |

