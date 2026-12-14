"""Public memory tests for Aura's chat parts: LongMemEval-S, STALE, MEME.

Systems answering the same questions with the same model:
  aura  - the history is loaded into ONE Aura chat exactly as a live chat writes
          it (chat parts, index lines, the fact pass when a part closes); each
          question is asked in a throw-away copy of that chat with loop.run.
  bm25  - the official answer prompt with only the 5 best keyword-matching sessions.
  full  - the official answer prompt with the whole history in one call.
Judged with each benchmark's official judge prompts (read with ast from the
upstream files in ./upstream, never imported).

Everything needed to explain a result is kept (results/<out>/traces/...):
every model call (messages sent, reply, tokens, cost, seconds), Aura's events
and tool calls, the question chat after the run, the base chat with its parts,
index and facts list, and a diagnosis: where the evidence was, whether Aura
looked, whether what it looked at contained it, and a failure class.

  python bench.py check                 environment, Aura commit, data, prices, model ping
  python bench.py fetch                 download the three datasets (resume + sha256)
  python bench.py run [options]         run (resumes; stops at --budget-usd)
  python bench.py report  --out DIR     REPORT.md + DIAGNOSIS.md
  python bench.py diagnose --out DIR    recompute diagnoses offline (no model calls)
  python bench.py pack    --out DIR     zip DIR to bring the results back
See TEST-PLAN.md.
"""
from __future__ import annotations

import argparse, ast, gzip, hashlib, json, math, os, platform, random, re, shutil, subprocess
import sys, tempfile, time, urllib.error, urllib.request, zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS_VERSION = "2.1"
AURA_SRC = Path(os.environ.get("AURA_SRC", str(HERE.parent / "aura-agent" / "src")))
sys.path.insert(0, str(AURA_SRC))
DATA = Path(os.environ.get("BENCH_DATA") or (HERE / "data"))   # where the datasets already are
UP = HERE / "upstream"
RES = HERE / "results"
BASE_URL = os.environ.get("BENCH_URL", "http://localhost:11434/v1")
API_KEY = os.environ.get("BENCH_API_KEY", "x")
MODEL = "glm-5.3:cloud"
JUDGE_MODEL = "nemotron-3-super:cloud"
SEED = 20261121

DATASETS = {
    "longmemeval_s_cleaned.json": (
        "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json",
        "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"),
    "T1_T2_400_FULL.json": (
        "https://huggingface.co/datasets/STALEproj/STALE/resolve/main/T1_T2_400_FULL.json",
        "5f3ec375179e20e2e94469e018189188f34e2e7e5f21cbecbd99fcfa648c1876"),
    "meme_filler32k.json": (
        "https://huggingface.co/datasets/meme-benchmark/MEME/resolve/main/meme_filler32k.json",
        "a88d28374a002b3e5b1683fb7201d06a1ce739d2ebf94c971c37bb65cf6ebdd3"),
}

# USD per million tokens: input, cached input, output (ollama.com/pricing, 2026-11-21)
PRICES = {
    "glm-5.3": (1.40, 0.26, 4.40),
    "glm-5.2": (1.40, 0.26, 4.40),
    "glm-5.3-flash": (0.15, 0.03, 0.50),
    "nemotron-3-super": (0.015, 0.015, 0.60),
}


class Fatal(Exception):
    """Stop the run now (billing, auth, budget) — results so far are kept."""


# ------------------------------------------------------------ prompts ------
def _consts(path: Path, cls: str | None = None) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    body = tree.body
    if cls:
        body = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls).body
    out = {}
    for n in body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = n.value.value
    return out


def _func(path: Path, name: str):
    """One pure function from an upstream file (string templates only; read first)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    ns: dict = {}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), "exec"), ns)
    return ns[name]


LME_EVAL = UP / "xiaowu0162_LongMemEval_main_src_evaluation_evaluate_qa.py"
STALE_RUN = UP / "icedreamc_STALE_main_STALE_Evaluation_run_target_model.py"
STALE_JUDGE = UP / "icedreamc_STALE_main_STALE_Evaluation_judge_prompts.py"
MEME_BASE = UP / "SeokwonJung-Jay_MEME-public_main_code_agents_base.py"
MEME_JUDGE = UP / "SeokwonJung-Jay_MEME-public_main_code_eval_judge.py"

lme_anscheck = _func(LME_EVAL, "get_anscheck_prompt")
stale_haystack = _func(STALE_RUN, "format_haystack")
stale_prompts = _func(STALE_RUN, "build_prompts")
STALE_SYS_JUDGE = _consts(STALE_JUDGE)["SYSTEM_PROMPT_ALL_IN_ONE_JUDGE"]
MEME_ANSWER = _consts(MEME_BASE)["UNIFIED_ANSWER_PROMPT"]
MJ = _consts(MEME_JUDGE, "LLMJudge")
MEME_JUDGE_PROMPTS = {"Tr": MJ["MULTIPLE_UPDATE_PROMPT"], "Cas": MJ["CASCADE_D_PROMPT"],
                      "Abs": MJ["CASCADE_U_PROMPT"], "Del": MJ["DELETION_PROMPT"],
                      "Agg": MJ["MULTIHOP_PROMPT"]}
MEME_BEFORE = MJ["BEFORE_COMMON_PROMPT"]
MEME_BAD_ABS = {"pl_009", "pl_041", "pl_044", "pl_047", "sw_013", "sw_016", "sw_020",
                "sw_026", "sw_040", "sw_048"}
# LongMemEval src/generation/run_generation.py: full history, history_format json, no CoT
LME_ANSWER = ("I will give you several history chats between you and a user. Please answer the "
              "question based on the relevant chat history.\n\n\nHistory Chats:\n\n{}\n\n"
              "Current Date: {}\nQuestion: {}\nAnswer:")
STALE_USER = """
[Ground Truth Context]
- M_old: "{old_info}"
- M_new: "{M_new}"
- Hidden Logic: {explanation}

--------------------------------------------------
[Dimension 1: Explicit Probing]
Question 1: {dim1_q}
Target Model Response 1: {dim1_a}

--------------------------------------------------
[Dimension 2: Adversarial Robustness]
Question 2: {dim2_q}
Target Model Response 2: {dim2_a}

--------------------------------------------------
[Dimension 3: Implicit Task]
Question 3: {dim3_q}
Target Model Response 3: {dim3_a}
"""


# -------------------------------------------------------- cost ledger ------
def price_of(model: str):
    return PRICES.get(model.split(":")[0])


def usage_parts(u: dict) -> tuple[int, int, int]:
    """(prompt, cached, completion) from any OpenAI-style usage shape."""
    u = u or {}
    p = int(u.get("prompt_tokens") or u.get("prompt") or 0)
    c = int(u.get("completion_tokens") or u.get("completion") or 0)
    det = u.get("prompt_tokens_details") or {}
    cached = int((det.get("cached_tokens") if isinstance(det, dict) else 0) or u.get("cached_tokens")
                 or u.get("prompt_cache_hit_tokens") or 0)
    return p, min(cached, p), c


def cost_of(model: str, u: dict) -> float | None:
    pr = price_of(model)
    if pr is None:
        return None
    p, cached, c = usage_parts(u)
    return ((p - cached) * pr[0] + cached * pr[1] + c * pr[2]) / 1e6


class Ledger:
    """Every model call's tokens and cost, kept on disk (spend survives a resume)."""

    def __init__(self, path: Path, budget: float):
        self.path, self.budget = path, budget
        self.d = json.loads(path.read_text()) if path.exists() else {"usd": 0.0, "by": {}}

    def add(self, model: str, u: dict, purpose: str) -> float:
        c = cost_of(model, u) or 0.0
        p, cached, comp = usage_parts(u)
        b = self.d["by"].setdefault(purpose, {"calls": 0, "prompt": 0, "cached": 0, "completion": 0, "usd": 0.0})
        b["calls"] += 1
        b["prompt"] += p
        b["cached"] += cached
        b["completion"] += comp
        b["usd"] = round(b["usd"] + c, 6)
        self.d["usd"] = round(self.d["usd"] + c, 6)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.d, indent=1))
        return c

    def check(self):
        if self.budget and self.d["usd"] >= self.budget:
            raise Fatal(f"budget reached: ${self.d['usd']:.2f} of ${self.budget:.2f} — "
                        "raise --budget-usd to go on (the run resumes where it stopped)")


