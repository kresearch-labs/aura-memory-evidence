# Logbook — evidence

Everything behind the numbers in the paper *Logbook: Long-Term Agent Memory Built on the Conversation Itself* (King, [https://doi.org/10.5281/zenodo.25215222](https://doi.org/10.5281/zenodo.25215222)): every graded answer, every step of every question, the test harness,
scripts that recompute the numbers, and the paper source.

- Logbook is the memory design of Aura: [kresearch-labs/aura-agent](https://github.com/kresearch-labs/aura-agent)
- Answers for re-grading with each benchmark's original grader: [`answers/`](answers/)

## 💡 Why this repository exists

> [!NOTE]
> **Claims about AI are cheap.** Most come with a chart and nothing behind it.

The paper reports 70.75% on STALE, 78.85% on MEME and 90.40% on LongMemEval-S, graded by a different
grader than the benchmark papers used. So every number should be something **you can check yourself**,
and every answer something **you can re-grade with the original grader**.

| What's here | Why it matters |
|---|---|
| 📂 Every graded row and every question's full trace | nothing is summarised away |
| ❌ The wrong answers, and the 68 answers hit by a fault in the final check | left exactly as they happened |
| 🐍 Two scripts that recompute every number in the paper | only Python needed — check it in minutes |

Every run here was made on one consumer PC with a low-cost flash model through a public API, under the
limits stated in the paper. One run, all questions, no exclusions.

## What is here

| Folder | Paper section | What it holds |
|---|---|---|
| `results/s1` … `results/s11` | Results (RQ1) | The 11 parallel shards of the run. `stale.jsonl`, `meme.jsonl`, `lme.jsonl`: one graded row per scenario / episode / question, with the answer, the grader's verdict and reasoning, and the harness's own diagnosis. `run_info.json`: model, grader, seed and memory settings. `REPORT.md`, `DIAGNOSIS.md`: the harness's per-shard summaries. |
| `results/shards` | — | The id list each shard ran, its completion checks and its log. |
| `answers/` | Procedure | Every final answer with our grader's verdict, for re-grading with each benchmark's original grader; and the 119 failed MEME cascade answers, labelled. |
| `harness/` | Experimental Setup | The exact harness: `bench.py` (feeding the chats, asking, grading), `run_sample.py` (the shard runner), the three id lists, and the benchmark authors' own grading code in `upstream/` (MIT, see `upstream/NOTICE.md`). |
| `paper/` | — | LaTeX source of the paper (ACL style) and the built PDF. Compile `main.tex` with pdfLaTeX + BibTeX. |

**Traces** (1.26 GB) are in `aura-memory-evidence-traces.zip`, attached to this repository's GitHub
Release. Unzip it at the repository root and every question's trace lands in `results/s*/traces/`: each
model call with its messages and token counts (`calls.jsonl.gz`), what memory showed
(`facts_shown.md`), the final answer (`answer.txt`), the events (`events.jsonl`), and each test
conversation's chat files, index and change links.

## Check the numbers

Scores (needs only Python):

```bash
python recompute_scores.py
```

Per-step numbers — where failures come from, the change links, the final check, token cost (unzip the
traces first):

```bash
python recompute_steps.py
```

`VERIFY.md` lists every number in the paper and the line of output it comes from.

## Models and grading

- Answering model: GLM-5.3 Flash (recorded as `glm5.3flash`), for every call of the agent.
- Grader: Kimi-K3, a different model family, with each benchmark's own grading prompts. These are not
  the graders used in the benchmark papers, so the scores are not direct comparisons with theirs.
- Benchmarks: STALE (Chao et al. 2026, arXiv:2605.06527), MEME (Jung et al. 2026, arXiv:2605.12477),
  LongMemEval-S (Wu et al. 2025, arXiv:2410.10813). The datasets are not copied here; the harness
  checks their published checksums.

## Privacy

Personal paths, the model server's address and machine names were replaced with placeholders such as
`<PROJECT>` and `<MODEL_ENDPOINT_URL>`. No keys or credentials are included.

## Licence

See `LICENSE`: records, documents and the paper under CC BY 4.0; scripts under MIT; third-party
content under its own terms.
