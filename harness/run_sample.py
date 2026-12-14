"""Runs a memory test (default: the 200 STALE type-2 cases) on the
Aura in this folder, in parallel shards, then prints the summary. Works on Windows, macOS and Linux.

    python run_sample.py --data <folder>
    python run_sample.py --summary-only               # summaries of a finished run
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE / "bench-memory"
SRC = HERE / "aura-src" / "src"
OUT = BENCH / "results-run"
VARIANTS = {"run": "0"}                    # one run: memory works one way now


def ping(model: str, url: str) -> str:
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": "say ok"}]}).encode()
    req = urllib.request.Request(url + "/chat/completions", body,
                                       {"Content-Type": "application/json",
                                        "Authorization": f"Bearer {os.environ.get('BENCH_API_KEY', 'x')}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return "ok" if json.load(r)["choices"][0]["message"] else "no reply"
    except Exception as e:                                  # noqa: BLE001
        msg = getattr(e, "read", lambda: b"")()[:300].decode("utf-8", "replace")
        return f"FAILED: {e!r} {msg}"


def scores(folder: Path) -> dict:
    st = {"T1": [0, 0], "T2": [0, 0]}
    meme: dict[str, list[int]] = {}
    for f in folder.glob("s*/stale.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            for d in ("dim1", "dim2", "dim3"):
                st[r["type"]][0] += bool(r.get(d + "_pass"))
                st[r["type"]][1] += 1
    for f in folder.glob("s*/meme.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            for row in json.loads(line)["rows"]:
                k = f"{row['phase'][0]}:{row['task']}"
                meme.setdefault(k, [0, 0])
                meme[k][0] += bool(row["pass"])
                meme[k][1] += 1
    lme: dict[str, list[int]] = {}
    for f in folder.glob("s*/lme.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            lme.setdefault(r["type"], [0, 0])
            lme[r["type"]][0] += bool(r.get("pass"))
            lme[r["type"]][1] += 1
    return {"STALE T1": st["T1"], "STALE T2": st["T2"],
            "MEME": [sum(v[0] for v in meme.values()), sum(v[1] for v in meme.values())],
            **{f"  MEME {k}": v for k, v in sorted(meme.items())},
            "LongMemEval": [sum(v[0] for v in lme.values()), sum(v[1] for v in lme.values())],
            **{f"  LME {k}": v for k, v in sorted(lme.items())}}


def summary() -> None:
    done = [v for v in VARIANTS if (OUT / v).is_dir()]
    if not done:
        print("no results yet")
        return
    table = {v: scores(OUT / v) for v in done}
    rows = list(next(iter(table.values())).keys())
    print("\n=== summary (labelling " + " vs ".join(done) + ") ===")
    print(f"{'':16}" + "".join(f"{('label ' + v):>16}" for v in done))
    for r in rows:
        cells = []
        for v in done:
            p, n = table[v].get(r, [0, 0])
            cells.append(f"{p}/{n}" + (f" ({100 * p / n:.0f}%)" if n else ""))
        print(f"{r:16}" + "".join(f"{c:>16}" for c in cells))
    for v in done:
        rows = []
        for f in (OUT / v / "shards").glob("checks*.jsonl"):
            rows += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        print(f"\nfinal check: ran {len(rows)} times, changed the answer {sum(r['changed'] for r in rows)} times")
    pack = HERE / f"results-{time.strftime('%Y%m%d-%H%M')}.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as z:
        for p in OUT.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(HERE))
    print(f"\nresults packed: {pack}  (bring this file back)")


def run_variant(name: str, a, data: Path, ids: list[str]) -> None:
    out = OUT / name
    shards = [ids[i::a.shards] for i in range(a.shards)]
    (out / "shards").mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "AURA_SRC": str(SRC), "PYTHONIOENCODING": "utf-8", "BENCH_URL": a.url,
           "BENCH_DATA": str(data), "AURA_MEMORY_LABEL": VARIANTS[name]}
    procs = []
    for n, part in enumerate(shards, 1):
        if not part:
            continue
        idf = out / "shards" / f"ids{n}.txt"
        env["AURA_CHECK_LOG"] = str((out / "shards" / f"checks{n}.jsonl").resolve())
        idf.write_text("\n".join(part) + "\n")
        log = open(out / "shards" / f"s{n}.log", "w", encoding="utf-8")
        benches = ",".join(sorted({p.split(":")[0] for p in part}))
        cmd = [sys.executable, str(BENCH / "bench.py"), "run", "--out", f"results-run/{name}/s{n}",
               "--ids", str(idf), "--bench", benches, "--model", a.model,
               "--judge-model", a.judge_model, "--systems", "aura", "--budget-usd", "0"]
        procs.append((n, subprocess.Popen(cmd, cwd=BENCH, env=dict(env), stdout=log, stderr=subprocess.STDOUT), log))
        print(f"[label {name}] shard {n}: {len(part)} cases started")
    for n, p, log in procs:
        p.wait()
        log.close()
        print(f"[label {name}] shard {n} finished (exit {p.returncode})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", type=int, default=6)
    ap.add_argument("--model", default="glm-5.3:cloud")
    ap.add_argument("--judge-model", default="deepseek-v4-pro:cloud")
    ap.add_argument("--url", default=os.environ.get("BENCH_URL", "http://localhost:11434/v1"))
    ap.add_argument("--data", default=os.environ.get("BENCH_DATA", ""),
                    help="folder that has T1_T2_400_FULL.json and meme_filler32k.json")
    ap.add_argument("--variants", default="run", help="one run")
    ap.add_argument("--ids", default="stale-t2-200",
                    help="an id list in ids/: stale-t2-200 (default), stale-400, all30")
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()
    if a.summary_only:
        return summary()
    variants = [v.strip() for v in a.variants.split(",") if v.strip() in VARIANTS]
    if not variants:
        sys.exit("--variants takes run")
    data = Path(a.data) if a.data else BENCH / "data"
    missing = [f for f in ("T1_T2_400_FULL.json", "meme_filler32k.json", "longmemeval_s_cleaned.json")
               if not (data / f).exists()]
    if missing:
        sys.exit(f"not found in {data}: {', '.join(missing)} — pass --data <your data folder>")
    for m in (a.model, a.judge_model):
        r = ping(m, a.url)
        print(f"{m}: {r}")
        if r != "ok":
            sys.exit("the model server refused — check Ollama is running and signed in")
    ids = [x for x in (HERE / "ids" / f"{a.ids}.txt").read_text().split() if x]
    for v in variants:
        run_variant(v, a, data, ids)
    summary()


if __name__ == "__main__":
    main()