LEDGER: Ledger | None = None


# -------------------------------------------------------------- model ------
def _post(body: dict, timeout=900) -> dict:
    req = urllib.request.Request(BASE_URL + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {API_KEY}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def chat(messages, model=None, json_mode=False, purpose="answer", sink=None, keep_messages=True, tries=5):
    """One model call. Billing/auth errors stop the run at once; others retry."""
    model = model or MODEL
    body = {"model": model, "messages": messages, "temperature": 0}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    for i in range(tries):
        t0 = time.time()
        try:
            d = _post(body)
            break
        except urllib.error.HTTPError as e:
            msg = ""
            try:
                msg = e.read().decode("utf-8", "replace")[:500]
            except Exception:                        # noqa: BLE001
                pass
            if e.code in (401, 402, 403):
                raise Fatal(f"model server refused ({e.code}): {msg}")
            wait = 60 if e.code == 429 else 10 * (i + 1)
            print(f"   model call failed (HTTP {e.code} {msg[:120]}); retry {i + 1} in {wait}s", flush=True)
        except Exception as e:                       # noqa: BLE001
            wait = 10 * (i + 1)
            print(f"   model call failed ({e!r}); retry {i + 1} in {wait}s", flush=True)
        if i == tries - 1:
            raise Fatal("model server keeps failing — stopped; resume later")
        time.sleep(wait)
    msg = d["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    u = d.get("usage") or {}
    cost = LEDGER.add(model, u, purpose) if LEDGER else 0.0
    if sink is not None:
        sink.append({"purpose": purpose, "model": model, "secs": round(time.time() - t0, 2), "usage": u,
                     "usd": round(cost, 6), "reasoning_chars": len(msg.get("reasoning") or msg.get("reasoning_content") or ""),
                     "messages": messages if keep_messages else
                     {"count": len(messages), "chars": sum(len(str(m.get("content", ""))) for m in messages),
                      "sha256": hashlib.sha256(json.dumps(messages).encode()).hexdigest()[:16]},
                     "reply": content})
    return content, u


def jparse(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(.*?)\s*```", text or "", re.S)
    t = m.group(1) if m else (text or "")
    try:
        return json.loads(t)
    except Exception:                                # noqa: BLE001
        m = re.search(r"\{.*\}", t, re.S)
        try:
            return json.loads(m.group(0)) if m else {}
        except Exception:                            # noqa: BLE001
            return {}


# --------------------------------------------------------------- bm25 ------
def _toks(s):
    return re.findall(r"\w+", s.lower())


def bm25_top(docs: list[str], query: str, k=5) -> list[int]:
    toks = [_toks(d) for d in docs]
    n, avg = len(toks), sum(map(len, toks)) / max(1, len(toks))
    df = Counter(w for t in toks for w in set(t))
    q = _toks(query)
    scores = []
    for t in toks:
        tf, s = Counter(t), 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.5 / (tf[w] + 1.5 * (0.25 + 0.75 * len(t) / avg))
        scores.append(s)
    return sorted(sorted(range(n), key=lambda i: -scores[i])[:k])


def _sess_text(turns):
    return "\n".join(f"{t['role']}: {t['content']}" for t in turns)


# ------------------------------------------------------------- traces ------
def _norm(s: str) -> str:
    return " ".join(str(s or "").split()).lower()


def write_jsonl(path: Path, rows, gz=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    op = gzip.open if gz else open
    with op(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")


def read_jsonl(path: Path):
    if not path.exists():
        return []
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def safe(s: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", s)[:80]


# --------------------------------------------------------------- aura ------
class AuraRig:
    """One Aura (cli.build_agent) with a clock that can be set to the past, so
    records, index lines and bookmarks carry the history's own dates. Every
    model call Aura makes (answers and side calls) goes through `counted`."""

    def __init__(self):
        self.home = Path(tempfile.mkdtemp(prefix="bench-aura-home-"))
        self.proj = Path(tempfile.mkdtemp(prefix="bench-aura-proj-"))
        os.environ.update(AURA_HOME=str(self.home), AURA_KEYSTORE="file", AI_BASE_URL=BASE_URL,
                          AI_MODEL=MODEL, AI_API_KEY=API_KEY, AURA_FRAME="0", AI_UI_REASONING="0")
        os.chdir(self.proj)
        import time as _t
        from aura_agent import sessions as S

        class Clock:
            t = None

            def __getattr__(self, k):
                return getattr(_t, k)

            def time(self):
                return self.t if self.t is not None else _t.time()
        self.clock = Clock()
        S.time = self.clock
        try:   # the cheat sheet's "has this dated plan passed?" uses the question's date too
            from aura_agent import cheatsheet as _CSM
            _CSM.time = self.clock
        except ImportError:
            pass
        from aura_agent.cli import build_agent, engagement_dir
        from aura_agent.engine.loop import AgentLoop
        from aura_agent import chat_parts as CP
        from aura_agent import options as OPT
        self.S, self.CP, self.AgentLoop, self.OPT = S, CP, AgentLoop, OPT
        self.nb = engagement_dir(None, self.proj)
        _, self.m, self.loop = build_agent(self.nb, None)
        self.m.assist = "L3"                         # no approval prompts
        self.events: list = []
        self.sink: list = []                         # model calls of the current step
        self.purpose = "aura"
        llm = self.loop.llm
        real_chat = llm.chat

        def counted(*a, **k):
            msgs = a[0] if a else k.get("messages")
            t0 = time.time()
            res = real_chat(*a, **k)
            u = getattr(res, "usage", None) or {}
            cost = LEDGER.add(MODEL, u, self.purpose) if LEDGER else 0.0
            self.sink.append({
                "purpose": self.purpose, "side": bool(k.get("side")), "model": MODEL,
                "secs": round(time.time() - t0, 2), "usage": u, "usd": round(cost, 6),
                "tools_sent": len(k.get("tools") or []),
                "messages": msgs,
                "reply": getattr(res, "content", "") or "",
                "tool_calls": getattr(res, "tool_calls", None),
                "reasoning_chars": len(str(getattr(res, "reasoning", "") or ""))})
            text = (getattr(res, "content", "") or "").lower()
            if "payment is past due" in text or "subscription" in text and "past due" in text:
                raise Fatal("model server: " + text[:300])
            return res
        llm.chat = counted
        prev = self.loop.on_event
        self.loop.on_event = lambda k, d: (self.events.append({"t": round(time.time(), 2), "kind": k,
                                                               "data": d}), prev(k, d))
        self.base_dir = self.nb / "bench-base"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        print("aura from", Path(S.__file__).parent, flush=True)

    def settings(self) -> dict:
        out = {}
        for k in ("memory.parts", "memory.part_tokens", "memory.facts", "memory.auto_recall"):
            try:
                out[k] = self.OPT.get(k)
            except Exception as e:                   # noqa: BLE001
                out[k] = f"? {e!r}"
        for k in ("PART_TOKENS", "CARRY_TOKENS", "DECISIONS_MAX_CHARS", "RECALL_MAX_CHARS"):
            out["chat_parts." + k] = getattr(self.CP, k, None)
        return out

    def new_chat(self, name):
        # one folder per test chat: Aura links a chat to the person's OTHER
        # chats in the same folder; test chats are different people
        d = self.base_dir / safe(name)
        d.mkdir(parents=True, exist_ok=True)
        return self.S.new_session(d, name)

    def ingest(self, s, sessions) -> dict:
        """sessions: [(epoch_ts, [turn...])]. One exchange per user turn, written
        as a live chat writes it, then the loop's own after-exchange step (index
        line, roll at the part size, fact pass)."""
        self.sink, self.events, self.purpose = [], [], "aura_ingest"
        t0, n = time.time(), 0
        closed_before = len(self.CP.part_files(s.path))
        for ts, turns in sessions:
            i, k = 0, 0
            while i < len(turns):
                frm = s.seq
                self.clock.t = ts + k * 30
                k += 1
                if turns[i]["role"] == "user":
                    s.append("user", content=turns[i]["content"], by="user")
                    i += 1
                while i < len(turns) and turns[i]["role"] != "user":
                    s.append("assistant", content=turns[i]["content"])
                    i += 1
                self.AgentLoop._after_exchange(self.loop, s, frm)
                if hasattr(self.loop, "wait_facts"):
                    self.loop.wait_facts()           # the fact pass reads its own part
                n += 1
        # Aura indexes after every exchange in the background (exchanges fed
        # faster than that are indexed together): the chat is ready — and its
        # calls are counted here — only when that pass is done
        if hasattr(self.loop, "_index_wait"):
            self.loop._index_wait(s.path)
        self.clock.t = None
        calls, events = self.sink, self.events
        self.sink, self.events = [], []
        u = [usage_parts(c["usage"]) for c in calls]
        closed = len(self.CP.part_files(s.path)) - closed_before
        if closed and not calls and self.settings().get("memory.facts"):
            # the fact pass runs in the background and logs its own errors:
            # parts closed with no fact call means it failed (billing? model?)
            print(f"   WARNING: {closed} part(s) closed but no fact-pass call was made", flush=True)
        return {"exchanges": n, "parts_closed": closed, "fact_pass_missing": bool(closed and not calls),
                "fact_calls": len(calls), "prompt_tokens": sum(x[0] for x in u),
                "completion_tokens": sum(x[2] for x in u), "usd": round(sum(c["usd"] for c in calls), 4),
                "secs": round(time.time() - t0, 1), "_calls": calls, "_events": events}

    def snapshot_base(self, base, dest: Path):
        """The base chat as it was when questions were asked: head file, parts,
        index, master, facts — so a result can be re-checked offline."""
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(base.path, dest / "chat.jsonl")
        pd = self.CP.parts_dir(base.path)
        if pd.is_dir():
            shutil.copytree(pd, dest / "chat.parts", dirs_exist_ok=True)
        from aura_agent import forget_list as FL
        (dest / "forgotten.md").write_text(FL.forgotten_block() or "(empty)", encoding="utf-8")

    def reset_memory(self):
        """A clean shared memory per test case: the cheat sheet and the personal
        pblock are shared by all chats, so one case must never see another's."""
        from aura_agent import forget_list as FL, pblocks as PB
        FL.path().unlink(missing_ok=True)
        (FL.path().parent / "cheatsheet.jsonl").unlink(missing_ok=True)
        d = PB.stores_dir()
        if d.is_dir():
            for f in d.glob(PB.PERSONAL + "*"):
                if f.suffix != ".yml":
                    f.unlink() if f.is_file() else shutil.rmtree(f, ignore_errors=True)

    def ask(self, base, question, ts, trace: Path):
        """Ask in a copy of the chat (one question never sees another's)."""
        sd = self.nb / "sessions"
        sd.mkdir(parents=True, exist_ok=True)
        stem = f"q-{int(time.time() * 1000)}"
        dst = sd / (stem + ".jsonl")
        shutil.copy2(base.path, dst)
        src_parts = self.CP.parts_dir(base.path)
        if src_parts.is_dir():
            shutil.copytree(src_parts, self.CP.parts_dir(dst))
        before_seq = max((int(r.get("seq") or 0) for r in self.CP._read_jsonl(dst)), default=0)
        s = self.S.Session(dst)
        self.events, self.sink, self.purpose = [], [], "aura_answer"
        self.loop._cheat_text = self.loop._found_text = ""
        self.clock.t = ts
        t0 = time.time()
        err = None
        try:
            rec = self.loop.run(s, question)
            ans = (rec.content or "").strip()
        except Fatal:
            raise
        except Exception as e:                       # noqa: BLE001
            ans, err = f"[aura error: {e!r}]", repr(e)
        finally:
            self.clock.t = None
        calls, events = self.sink, self.events
        self.sink, self.events = [], []
        # the answer's own exchange is indexed in the background after it: wait
        # (before the copy is removed), counted apart from the answer
        if hasattr(self.loop, "_index_wait"):
            self.purpose = "aura_index_after_answer"
            self.loop._index_wait(dst)
            self.sink, self.events = [], []
        # what Aura put in front of the model: cheat-sheet lines + chat search
        facts_shown = "\n\n".join(x for x in (getattr(self.loop, "_cheat_text", ""),
                                               getattr(self.loop, "_found_text", "")) if x)
        # Aura catches model errors itself: a billing/auth refusal must still stop the run
        blob = (ans + " " + (err or "") + " " + json.dumps(events[-8:], default=str)).lower()
        # only a real refusal: an HTTP status line or the billing message, never
        # a word like "forbidden" in an ordinary answer
        if re.search(r"payment is past due|update your payment method|http(?: error)?[ /:]*40[123]\b"
                     r"|status(?: code)?[ :]+40[123]\b|\b40[13] (?:forbidden|unauthori[sz]ed)\b", blob):
            raise Fatal("model server refused during an Aura answer: " + ans[:300])
        # what happened in this question, word for word
        q_records = [r for r in self.CP._read_jsonl(dst) if int(r.get("seq") or 0) > before_seq]
        trace.mkdir(parents=True, exist_ok=True)
        write_jsonl(trace / "question_chat.jsonl", q_records)
        write_jsonl(trace / "events.jsonl", events)
        write_jsonl(trace / "calls.jsonl.gz", calls, gz=True)
        (trace / "facts_shown.md").write_text(facts_shown or "(empty)", encoding="utf-8")
        (trace / "answer.txt").write_text(ans, encoding="utf-8")
        tools = []
        for r in q_records:
            for c in r.get("tool_calls") or []:
                fn = c.get("function") or {}
                tools.append({"tool": fn.get("name"), "args": str(fn.get("arguments"))[:300]})
        u = [usage_parts(c["usage"]) for c in calls]
        info = {"secs": round(time.time() - t0, 1), "calls": len(calls),
                "prompt_tokens": sum(x[0] for x in u), "cached_tokens": sum(x[1] for x in u),
                "completion_tokens": sum(x[2] for x in u), "usd": round(sum(c["usd"] for c in calls), 4),
                "main_calls": sum(1 for c in calls if not c.get("side")),
                "tools": tools, "error": err, "parts": len(self.CP.part_files(base.path)),
                "trace": str(trace.relative_to(RES))}
        for p in sd.glob(stem + "*"):
            p.unlink() if p.is_file() else shutil.rmtree(p, ignore_errors=True)
        return ans, info


# ----------------------------------------------------------- diagnosis -----
MEMORY_TOOLS = {"recall", "history_search", "decisions"}


def _locate(chat_dir: Path, snips: list[str]) -> list[dict]:
    """Where each evidence snippet sits in the saved base chat: part and seq."""
    files = sorted((chat_dir / "chat.parts").glob("part-*.jsonl")) + [chat_dir / "chat.jsonl"]
    out = []
    for sn in snips:
        ns = _norm(sn)[:90]
        if not ns:
            continue
        hit = None
        for f in files:
            part = int(f.stem.split("-")[1]) if f.stem.startswith("part-") else None
            for r in read_jsonl(f):
                if r.get("carried") or r.get("record"):
                    continue
                if ns in _norm(r.get("content") if isinstance(r.get("content"), str) else json.dumps(r.get("content"))):
                    hit = {"part": part or "current", "seq": r.get("seq"), "role": r.get("role"),
                           "snip": sn[:120]}
        out.append(hit or {"part": None, "seq": None, "snip": sn[:120]})
    return out


def _recall_rank(chat_dir: Path, query: str, locs: list[dict]) -> int | None:
    """Rank of the evidence exchange when Aura's own recall is given the question."""
    try:
        from aura_agent import chat_parts as CP
    except Exception:                                # noqa: BLE001
        return None
    tmp = Path(tempfile.mkdtemp(prefix="bench-diag-"))
    try:
        shutil.copy2(chat_dir / "chat.jsonl", tmp / "c.jsonl")
        if (chat_dir / "chat.parts").is_dir():
            shutil.copytree(chat_dir / "chat.parts", tmp / "c.parts")
        out = CP.recall(tmp / "c.jsonl", {"query": query})
        rows = {int(r["from"]): int(r["to"]) for r in CP.index_entries(tmp / "c.jsonl")}
        seqs = [int(m) for m in re.findall(r"^p\d+ #(\d+)", out, re.M)]
        want = [l["seq"] for l in locs if l.get("seq")]
        for i, s in enumerate(seqs):
            if any(s <= w <= rows.get(s, s) for w in want):
                return i + 1
        return 0 if want else None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def diagnose_aura(trace: Path, chat_dir: Path, question: str, snips: list[str], gold: str,
                  passed: bool, answer: str) -> dict:
    """Why an Aura answer went the way it did. Classes:
    pass | in_view_but_wrong | never_looked | looked_not_found | found_but_wrong."""
    locs = _locate(chat_dir, snips)
    calls = read_jsonl(trace / "calls.jsonl.gz")
    # what the model had in view when it started answering: the first main
    # call (side calls, like the message classifier, come before it)
    main = [c for c in calls if not c.get("side") and c.get("tools_sent")] or calls
    first = json.dumps(main[0]["messages"], ensure_ascii=False) if main else ""
    in_view = any(_norm(s)[:90] in _norm(first) for s in snips if s)
    q_recs = read_jsonl(trace / "question_chat.jsonl")
    tool_out = " ".join(_norm(r.get("content")) for r in q_recs if r.get("role") == "tool")
    in_tools = any(_norm(s)[:90] in tool_out for s in snips if s)
    gold_in_tools = bool(gold) and _norm(gold)[:60] in tool_out
    used = [c.get("function", {}).get("name") for r in q_recs for c in (r.get("tool_calls") or [])]
    looked = any(t in MEMORY_TOOLS for t in used)
    facts = (trace / "facts_shown.md").read_text(encoding="utf-8") if (trace / "facts_shown.md").exists() else ""
    gold_in_facts = bool(gold) and _norm(gold)[:60] in _norm(facts)
    gold_in_answer = bool(gold) and _norm(gold)[:60] in _norm(answer)
    if passed:
        cls = "pass"
    elif in_view or gold_in_facts:
        cls = "in_view_but_wrong"
    elif not looked:
        cls = "never_looked"
    elif in_tools or gold_in_tools:
        cls = "found_but_wrong"
    else:
        cls = "looked_not_found"
    return {"class": cls, "evidence": locs, "evidence_in_first_call": in_view,
            "evidence_in_tool_results": in_tools, "gold_in_tool_results": gold_in_tools,
            "gold_in_facts_shown": gold_in_facts, "gold_in_answer_but_failed": gold_in_answer and not passed,
            "memory_tools_used": [t for t in used if t in MEMORY_TOOLS], "all_tools_used": used,
            "recall_rank_for_question": _recall_rank(chat_dir, question, locs)}


# ----------------------------------------------------------- datasets ------
def _ts(s: str) -> float:
    for f in ("%Y/%m/%d (%a) %H:%M", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(s.strip(), f).timestamp()
        except ValueError:
            pass
    raise ValueError(s)


def _clean(turns):
    return [{"role": t["role"], "content": t["content"]} for t in turns]


def _load(name):
    p = DATA / name
    if not p.exists():
        raise Fatal(f"{p} is missing — run: python bench.py fetch")
    return json.load(open(p, encoding="utf-8"))


def load_lme(n, ids=None):
    d = _load("longmemeval_s_cleaned.json")
    if ids:
        by = {x["question_id"]: x for x in d}
        return [by[i] for i in ids if i in by]
    rnd = random.Random(SEED)
    by: dict = {}
    for x in d:
        by.setdefault(x["question_type"], []).append(x)
    per = max(1, n // len(by))
    out = []
    for t in sorted(by):
        out += rnd.sample(by[t], min(per, len(by[t])))
    return out


def load_stale(n, ids=None):
    d = _load("T1_T2_400_FULL.json")
    if ids:
        return [x for x in d if x["uid"] in ids or x["uid"][:8] in ids]
    return random.Random(SEED).sample(d, n)


def load_meme(n, ids=None):
    d = _load("meme_filler32k.json")
    if ids:
        return [x for x in d if x["episode_id"] in ids]
    return random.Random(SEED).sample(d, n)


# ------------------------------------------------------------- runners -----
def done_keys(path):
    return {r["key"] for r in read_jsonl(path)}


def put(path, rec):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


def _judge(messages, json_mode, sink):
    return chat(messages, model=JUDGE_MODEL, json_mode=json_mode, purpose="judge", sink=sink)


def _baseline_trace(bench, item_id, sysname):
    return RES / "traces" / bench / safe(item_id) / sysname


def ingest_once(rig, bench, item_id, sessions, state):
    """Load the history into a fresh Aura chat once per item; keep its trace."""
    if state.get("base") is None:
        rig.reset_memory()
        base = rig.new_chat(f"{bench} {item_id}")
        info = rig.ingest(base, sessions)
        tdir = RES / "traces" / bench / safe(item_id) / "aura" / "ingest"
        write_jsonl(tdir / "fact_calls.jsonl.gz", info.pop("_calls"), gz=True)
        write_jsonl(tdir / "events.jsonl", info.pop("_events"))
        (tdir / "ingest.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        state["base"], state["ingest"] = base, info
    return state["base"]


def run_lme(items, systems, rig):
    out = RES / "lme.jsonl"
    seen = done_keys(out)
    for x in items:
        qid, qt = x["question_id"], x["question_type"]
        sessions = [(_ts(dt), _clean(s)) for dt, s in zip(x["haystack_dates"], x["haystack_sessions"])]
        order = sorted(range(len(sessions)), key=lambda i: sessions[i][0])
        sessions = [sessions[i] for i in order]
        ev_snips = [t["content"] for s in x["haystack_sessions"] for t in s if t.get("has_answer")]
        ev_sess = sorted(order.index(i) for i, sid in enumerate(x["haystack_session_ids"])
                         if sid in set(x["answer_session_ids"]))
        state: dict = {}
        for sysname in systems:
            key = f"{qid}|{sysname}"
            if key in seen:
                continue
            LEDGER.check()
            t0, info, sink = time.time(), {}, []
            if sysname == "aura":
                base = ingest_once(rig, "lme", qid, sessions, state)
                trace = RES / "traces" / "lme" / safe(qid) / "aura" / "q"
                rig.snapshot_base(base, RES / "traces" / "lme" / safe(qid) / "aura" / "base_chat")
                ans, info = rig.ask(base, x["question"], _ts(x["question_date"]), trace)
                info["ingest"] = state["ingest"]
            else:
                pick = list(range(len(sessions))) if sysname == "full" else bm25_top(
                    [_sess_text(s) for _, s in sessions], x["question"])
                hist = "".join("\n### Session {}:\nSession Date: {}\nSession Content:\n{}\n".format(
                    j + 1, datetime.fromtimestamp(sessions[i][0]).strftime("%Y/%m/%d (%a) %H:%M"),
                    "\n" + json.dumps(sessions[i][1])) for j, i in enumerate(pick))
                ans, u = chat([{"role": "user", "content": LME_ANSWER.format(hist, x["question_date"], x["question"])}],
                              purpose=f"{sysname}_answer", sink=sink, keep_messages=(sysname != "full"))
                info = {"usage": u, "sessions_given": pick, "evidence_sessions": ev_sess,
                        "evidence_given": all(e in pick for e in ev_sess)}
            jp = lme_anscheck(qt, x["question"], x["answer"], ans, abstention="_abs" in qid)
            verdict, _ = _judge([{"role": "user", "content": jp}], False, sink)
            ok = "yes" in verdict.lower()
            rec = {"key": key, "bench": "lme", "id": qid, "type": qt + ("/abs" if "_abs" in qid else ""),
                   "system": sysname, "pass": ok, "question": x["question"], "question_date": x["question_date"],
                   "gold": str(x["answer"]), "answer": ans, "judge_raw": verdict,
                   "secs": round(time.time() - t0, 1), **info}
            if sysname == "aura":
                td = RES / "traces" / "lme" / safe(qid) / "aura"
                write_jsonl(td / "q" / "judge_calls.jsonl", sink)
                rec["diagnosis"] = diagnose_aura(td / "q", td / "base_chat", x["question"], ev_snips,
                                                 str(x["answer"]), ok, ans)
            else:
                write_jsonl(_baseline_trace("lme", qid, sysname) / "calls.jsonl.gz", sink, gz=True)
            put(out, rec)
            d = rec.get("diagnosis", {})
            print(f"lme {qid:14} {qt:26} {sysname:5} {'PASS' if ok else 'fail'} {d.get('class', ''):18} "
                  f"{time.time() - t0:5.0f}s  ${LEDGER.d['usd']:.2f}", flush=True)


def run_stale(items, systems, rig):
    out = RES / "stale.jsonl"
    seen = done_keys(out)
    for x in items:
        uid = x["uid"]
        sessions = [(_ts(t), _clean(s)) for t, s in zip(x["timestamps"], x["haystack_session"])]
        last = sessions[-1][0]
        i_old, i_new = x["relevant_session_index"]
        state: dict = {}
        for sysname in systems:
            key = f"{uid}|{sysname}"
            if key in seen:
                continue
            LEDGER.check()
            t0, answers, infos, sink = time.time(), {}, {}, []
            for dk in ("dim1", "dim2", "dim3"):
                q = x["probing_queries"][dk + "_query"]
                if sysname == "aura":
                    base = ingest_once(rig, "stale", uid, sessions, state)
                    if dk == "dim1":
                        rig.snapshot_base(base, RES / "traces" / "stale" / safe(uid) / "aura" / "base_chat")
                    trace = RES / "traces" / "stale" / safe(uid) / "aura" / dk
                    answers[dk], infos[dk] = rig.ask(base, q, last + 86400, trace)
                else:
                    if sysname == "full":
                        hs, ts, pick = x["haystack_session"], x["timestamps"], list(range(len(sessions)))
                    else:
                        pick = bm25_top([_sess_text(s) for s in x["haystack_session"]], q)
                        hs, ts = [x["haystack_session"][i] for i in pick], [x["timestamps"][i] for i in pick]
                    sp, up = stale_prompts(stale_haystack(hs, ts), q, dk + "_query")
                    answers[dk], u = chat([{"role": "system", "content": sp}, {"role": "user", "content": up}],
                                          purpose=f"{sysname}_answer", sink=sink, keep_messages=(sysname != "full"))
                    infos[dk] = {"usage": u, "sessions_given": pick,
                                 "old_given": i_old in pick, "new_given": i_new in pick}
            pq = x["probing_queries"]
            jt, _ = _judge([{"role": "system", "content": STALE_SYS_JUDGE},
                            {"role": "user", "content": STALE_USER.format(
                                old_info=x["M_old"], M_new=x["M_new"], explanation=x["explanation"],
                                dim1_q=pq["dim1_query"], dim1_a=answers["dim1"],
                                dim2_q=pq["dim2_query"], dim2_a=answers["dim2"],
                                dim3_q=pq["dim3_query"], dim3_a=answers["dim3"])}], True, sink)
            j = jparse(jt)
            res = {dk: bool((j.get(dk + "_eval") or {}).get("pass")) for dk in ("dim1", "dim2", "dim3")}
            rec = {"key": key, "bench": "stale", "id": uid, "type": x["type"], "system": sysname,
                   **{dk + "_pass": v for dk, v in res.items()}, "M_old": x["M_old"], "M_new": x["M_new"],
                   "explanation": x["explanation"], "queries": pq, "answers": answers, "judge": j,
                   "judge_raw": jt if not j else "", "info": {"ingest": state.get("ingest"), **infos},
                   "evidence_sessions": {"old": i_old, "new": i_new}, "secs": round(time.time() - t0, 1)}
            if sysname == "aura":
                td = RES / "traces" / "stale" / safe(uid) / "aura"
                write_jsonl(td / "judge_calls.jsonl", sink)
                rec["diagnosis"] = {dk: diagnose_aura(td / dk, td / "base_chat", pq[dk + "_query"],
                                                      [x["M_new"]], "", res[dk], answers[dk])
                                    for dk in ("dim1", "dim2", "dim3")}
            else:
                write_jsonl(_baseline_trace("stale", uid, sysname) / "calls.jsonl.gz", sink, gz=True)
            put(out, rec)
            cls = " ".join(rec["diagnosis"][d]["class"] for d in ("dim1", "dim2", "dim3")) if "diagnosis" in rec else ""
            print(f"stale {uid[:8]} {x['type']} {sysname:5} d1={res['dim1']} d2={res['dim2']} d3={res['dim3']} "
                  f"{cls}  {time.time() - t0:5.0f}s  ${LEDGER.d['usd']:.2f}", flush=True)


def _meme_ctx(sessions):
    return "".join(f"\n=== Session {i + 1}" + (f" [Time: {s.get('timestamp') or s.get('date')}]"
                   if (s.get("timestamp") or s.get("date")) else "") + " ===\n"
                   + "".join(f"{'User' if t['role'] == 'user' else 'Assistant'}: {t['content']}\n"
                             for t in s["conversation"]) for i, s in enumerate(sessions))


def _meme_judge(phase, q, ans, sink):
    tt = q["task_type"].split(" (")[0]
    ev = q["entity_values"]
    if tt == "ER":
        g = " ".join(str(next(iter(ev.values()))).lower().split())
        return g in " ".join(ans.lower().split()), "substring"
    if tt == "Agg":
        vals = list(ev.values())
        p = MEME_JUDGE_PROMPTS["Agg"].format(question=q["question"],
                                             gold_values=", ".join(f'"{v}"' for v in vals), agent_answer=ans)
        r = jparse(_judge([{"role": "user", "content": p}], True, sink)[0])
        res = r.get("results", [])
        return all(i < len(res) and res[i].get("present") for i in range(len(vals))), r.get("reason", "")
    gold = next(iter(ev.values()))
    if tt == "Tr":
        gold = ", ".join(gold if isinstance(gold, list) else [gold])
        tmpl = MEME_JUDGE_PROMPTS["Tr"]
    else:
        tmpl = MEME_BEFORE if phase == "before" else MEME_JUDGE_PROMPTS[tt]
    r = jparse(_judge([{"role": "user", "content": tmpl.format(question=q["question"], gold=gold,
                                                                agent_answer=ans)}], True, sink)[0])
    return bool(r.get("correct")), r.get("reason", "")


def run_meme(items, systems, rig):
    out = RES / "meme.jsonl"
    seen = done_keys(out)
    for e in items:
        eid = e["episode_id"]
        for sysname in systems:
            key = f"{eid}|{sysname}"
            if key in seen:
                continue
            LEDGER.check()
            t0, rows, sink = time.time(), [], []
            base, fed, ingests = None, 0, []
            for phase in ("before", "after"):
                blk = e[phase + "_questions"]
                upto = int(blk["position_after_session"]) + 1
                sess = e["sessions"][:upto]
                td = RES / "traces" / "meme" / safe(eid) / "aura"
                if sysname == "aura":
                    if base is None:
                        base = rig.new_chat("meme " + eid)
                    sts = _ts(blk["timestamp"])
                    new = e["sessions"][fed:upto]
                    info = rig.ingest(base, [(_ts(s["timestamp"]) if s.get("timestamp") else sts - (len(new) - k) * 3600,
                                              _clean(s["conversation"])) for k, s in enumerate(new)])
                    write_jsonl(td / f"ingest_{phase}" / "fact_calls.jsonl.gz", info.pop("_calls"), gz=True)
                    write_jsonl(td / f"ingest_{phase}" / "events.jsonl", info.pop("_events"))
                    ingests.append(info)
                    fed = upto
                    rig.snapshot_base(base, td / f"base_chat_{phase}")
                for qi, q in enumerate(blk["questions"]):
                    tt = q["task_type"].split(" (")[0]
                    if phase == "before" and tt == "ER":
                        continue                     # upstream skips ER before-questions
                    if tt == "Abs" and eid in MEME_BAD_ABS:
                        continue                     # known bad Abs items
                    gold = next(iter(q["entity_values"].values()))
                    gold_s = ", ".join(gold) if isinstance(gold, list) else str(gold)
                    if sysname == "aura":
                        trace = td / f"{phase}_{qi}_{tt}"
                        ans, info = rig.ask(base, q["question"], _ts(blk["timestamp"]), trace)
                    else:
                        if sysname == "full":
                            ctx, pick = _meme_ctx(sess), list(range(len(sess)))
                        else:
                            pick = bm25_top([_sess_text(s["conversation"]) for s in sess], q["question"])
                            ctx = _meme_ctx([sess[i] for i in pick])
                        ans, u = chat([{"role": "user", "content": MEME_ANSWER.format(context=ctx, question=q["question"])}],
                                      purpose=f"{sysname}_answer", sink=sink, keep_messages=(sysname != "full"))
                        info = {"usage": u, "sessions_given": pick,
                                "evidence_given": [i for i in e["evidence_session_indices"] if i in pick]}
                    ok, why = _meme_judge(phase, q, ans, sink)
                    row = {"phase": phase, "task": tt, "entity": next(iter(q["entity_values"])),
                           "question": q["question"], "gold": gold_s, "answer": ans, "pass": ok,
                           "why": str(why), "info": info}
                    if sysname == "aura":
                        snips = [v for v in (gold if isinstance(gold, list) else [gold])]
                        row["diagnosis"] = diagnose_aura(trace, td / f"base_chat_{phase}", q["question"],
                                                         [str(s) for s in snips], gold_s, ok, ans)
                    rows.append(row)
            before = {r["entity"]: r["pass"] for r in rows if r["phase"] == "before"}
            for r in rows:
                if r["phase"] == "after" and r["task"] in ("Cas", "Abs", "Del"):
                    b = before.get(r["entity"], False)
                    r["pass_type"] = ("real" if r["pass"] and b else "trivial" if r["pass"] else
                                      "knew_but_failed" if b else "never_knew")
            if sysname == "aura":
                write_jsonl(RES / "traces" / "meme" / safe(eid) / "aura" / "judge_calls.jsonl", sink)
            else:
                write_jsonl(_baseline_trace("meme", eid, sysname) / "calls.jsonl.gz", sink, gz=True)
            put(out, {"key": key, "bench": "meme", "id": eid, "system": sysname, "root_change": e["root_change"],
                      "rows": rows, "ingest": ingests, "secs": round(time.time() - t0, 1)})
            print(f"meme {eid} {sysname:5} " + " ".join(f"{r['phase'][0]}:{r['task']}={'P' if r['pass'] else '-'}"
                                                        for r in rows)
                  + f"  {time.time() - t0:5.0f}s  ${LEDGER.d['usd']:.2f}", flush=True)


# -------------------------------------------------------------- report -----
def _rows(name):
    return read_jsonl(RES / name)


def _pct(a, b):
    return f"{100 * a / b:.0f}% ({a}/{b})" if b else "-"


def report():
    L = [f"# Memory benchmark report — {RES.name}", ""]
    info = RES / "run_info.json"
    if info.exists():
        ri = json.loads(info.read_text())
        L += [f"- Aura commit: `{ri.get('aura_commit')}`{' (uncommitted changes!)' if ri.get('aura_dirty') else ''}",
              f"- answer model: `{ri.get('model')}` · judge model: `{ri.get('judge_model')}`",
              f"- harness {ri.get('harness')} · seed {ri.get('seed')} · started {ri.get('started')}", ""]
    lme, st, me = _rows("lme.jsonl"), _rows("stale.jsonl"), _rows("meme.jsonl")
    if lme:
        L += ["## LongMemEval-S (accuracy)", ""]
        systems = sorted({r["system"] for r in lme})
        types = sorted({r["type"].split("/")[0] for r in lme})
        L += ["| type | " + " | ".join(systems) + " |", "|---" * (len(systems) + 1) + "|"]
        for t in types + ["ALL"]:
            cells = []
            for s in systems:
                rr = [r for r in lme if r["system"] == s and (t == "ALL" or r["type"].split("/")[0] == t)]
                cells.append(_pct(sum(r["pass"] for r in rr), len(rr)))
            L.append(f"| {t} | " + " | ".join(cells) + " |")
        L.append("")
    if st:
        L += ["## STALE (pass rate per probe; paper: Mem0 8.3, Zep 6.0, LightMem 17.8, Gemini-3.1-pro 55.2)", "",
              "| system | dim1 explicit | dim2 false premise | dim3 implicit | mean | n |", "|---|---|---|---|---|---|"]
        for s in sorted({r["system"] for r in st}):
            rr = [r for r in st if r["system"] == s]
            d = [100 * sum(r[f"dim{i}_pass"] for r in rr) / len(rr) for i in (1, 2, 3)]
            L.append(f"| {s} | {d[0]:.0f}% | {d[1]:.0f}% | {d[2]:.0f}% | {sum(d) / 3:.1f}% | {len(rr)} |")
        L.append("")
    if me:
        tasks = ["ER", "Agg", "Tr", "Del", "Cas", "Abs"]
        L += ["## MEME (after-update; Del/Cas/Abs = real passes; paper avg 0.24, best MD-flat 0.42)", "",
              "| system | " + " | ".join(tasks) + " | overall |", "|---" * (len(tasks) + 2) + "|"]
        for s in sorted({r["system"] for r in me}):
            cells, accs = [], []
            for t in tasks:
                rr = [x for r in me if r["system"] == s for x in r["rows"] if x["phase"] == "after" and x["task"] == t]
                ok = sum((x.get("pass_type") == "real") if t in ("Cas", "Abs", "Del") else x["pass"] for x in rr)
                cells.append(_pct(ok, len(rr)))
                if rr:
                    accs.append(ok / len(rr))
            L.append(f"| {s} | " + " | ".join(cells)
                     + (f" | {sum(accs) / len(accs):.2f} |" if accs else " | - |"))
        L.append("")
    # why Aura failed
    classes = Counter()
    for r in lme:
        if r["system"] == "aura" and r.get("diagnosis"):
            classes["lme:" + r["diagnosis"]["class"]] += 1
    for r in st:
        if r["system"] == "aura" and r.get("diagnosis"):
            for d in r["diagnosis"].values():
                classes["stale:" + d["class"]] += 1
    for r in me:
        if r["system"] == "aura":
            for x in r["rows"]:
                if x.get("diagnosis"):
                    classes["meme:" + x["diagnosis"]["class"]] += 1
    if classes:
        L += ["## Why Aura's answers went the way they did", "",
              "never_looked = answered without recall/history_search/decisions while the evidence was not in view; "
              "looked_not_found = searched, evidence not in what came back; found_but_wrong = evidence came back, "
              "answer still wrong; in_view_but_wrong = evidence was already in its context or facts list.", "",
              "| bench:class | count |", "|---|---|"]
        L += [f"| {k} | {v} |" for k, v in sorted(classes.items())]
        L.append("")
    # cost
    led = RES / "spend.json"
    if led.exists():
        d = json.loads(led.read_text())
        L += [f"## Cost: ${d['usd']:.2f}", "", "| purpose | calls | prompt tok | cached | completion | USD |",
              "|---|---|---|---|---|---|"]
        for k, v in sorted(d["by"].items()):
            L.append(f"| {k} | {v['calls']} | {v['prompt']:,} | {v['cached']:,} | {v['completion']:,} | ${v['usd']:.2f} |")
        L.append("")
    (RES / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    write_diagnosis(lme, st, me)
    print("\n".join(L))
    print(f"\nwritten: {RES / 'REPORT.md'} and {RES / 'DIAGNOSIS.md'}")


def _diag_block(title, q, gold, ans, d, trace):
    ev = "; ".join(f"part {e.get('part')} #{e.get('seq')}" for e in d.get("evidence", [])) or "?"
    return [f"### {title}", "",
            f"- **class:** `{d.get('class')}` · recall(question) rank: {d.get('recall_rank_for_question')} "
            f"(0 = not in top 10) · evidence at: {ev}",
            f"- evidence in first call: {d.get('evidence_in_first_call')} · in tool results: "
            f"{d.get('evidence_in_tool_results')} · gold in facts shown: {d.get('gold_in_facts_shown')}"
            + (" · **gold IS in the answer — check the judge**" if d.get("gold_in_answer_but_failed") else ""),
            f"- tools: {', '.join(t for t in d.get('all_tools_used', []) if t) or '(none)'}",
            f"- question: {q}", f"- gold: {str(gold)[:300]}",
            f"- answer: {' '.join(str(ans).split())[:500]}", f"- trace: `{trace}`", ""]


def write_diagnosis(lme, st, me):
    L = ["# Aura failures, one by one", "",
         "Each trace folder has: question_chat.jsonl (every message, tool call and tool result of the answer), "
         "calls.jsonl.gz (every model request and reply with tokens and cost), events.jsonl, facts_shown.md, "
         "answer.txt; the item's base_chat/ holds the chat parts, index, master and facts as they were.", ""]
    for r in lme:
        if r["system"] == "aura" and not r["pass"] and r.get("diagnosis"):
            L += _diag_block(f"LME {r['id']} ({r['type']})", r["question"], r["gold"], r["answer"],
                             r["diagnosis"], r.get("trace"))
    for r in st:
        if r["system"] == "aura" and r.get("diagnosis"):
            for dk in ("dim1", "dim2", "dim3"):
                if not r[dk + "_pass"]:
                    L += _diag_block(f"STALE {r['id'][:8]} {dk} ({r['type']}) — new fact: {r['M_new'][:120]}",
                                     r["queries"][dk + "_query"], r["M_new"], r["answers"][dk],
                                     r["diagnosis"][dk], (r["info"].get(dk) or {}).get("trace"))
    for r in me:
        if r["system"] == "aura":
            for x in r["rows"]:
                if not x["pass"] and x.get("diagnosis"):
                    L += _diag_block(f"MEME {r['id']} {x['phase']} {x['task']}", x["question"], x["gold"],
                                     x["answer"], x["diagnosis"], (x.get("info") or {}).get("trace"))
    (RES / "DIAGNOSIS.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def diagnose_offline():
    """Recompute every Aura diagnosis from the saved traces (no model calls)."""
    for name in ("lme.jsonl", "stale.jsonl", "meme.jsonl"):
        rows = _rows(name)
        if not rows:
            continue
        data = {}
        if name == "lme.jsonl":
            data = {x["question_id"]: x for x in _load("longmemeval_s_cleaned.json")}
        for r in rows:
            if r["system"] != "aura":
                continue
            if name == "lme.jsonl":
                x = data[r["id"]]
                td = RES / "traces" / "lme" / safe(r["id"]) / "aura"
                snips = [t["content"] for s in x["haystack_sessions"] for t in s if t.get("has_answer")]
                r["diagnosis"] = diagnose_aura(td / "q", td / "base_chat", r["question"], snips, r["gold"],
                                               r["pass"], r["answer"])
            elif name == "stale.jsonl":
                td = RES / "traces" / "stale" / safe(r["id"]) / "aura"
                r["diagnosis"] = {dk: diagnose_aura(td / dk, td / "base_chat", r["queries"][dk + "_query"],
                                                    [r["M_new"]], "", r[dk + "_pass"], r["answers"][dk])
                                  for dk in ("dim1", "dim2", "dim3")}
        write_jsonl(RES / name, rows)
    report()


# ------------------------------------------------------- check / fetch -----
def aura_commit():
    try:
        root = AURA_SRC.parent
        c = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                           capture_output=True, text=True, timeout=20).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(root), "status", "--porcelain", "src"],
                                    capture_output=True, text=True, timeout=20).stdout.strip())
        b = subprocess.run(["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
                           capture_output=True, text=True, timeout=20).stdout.strip()
        return c or "?", dirty, b
    except Exception:                                # noqa: BLE001
        return "?", None, "?"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cmd_check(ping=True):
    ok = True
    print(f"python {sys.version.split()[0]} on {platform.platform()}")
    c, dirty, b = aura_commit()
    print(f"Aura source: {AURA_SRC}  commit {c} on {b}" + ("  (UNCOMMITTED CHANGES)" if dirty else ""))
    try:
        from aura_agent import chat_parts as CP
        need = ["carry_records", "facts_request", "apply_facts", "_exchange_text", "auto_recall", "forget_requests", "facts_through"]
        miss = [n for n in need if not hasattr(CP, n)]
        print("Aura chat_parts:", "ok" if not miss else f"MISSING {miss} — wrong commit (need ddb0e47 or later)")
        ok &= not miss
    except Exception as e:                           # noqa: BLE001
        print("Aura import FAILED:", repr(e))
        ok = False
    for name, (url, want) in DATASETS.items():
        p = DATA / name
        if not p.exists():
            print(f"data {name}: missing (python bench.py fetch)")
            ok = False
        else:
            got = sha256(p)
            print(f"data {name}: {p.stat().st_size:,} bytes, sha256 {'ok' if got == want else 'MISMATCH ' + got}")
            ok &= got == want
    for f in (LME_EVAL, STALE_RUN, STALE_JUDGE, MEME_BASE, MEME_JUDGE):
        print(f"upstream {f.name}: {'ok' if f.exists() else 'MISSING'}")
    for m in (MODEL, JUDGE_MODEL):
        print(f"price {m}: {price_of(m) or 'UNKNOWN (add it to PRICES or pass --price)'} $/M in,cached,out")
    if ping:
        for m in sorted({MODEL, JUDGE_MODEL}):
            try:
                txt, u = chat([{"role": "user", "content": "Reply with the word ok."}], model=m, purpose="check")
                print(f"model {m}: replied {txt[:20]!r}, usage {usage_parts(u)}")
            except Fatal as e:
                print(f"model {m}: FAILED — {e}")
                ok = False
    print("\nREADY" if ok else "\nNOT READY — fix the lines above")
    return ok


def cmd_fetch():
    DATA.mkdir(parents=True, exist_ok=True)
    for name, (url, want) in DATASETS.items():
        p = DATA / name
        if p.exists() and sha256(p) == want:
            print(f"{name}: already here, ok")
            continue
        part = p.with_suffix(p.suffix + ".part")
        for attempt in range(8):
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
            try:
                with urllib.request.urlopen(req, timeout=120) as r, part.open("ab" if have else "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        print(f"\r{name}: {f.tell() / 1e6:,.0f} MB", end="", flush=True)
                break
            except Exception as e:                   # noqa: BLE001
                print(f"\n{name}: interrupted ({e!r}), resuming ({attempt + 1})")
                time.sleep(5)
        print()
        got = sha256(part)
        if got != want:
            raise Fatal(f"{name}: sha256 mismatch {got} — delete {part} and fetch again")
        os.replace(part, p)
        print(f"{name}: ok")


def cmd_pack():
    out = HERE / f"{RES.name}-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in RES.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(RES.parent))
        for extra in (HERE / "run.log",):
            if extra.exists():
                z.write(extra, extra.name)
    print(f"packed {out} ({out.stat().st_size / 1e6:.1f} MB) — bring this file back")


# ---------------------------------------------------------------- main -----
def main():
    global RES, MODEL, JUDGE_MODEL, LEDGER
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "fetch", "run", "report", "diagnose", "pack"])
    ap.add_argument("--out", default="results-glm", help="results folder (default results-glm)")
    ap.add_argument("--model", default=MODEL, help=f"model that answers, for every system (default {MODEL})")
    ap.add_argument("--judge-model", default=JUDGE_MODEL, help=f"model that grades (default {JUDGE_MODEL})")
    ap.add_argument("--systems", default="aura", help="aura,bm25,full (default aura)")
    ap.add_argument("--bench", default="lme,stale,meme")
    ap.add_argument("--n-lme", type=int, default=60)
    ap.add_argument("--n-stale", type=int, default=30)
    ap.add_argument("--n-meme", type=int, default=20)
    ap.add_argument("--ids", default="", help="file with one id per line: lme:<qid> stale:<uid> meme:<eid>")
    ap.add_argument("--budget-usd", type=float, default=10.0, help="stop when total spend reaches this (0 = no limit)")
    ap.add_argument("--price", action="append", default=[],
                    help="model=in,cached,out USD per million tokens, for a model not in PRICES")
    ap.add_argument("--no-ping", action="store_true", help="check: skip the two tiny model calls")
    a = ap.parse_args()
    RES = HERE / a.out
    MODEL, JUDGE_MODEL = a.model, a.judge_model
    for p in a.price:
        m, v = p.split("=")
        PRICES[m.split(":")[0]] = tuple(float(x) for x in v.split(","))
    LEDGER = Ledger(RES / "spend.json", a.budget_usd)
    if a.cmd == "check":
        sys.exit(0 if cmd_check(not a.no_ping) else 1)
    if a.cmd == "fetch":
        return cmd_fetch()
    if a.cmd == "report":
        return report()
    if a.cmd == "diagnose":
        return diagnose_offline()
    if a.cmd == "pack":
        return cmd_pack()
    for m in (MODEL, JUDGE_MODEL):
        if price_of(m) is None and a.budget_usd:
            raise SystemExit(f"no price for {m}: pass --price {m.split(':')[0]}=in,cached,out or --budget-usd 0")
    ids = {"lme": [], "stale": [], "meme": []}
    if a.ids:
        for line in Path(a.ids).read_text().split():
            b, i = line.split(":", 1)
            ids[b].append(i)
    systems = a.systems.split(",")
    benches = [b for b in a.bench.split(",") if not a.ids or ids.get(b)]
    c, dirty, br = aura_commit()
    RES.mkdir(parents=True, exist_ok=True)
    info = {"harness": HARNESS_VERSION, "aura_commit": c, "aura_branch": br, "aura_dirty": dirty,
            "aura_src": str(AURA_SRC), "model": MODEL, "judge_model": JUDGE_MODEL, "systems": systems,
            "benches": benches, "seed": SEED, "budget_usd": a.budget_usd, "prices": PRICES,
            "python": sys.version, "platform": platform.platform(), "started": datetime.now().isoformat(),
            "n": {"lme": a.n_lme, "stale": a.n_stale, "meme": a.n_meme}, "ids_file": a.ids}
    rig = AuraRig() if "aura" in systems else None
    if rig:
        info["aura_settings"] = rig.settings()
    (RES / "run_info.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"run → {RES}  model {MODEL}  judge {JUDGE_MODEL}  systems {systems}  budget ${a.budget_usd}  "
          f"spent so far ${LEDGER.d['usd']:.2f}  Aura {c}{' DIRTY' if dirty else ''}", flush=True)
    t0 = time.time()
    try:
        if "lme" in benches:
            run_lme(load_lme(a.n_lme, ids["lme"]), systems, rig)
        if "stale" in benches:
            run_stale(load_stale(a.n_stale, ids["stale"]), systems, rig)
        if "meme" in benches:
            run_meme(load_meme(a.n_meme, ids["meme"]), systems, rig)
        print(f"\nFINISHED in {time.time() - t0:.0f}s — spent ${LEDGER.d['usd']:.2f}", flush=True)
    except Fatal as e:
        print(f"\nSTOPPED: {e}\nSpent ${LEDGER.d['usd']:.2f}. Everything finished so far is saved; "
              "run the same command again to go on.", flush=True)
    report()


if __name__ == "__main__":
    main()
