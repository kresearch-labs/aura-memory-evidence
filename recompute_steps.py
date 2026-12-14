"""Recompute the paper's per-step numbers (RQ2-RQ5) from the saved traces.

Needs only Python 3 (standard library). First download aura-memory-evidence-traces.zip from this
repository's GitHub Release and unzip it at the repository root (the traces land in
results/s*/traces/). Then:

    python recompute_steps.py

What it prints, and where it is in the paper:
  RQ2  wrong answers whose deciding evidence was in the answer call (the harness's own label)
  RQ3  STALE right / wrong by whether the memory block paired an earlier exchange with a later one
  RQ4  MEME: share of questions whose correct value's words appear in each step's text
  RQ5  final check: how often it ran, in doubt mode, changed the answer; the 68 answers that show
       the check's own notes; input tokens per question and their share by step
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def load(name: str) -> list[tuple[str, dict]]:
    out = []
    for f in sorted(glob.glob(os.path.join(RES, "s*", name))):
        shard = os.path.basename(os.path.dirname(f))
        with open(f, encoding="utf-8") as fh:
            out += [(shard, json.loads(ln)) for ln in fh if ln.strip()]
    return out


def questions() -> list[dict]:
    """Every graded question: benchmark, cell, pass, trace folder, gold, harness diagnosis."""
    qs = []
    for shard, r in load("stale.jsonl"):
        for d in (1, 2, 3):
            qs.append(dict(bench="stale", cat=f"{r['type']}-dim{d}", ok=bool(r[f"dim{d}_pass"]),
                           trace=os.path.join(RES, shard, r["info"][f"dim{d}"]["trace"]), gold="",
                           diag=(r.get("diagnosis") or {}).get(f"dim{d}") or {}))
    for shard, r in load("meme.jsonl"):
        for c in r["rows"]:
            after = c["phase"] == "after"
            ok = ((c.get("pass_type") == "real") if after and c["task"] in ("Cas", "Abs", "Del")
                  else bool(c["pass"]))
            qs.append(dict(bench="meme", cat=c["phase"] + "-" + c["task"], ok=ok,
                           trace=os.path.join(RES, shard, c["info"]["trace"]), gold=c["gold"],
                           diag=c.get("diagnosis") or {}))
    for shard, r in load("lme.jsonl"):
        qs.append(dict(bench="lme", cat=r["type"], ok=bool(r["pass"]),
                       trace=os.path.join(RES, shard, r["trace"]), gold=str(r["gold"]),
                       diag=r.get("diagnosis") or {}))
    return qs


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", str(s).lower())


def has_gold(text: str, gold: str):
    """Word match: at least 60% of the gold answer's words of 4+ letters appear in the text."""
    keys = [w for w in norm(gold).split() if len(w) > 3]
    if not keys:
        return None
    t = norm(text)
    return sum(w in t for w in keys) / len(keys) >= 0.6


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def check_note_shown(final: str) -> bool:
    """The fault: the check's own notes ('OK - the draft is correct. Audit: ...') shown as the answer."""
    return bool(re.match(r"^\W*(OK|VERDICT)\b", final.strip(), re.I)) or "the draft" in final[:200].lower()


def trace_steps(q: dict) -> dict:
    calls_path = os.path.join(q["trace"], "calls.jsonl.gz")
    with gzip.open(calls_path, "rt", encoding="utf-8", errors="replace") as fh:
        calls = [json.loads(ln) for ln in fh.read().split("\n") if ln.strip()]
    tok = collections.Counter()
    draft = synth = ""
    doubt = checked = False
    for c in calls:
        ms = c.get("messages") or []
        first = str(ms[0].get("content", "")) if ms else ""
        last = str(ms[-1].get("content", "")) if ms else ""
        if "A check for Aura" in last:
            step, checked, doubt = "check", True, "WORK MODE: DOUBT" in last
        elif first.startswith("You are a classifier"):
            step = "first_look"
        elif first.startswith("Below are earlier exchanges"):
            step, synth = "true_now", c.get("reply") or ""
        elif str(c.get("side")) == "False" or (c.get("tools_sent") and "You are Aura" in first):
            step, draft = "answer", c.get("reply") or draft
        else:
            step = "other"
        tok[step] += int((c.get("usage") or {}).get("prompt_tokens") or 0)
    box = read(os.path.join(q["trace"], "facts_shown.md"))
    final = read(os.path.join(q["trace"], "answer.txt"))
    events = [json.loads(ln) for ln in read(os.path.join(q["trace"], "events.jsonl")).split("\n") if ln.strip()]
    changed = any(e.get("kind") == "answer_checked" and (e.get("data") or {}).get("changed") for e in events)
    return dict(tok=tok, checked=checked, doubt=doubt, changed=changed,
                pair=" changes #" in box,                       # an earlier exchange shown with a later one that changes it
                note=check_note_shown(final),
                g_syn=has_gold(synth, q["gold"]) if q["gold"] else None,
                g_draft=has_gold(draft, q["gold"]) if q["gold"] else None,
                g_final=has_gold(final, q["gold"]) if q["gold"] else None)


