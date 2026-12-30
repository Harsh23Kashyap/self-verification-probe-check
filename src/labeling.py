"""Intermediate-answer labels from a local judge plus a symbolic answer checker.

The paper used Gemini 2.0 Flash on all chunks of a trace at once. Here a local
model reads one chunk at a time (with the problem and the reference answer) and
names the result the chunk reaches at its end, if any. Correctness is decided by
math-verify when it can parse both the extracted result and the reference, and by
the judge's own verdict otherwise.
"""
import json
import re
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
JUDGE_MODEL = "qwen2.5:7b-instruct-q4_K_M"
MAX_CHUNK_CHARS = 12000

PROMPT = """You are grading one chunk of a model's reasoning about a math problem.

Problem:
{question}

Reference answer: {answer}

Chunk:
<<<
{chunk}
>>>

Does this chunk reach a result for the problem's question by its end (a value, expression or choice the reasoning arrives at, even if it is checked again later)? Pure reflection, setup or partial computation with no result for the question counts as no result.

Reply with JSON only: {{"result": "<the result as written, or null>", "correctness": true | false | null}}
where correctness says whether the result equals the reference answer (null when there is no result)."""


def ask_judge(question, answer, chunk, timeout=300):
    text = chunk if len(chunk) <= MAX_CHUNK_CHARS else "[...]\n" + chunk[-MAX_CHUNK_CHARS:]
    body = {
        "model": JUDGE_MODEL,
        "messages": [{"role": "user", "content": PROMPT.format(question=question, answer=answer, chunk=text)}],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_ctx": 32768, "num_predict": 200},
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read())["message"]["content"]
    return raw, parse_judge(raw)


def parse_judge(raw):
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return {"result": None, "correctness": None, "parse_error": True}
    result = obj.get("result")
    if isinstance(result, str) and result.strip().lower() in ("", "null", "none"):
        result = None
    corr = obj.get("correctness")
    if isinstance(corr, str):
        corr = {"true": True, "false": False}.get(corr.strip().lower())
    if result is None:
        corr = None
    return {"result": None if result is None else str(result), "correctness": corr, "parse_error": False}


def symbolic_check(result, answer):
    """True or False when math-verify parses both sides, None when it cannot decide."""
    from math_verify import parse, verify

    try:
        gold = parse(f"${answer}$")
        pred = parse(f"${result}$")
        if not gold or not pred:
            return None
        return bool(verify(gold, pred))
    except Exception:
        return None


def final_label(judge, answer):
    """Returns (label or None, source) for one chunk."""
    if judge["result"] is None:
        return None, "no_result"
    sym = symbolic_check(judge["result"], answer)
    if sym is not None:
        return sym, "math_verify"
    if judge["correctness"] is None:
        return None, "undecided"
    return judge["correctness"], "judge"


ANSWER_CUE = re.compile(
    r"(?i)\banswer\s+(?:is|should be|would be|must be|will be|=|:)\s*(?:\*\*)?\s*(.+?)(?:\*\*)?\s*(?:\.\s|\.$|\n|$)")


def last_boxed(text):
    """(start offset, content) of the last \\boxed{...} with balanced braces, or None."""
    found = None
    for m in re.finditer(r"\\boxed\s*\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth == 0:
            found = (m.start(), text[m.end():i - 1])
    return found


def rule_result(chunk):
    """The last stated answer in a chunk: a \\boxed{} expression or an 'answer is X' sentence."""
    cands = []
    b = last_boxed(chunk)
    if b:
        cands.append(b)
    cue = None
    for m in ANSWER_CUE.finditer(chunk):
        cue = (m.start(), m.group(1))
    if cue:
        cands.append(cue)
    if not cands:
        return None
    text = max(cands)[1].strip().strip("$").strip()
    text = re.sub(r"^\\\(|\\\)$|^\\\[|\\\]$", "", text).strip().rstrip(".,;").strip()
    return text or None


def rule_label(chunk, answer):
    """Returns (result, label or None, source)."""
    res = rule_result(chunk)
    if res is None:
        return None, None, "no_result"
    sym = symbolic_check(res, answer)
    if sym is None:
        sym = symbolic_check_raw(res, answer)
    if sym is None:
        return res, None, "unparsed"
    return res, sym, "math_verify"


def symbolic_check_raw(result, answer):
    from math_verify import parse, verify

    try:
        gold, pred = parse(f"${answer}$"), parse(result)
        if not gold or not pred:
            return None
        return bool(verify(gold, pred))
    except Exception:
        return None


WINDOW = 25
ENDING_CHARS = 500

WINDOW_PROMPT = """You are grading the chunks of one model's reasoning about a math problem. For each chunk you see only its ending.

Problem:
{question}

Reference answer: {answer}

{chunks}

For each chunk, decide whether it reaches a result for the problem's question at its end (the value, expression or choice the reasoning arrives at, even if it is checked again later). Pure reflection, setup, or a step that is not yet a result for the question counts as no result. If there is a result, say whether it equals the reference answer.

Reply with JSON only, listing only the chunks that reach a result: {{"chunks": [{{"id": <chunk number>, "result": "<result as written>", "correctness": true | false}}, ...]}}. Chunks you do not list count as reaching no result."""


def collapse_repeats(chunks):
    """Indices of chunks to show (first of each run of identical consecutive chunks) and, for every chunk, its shown index."""
    shown, owner = [], []
    for i, c in enumerate(chunks):
        if shown and chunks[shown[-1]] == c and owner[-1] == shown[-1]:
            owner.append(shown[-1])
        else:
            shown.append(i)
            owner.append(i)
    return shown, owner


def _chat(prompt, num_predict, timeout):
    body = {
        "model": JUDGE_MODEL, "messages": [{"role": "user", "content": prompt}], "format": "json", "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_ctx": 32768, "num_predict": num_predict},
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["message"]["content"]


def judge_trace(question, answer, chunks, timeout=600):
    """One judge call per window of shown chunks. Returns (per-chunk parsed verdicts, raw replies, failed windows)."""
    shown, owner = collapse_repeats(chunks)
    verdict, raws, failed = {}, [], 0
    for w in range(0, len(shown), WINDOW):
        ids = shown[w:w + WINDOW]
        body = "\n\n".join(f"Chunk {k + 1} ending:\n<<<\n{chunks[k][-ENDING_CHARS:]}\n>>>" for k in ids)
        raw = _chat(WINDOW_PROMPT.format(question=question, answer=answer, chunks=body), 30 * len(ids) + 100, timeout)
        raws.append(raw)
        try:
            items = json.loads(raw)["chunks"]
            got = {int(it["id"]) - 1: parse_judge(json.dumps(it)) for it in items}
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            got = {}
        if not raw or (not got and '"chunks"' not in raw):
            failed += 1
        for k in ids:
            verdict[k] = got.get(k, {"result": None, "correctness": None, "parse_error": False})
    return [verdict[owner[i]] for i in range(len(chunks))], raws, failed
