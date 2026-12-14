# Aura memory benchmark answers — STALE, MEME, LongMemEval-S

The final answers of the Aura agent on three long-term memory benchmarks, with our grader's verdict for each,
released so that anyone can re-grade them with each benchmark's original grader.

Paper: *Logbook: Long-Term Agent Memory Built on the Conversation Itself* (King).
Code: https://github.com/kresearch-labs/aura-agent

## What was run

- Answering model: GLM-5.3 Flash, for every call of the agent. One configuration, the agent's defaults.
- Grader: Kimi-K3, with each benchmark's own grading prompts. This is **not** the grader used in the
  benchmark papers, which is why these answers are released.
- One run, all questions, no exclusions.

| File | Questions | Our score |
|---|---|---|
| `stale_answers.jsonl` | 1,200 (400 scenarios × 3) | 70.75% (mean of six cells) |
| `meme_answers.jsonl` | 1,060 (680 after the changes, 380 before) | 78.85% (mean of six tasks, after the changes) |
| `longmemeval_s_answers.jsonl` | 500 | 90.40% |

## Cascade answers the grader fails

`meme_cascade_failed_119.jsonl` holds MEME's 119 failed cascade answers, each labelled (A: right value
plus the old one; B: right value as the outcome of the person's rule or left for them to confirm; C:
wrong) with a one-line reason. See the paper's RQ4.

## Fields

**STALE** — `scenario_id` (the dataset's scenario id), `type` (T1 / T2), `dimension`
(state_resolution, premise_resistance, implicit_policy_adaptation), `answer`, `grader_pass`,
`grader_reasoning`, `check_note_shown`.

**MEME** — `episode_id`, `phase` (before / after the change), `task` (ER exact recall, Agg aggregation,
Tr tracking, Del deletion, Cas cascade, Abs absence), `entity`, `question`, `gold`, `answer`, `grader_pass`,
`pass_type` (for Del/Cas/Abs after the change: `real` = also right before the change; only `real` counts,
the benchmark's trivial-pass filter), `grader_reasoning`, `check_note_shown`.

**LongMemEval-S** — `question_id`, `question_type` (`/abs` = questions with no answer in the history),
`answer`, `grader_pass`, `grader_raw`, `check_note_shown`.

`check_note_shown` is `true` for 68 of the 2,760 answers in which, because of a fault, the person was
shown the final check's own notes ("OK — the draft is correct. Audit: …") instead of the answer. They are
kept as they were graded; the paper reports scores with them left out as well.

## Re-grading

STALE and LongMemEval-S files hold only ids and answers, not benchmark text: join them to the original
datasets (STALE: `T1_T2_400_FULL.json`, LongMemEval: `longmemeval_s_cleaned.json`) by id, then run each
benchmark's own grader on `answer`. MEME rows carry the question and gold answer and can be graded directly.

- STALE — Chao et al. 2026, arXiv:2605.06527, https://github.com/icedreamc/STALE
- MEME — Jung et al. 2026, arXiv:2605.12477 (dataset CC BY 4.0; questions and gold answers in
  `meme_answers.jsonl` are from it)
- LongMemEval — Wu et al. 2025, arXiv:2410.10813

## Licence

The answers and verdicts: CC BY 4.0. MEME questions and gold answers: CC BY 4.0, from the MEME dataset
(Jung et al. 2026).
