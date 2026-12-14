"""Recompute the paper's headline scores from the graded result rows.

Needs only Python 3 (standard library). Run from the repository root:

    python recompute_scores.py

Reads results/s*/stale.jsonl, meme.jsonl and lme.jsonl (11 shards, every question of the run) and
prints STALE (per cell and mean of six), MEME (per task and mean of six, after the changes, with the
benchmark's trivial-pass filter) and LongMemEval-S (per type and overall).
"""
from __future__ import annotations

import collections
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(name: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(os.path.join(HERE, "results", "s*", name))):
        with open(f, encoding="utf-8") as fh:
            out += [json.loads(ln) for ln in fh if ln.strip()]
    return out


def pct(a: int, b: int) -> str:
    return f"{a}/{b} = {100 * a / b:.2f}%"


def stale() -> None:
    rs = rows("stale.jsonl")
    ids = [r["id"] for r in rs]
    print(f"STALE: {len(rs)} scenarios ({len(set(ids))} unique), {3 * len(rs)} questions")
    names = {1: "state resolution", 2: "premise resistance", 3: "implicit policy adaptation"}
    cells = []
    for t in ("T1", "T2"):
        for d in (1, 2, 3):
            g = [r for r in rs if r["type"] == t]
            a = sum(1 for r in g if r[f"dim{d}_pass"])
            cells.append(a / len(g))
            print(f"  {t} {names[d]:28s} {pct(a, len(g))}")
    total = sum(r[f"dim{d}_pass"] for r in rs for d in (1, 2, 3))
    print(f"  all questions                   {pct(total, 3 * len(rs))}")
    print(f"  mean of the six cells           {100 * sum(cells) / 6:.2f}%  (paper: 70.75%)\n")


def meme() -> None:
    rs = rows("meme.jsonl")
    print(f"MEME: {len(rs)} episodes ({len({r['id'] for r in rs})} unique)")
    tasks = ("ER", "Agg", "Tr", "Del", "Cas", "Abs")
    label = {"ER": "exact recall", "Agg": "aggregation", "Tr": "tracking", "Del": "deletion",
             "Cas": "cascade", "Abs": "absence"}
    rates = []
    for t in tasks:
        cells = [c for r in rs for c in r["rows"] if c["phase"] == "after" and c["task"] == t]
        # Deletion, Cascade, Absence: only answers also right before the change count (trivial-pass filter)
        ok = sum((c.get("pass_type") == "real") if t in ("Del", "Cas", "Abs") else bool(c["pass"])
                 for c in cells)
        rates.append(ok / len(cells))
        print(f"  {label[t]:14s} {pct(ok, len(cells))}")
    before = [c for r in rs for c in r["rows"] if c["phase"] == "before"]
    print(f"  before the changes {pct(sum(bool(c['pass']) for c in before), len(before))}")
    print(f"  mean of the six tasks {100 * sum(rates) / 6:.2f}%  (paper: 78.85%)\n")


def lme() -> None:
    rs = rows("lme.jsonl")
    print(f"LongMemEval-S: {len(rs)} questions ({len({r['id'] for r in rs})} unique)")
    by = collections.defaultdict(lambda: [0, 0])
    for r in rs:
        t = r["type"].split("/")[0]
        by[t][0] += bool(r["pass"])
        by[t][1] += 1
    for t, (a, b) in sorted(by.items()):
        print(f"  {t:26s} {pct(a, b)}")
    ab = [r for r in rs if r["type"].endswith("/abs")]
    print(f"  no answer in the history  {pct(sum(bool(r['pass']) for r in ab), len(ab))}")
    print(f"  overall                   {pct(sum(bool(r['pass']) for r in rs), len(rs))}  (paper: 90.40%)")


if __name__ == "__main__":
    stale()
    meme()
    lme()
