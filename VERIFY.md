# Verify every number in the paper

Two scripts, standard-library Python 3 only. Both were run from a fresh copy of this repository (with
the traces zip unzipped at the root) and reproduce every number below exactly.

```bash
python recompute_scores.py     # scores: needs only results/
python recompute_steps.py      # per-step numbers: needs the traces (GitHub Release zip)
```

## Scores (RQ1) — `recompute_scores.py`

| Paper | Number | Output line |
|---|---|---|
| Abstract, Table 1 | STALE 70.75% | `mean of the six cells 70.75%` |
| Table 1 | Type I 87.0 / 74.5 / 86.0; Type II 56.5 / 49.5 / 71.0 | the six `T1 …` / `T2 …` lines |
| Abstract, Table 1 | MEME 78.85% | `mean of the six tasks 78.85%` |
| Table 1 | 92.0 / 82.0 / 98.0 / 91.0 / 25.6 / 84.5; before 96.8% | the six task lines; `before the changes` |
| Abstract, Table 1 | LongMemEval-S 90.40% | `overall 452/500 = 90.40%` |
| Table 1 | per type; no answer in the history 80.0% | the type lines; `no answer in the history` |

MEME's deletion, cascade and absence count only answers that were also right before the change
(`pass_type == "real"`, the benchmark's trivial-pass filter).

## Per-step numbers (RQ2–RQ5) — `recompute_steps.py`

| Paper | Number | Output line |
|---|---|---|
| Abstract, claim 2, Figure 2a | STALE: 343 of 351 wrong answers had the evidence in view (97.7%) | `RQ2 wrong answers 351: evidence in view 343` |
| Claim 2, Figure 2a | MEME 162 of 177 (8 failed only by the before-change rule); LongMemEval-S 43 of 48 | the MEME and LongMemEval-S `RQ2` lines |
| Abstract, claim 3, Figure 3, Table 2 | STALE 94.0% with a link shown vs 60.4% without, per cell | `RQ3 right with an old->new pair shown 347/369`, and the six cell lines |
| RQ3 text | MEME 73.8% vs 74.0%; LongMemEval-S 88.4% vs 90.8% | the MEME and LongMemEval-S `RQ3` lines |
| RQ4, Figure 2b | 96.5% / 84.8% / 82.4% | the three MEME `RQ4` lines |
| RQ5 | check ran on every question; doubt mode 98.8 / 99.6 / 98.2%; changed 15.8 / 17.6 / 10.8% | `RQ5 check ran …` lines |
| RQ5 | right when changed vs kept: 71.6 vs 70.6; 74.2 vs 73.9; 75.9 vs 92.2 | `right when changed …` lines |
| RQ5 | 68 of 2,760 answers showed the check's notes; 17 graded wrong | last line |
| Figure 4 | input per question 353k / 99k / 268k; answer 48 / 47 / 51%; check 47 / 45 / 43%; steps 1+3 5–8% | `input tokens per question …` lines |

## Cascade answers the grader fails (abstract, Table 1 line marked †, RQ4)

All 119 failed cascade answers (MEME, after the change, `task == "Cas"`, `pass` false) are in
`answers/meme_cascade_failed_119.jsonl`, each with the question, the gold answer, Aura's answer, the
grader's reason and our label with a one-line reason:

| Label | Count | Meaning |
|---|---|---|
| A | 89 | states the correct new value as current and also gives the old value or what changed |
| B | 13 | gives the correct value as the outcome of the person's own rule, or asks the person to confirm it |
| C | 17 | wrong — 4 of them because of faults: 2 show the final check's own notes, 2 were hit by a forget request from another test conversation |

The labels come from reading each answer, not from a script; the file lets anyone check every one.
Counting A as right: cascade 131/164 = 79.9%, MEME mean 87.9%. Counting A and B: 144/164 = 87.8%,
MEME mean 89.2%. The official score stays 25.6% (MEME 78.85%).

## What the definitions are

- **In view**: the harness's own label (`diagnosis.class == "in_view_but_wrong"` in each row): the
  evidence text was inside the answer call's messages.
- **Link shown**: the memory block given to the model (`facts_shown.md`) contains an earlier exchange
  with a later one that changes it (`… changes #N`). With the whole conversation in view, the block
  holds quotes only in that case; otherwise it is `(empty)`.
- **Correct value present (RQ4)**: at least 60% of the gold answer's words of four or more letters
  appear in the step's text. A word match, not the grader.
- **Check notes shown**: the final answer begins with `OK` or `VERDICT`, or mentions "the draft" in
  its first 200 characters.
- **Token shares**: `prompt_tokens` of each model call in `calls.jsonl.gz`, by step. The server did not
  report cache use.

## Scores with the 68 faulty answers left out

STALE 70.45% (mean of six cells), MEME 79.41%, LongMemEval-S 90.18% — reported in the paper's RQ5;
`recompute_steps.py`, line `without them: …`.