def pct(a: int, b: int) -> str:
    return f"{a}/{b} = {100 * a / b:.1f}%" if b else "-"


def main() -> None:
    qs = questions()
    missing = [q for q in qs if not os.path.exists(os.path.join(q["trace"], "calls.jsonl.gz"))]
    if missing:
        raise SystemExit(f"{len(missing)} traces missing: unzip aura-memory-evidence-traces.zip at the repository root")
    for q in qs:
        q.update(trace_steps(q))
    print(f"traces read: {len(qs)}\n")

    for b, name in (("stale", "STALE"), ("meme", "MEME"), ("lme", "LongMemEval-S")):
        g = [q for q in qs if q["bench"] == b and not q["cat"].startswith("before")]
        wrong = [q for q in g if not q["ok"]]
        cls = collections.Counter(q["diag"].get("class") for q in wrong)
        print(f"== {name}: {len(g)} graded questions")
        print(f"  RQ2 wrong answers {len(wrong)}: evidence in view {cls['in_view_but_wrong']}, "
              f"never looked {cls['never_looked']}, failed only by the before-change rule {cls['pass']}")
        p = [q for q in g if q["pair"]]
        n = [q for q in g if not q["pair"]]
        print(f"  RQ3 right with an old->new pair shown {pct(sum(q['ok'] for q in p), len(p))}, "
              f"without {pct(sum(q['ok'] for q in n), len(n))}")
        if b == "stale":
            for c in sorted({q['cat'] for q in g}):
                pc = [q for q in p if q["cat"] == c]
                nc = [q for q in n if q["cat"] == c]
                print(f"      {c}: pair {sum(q['ok'] for q in pc)}/{len(pc)}, no pair {sum(q['ok'] for q in nc)}/{len(nc)}")
        if b == "meme":
            gg = [q for q in g if q["g_final"] is not None]
            for k, lab in (("g_syn", "what is true now"), ("g_draft", "draft answer"), ("g_final", "final answer")):
                print(f"  RQ4 correct value's words in {lab}: {pct(sum(bool(q[k]) for q in gg), len(gg))}")
        ch = [q for q in g if q["changed"]]
        kept = [q for q in g if q["checked"] and not q["changed"]]
        print(f"  RQ5 check ran {pct(sum(q['checked'] for q in g), len(g))}, doubt mode {pct(sum(q['doubt'] for q in g), len(g))}, "
              f"changed the answer {pct(len(ch), len(g))}")
        print(f"      right when changed {pct(sum(q['ok'] for q in ch), len(ch))}, when kept {pct(sum(q['ok'] for q in kept), len(kept))}")
        tok = collections.Counter()
        for q in g:
            tok.update(q["tok"])
        total = sum(tok.values())
        print(f"      input tokens per question {total / len(g):,.0f}: answer {100 * tok['answer'] / total:.1f}%, "
              f"final check {100 * tok['check'] / total:.1f}%, first look + what is true now "
              f"{100 * (tok['first_look'] + tok['true_now']) / total:.1f}%\n")

    notes = [q for q in qs if q["note"]]
    graded = [q for q in notes if not q["cat"].startswith("before")]
    print(f"check notes shown instead of the answer: {len(notes)} of {len(qs)} answers; "
          f"{sum(not q['ok'] for q in graded)} of the graded ones were graded wrong")

    # the scores with those answers left out (STALE and MEME: mean of six cells / tasks)
    def mean_of_cells(rows: list[dict]) -> float:
        cells = collections.defaultdict(list)
        for q in rows:
            cells[q["cat"]].append(q["ok"])
        return 100 * sum(sum(v) / len(v) for v in cells.values()) / len(cells)
    kept = [q for q in qs if not q["note"] and not q["cat"].startswith("before")]
    lme_kept = [q for q in kept if q["bench"] == "lme"]
    print(f"without them: STALE {mean_of_cells([q for q in kept if q['bench'] == 'stale']):.2f}%, "
          f"MEME {mean_of_cells([q for q in kept if q['bench'] == 'meme']):.2f}%, "
          f"LongMemEval-S {100 * sum(q['ok'] for q in lme_kept) / len(lme_kept):.2f}%")


if __name__ == "__main__":
    main()
