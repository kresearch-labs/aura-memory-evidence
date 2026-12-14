# Memory benchmark report — s3

- Aura commit: `?`
- answer model: `glm5.3flash` · judge model: `Kimi-K3`
- harness 2.1 · seed 20261121 · started 2026-12-14T05:51:59.196172

## LongMemEval-S (accuracy)

| type | aura |
|---|---|
| knowledge-update | 100% (7/7) |
| multi-session | 100% (11/11) |
| single-session-assistant | 100% (5/5) |
| single-session-preference | 100% (3/3) |
| single-session-user | 100% (7/7) |
| temporal-reasoning | 77% (10/13) |
| ALL | 93% (43/46) |

## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)

| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |
|---|---|---|---|---|---|
| aura | 78% | 65% | 84% | 75.7% | 37 |

## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)

| system | ER | Agg | Tr | Del | Cas | Abs | overall |
|---|---|---|---|---|---|---|---|
| aura | 89% (8/9) | 89% (8/9) | 100% (9/9) | 89% (8/9) | 19% (3/16) | 100% (10/10) | 0.81 |

## Why Aura's answers went the way they did

never_looked = answered without recall/history_search/decisions while the evidence was not in view; looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.

| bench:class | count |
|---|---|
| lme:in_view_but_wrong | 3 |
| lme:pass | 43 |
| meme:in_view_but_wrong | 16 |
| meme:pass | 81 |
| stale:in_view_but_wrong | 27 |
| stale:pass | 84 |

## Cost: $0.00

| purpose | calls | prompt tok | cached | completion | USD |
|---|---|---|---|---|---|
| aura_answer | 1054 | 60,798,260 | 0 | 1,221,799 | $0.00 |
| aura_index_after_answer | 248 | 242,143 | 0 | 95,198 | $0.00 |
| aura_ingest | 415 | 7,547,918 | 0 | 2,647,610 | $0.00 |
| judge | 171 | 132,765 | 0 | 69,749 | $0.00 |

