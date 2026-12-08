"""Core of the next-token playground: ask a local model (Ollama) for the probabilities of what it writes next.

Three modes over a context (what the model reads) and an answer so far (what it has "already written"):
  token : the 20 most likely next tokens
  word  : walk the token tree until the next word ends and add up the paths per word
          (`.getBy` + `Label` + `(` counts for `.getByLabel`); an experiment can set its own stop rule
  line  : let the model finish the line, with the probability of every token it picked
"""
import json, math, pathlib, re, time, urllib.request

HERE = pathlib.Path(__file__).parent
OLLAMA = "http://localhost:11434"
TOP, MAX_CALLS, MAX_DEPTH = 20, 200, 14
WORD = r"^([^\w$]*[\w$]+)[^\w$]"          # the next word once it has ended, leading punctuation kept

# Chat formats written by hand, so the answer can be started for the model. `t` is the reasoning
# the model "already did"; both models write one before they answer.
FORMATS = {
    "gpt-oss": lambda c, t: ("<|start|>system<|message|>You are ChatGPT, a large language model trained by OpenAI.\nKnowledge cutoff: 2024-06\n\nReasoning: low\n\n"
                             "# Valid channels: analysis, commentary, final. Channel must be included for every message.<|end|>"
                             "<|start|>user<|message|>" + c + "<|end|><|start|>assistant<|channel|>analysis<|message|>" + t + "<|end|>"
                             "<|start|>assistant<|channel|>final<|message|>"),
    "deepseek-r1": lambda c, t: "<｜begin▁of▁sentence｜><｜User｜>" + c + "<｜Assistant｜><think>\n" + t + "\n</think>\n\n",
}
THINK_END = {"gpt-oss": " Write it.", "deepseek-r1": " I will write it."}

def family(model):
    return next((f for f in FORMATS if model.startswith(f)), None)

def thinking(model, experiment):
    fam = family(model)
    return experiment["thinking"] + THINK_END[fam] if fam else ""

def models():
    with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=10) as r:
        return sorted(m["name"] for m in json.load(r)["models"])

def experiments():
    """Every folder under experiments/: experiment.json plus its text parts, contexts put together."""
    out = []
    for d in sorted(p for p in (HERE / "experiments").iterdir() if (p / "experiment.json").exists()):
        e = json.loads((d / "experiment.json").read_text())
        part = lambda n: (d / f"{n}.txt").read_text().rstrip("\n")
        e["id"], e["answer"] = d.name, part("answer")
        e["contexts"] = [{"name": c["name"], "context": "\n\n".join(part(p) for p in c["parts"])} for c in e["contexts"]]
        out.append(e)
    return out

def _post(path, body):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)

def ask(q, prefix, n=1, top=TOP):
    """Ollama's logprobs for the next n tokens after context + prefix."""
    q["calls"] += 1
    base = {"model": q["model"], "stream": False, "logprobs": True, "top_logprobs": top, "options": {"num_predict": n, "temperature": 0}}
    fam = family(q["model"])
    if q["format"] == "plain":                       # no chat: the context, a blank line, the answer, as one text
        r = _post("/api/generate", {**base, "raw": True, "prompt": (q["context"] + "\n\n" if q["context"] else "") + prefix})
    elif fam:                                        # chat format written by hand
        r = _post("/api/generate", {**base, "raw": True, "prompt": FORMATS[fam](q["context"], q["thinking"]) + prefix})
    else:                                            # any other model: Ollama applies its template and continues the assistant message
        r = _post("/api/chat", {**base, "messages": [{"role": "user", "content": q["context"]}, {"role": "assistant", "content": prefix}]})
    if "logprobs" not in r:
        raise RuntimeError("Ollama returned no logprobs. Update Ollama (tested on 0.40.19).")
    return r["logprobs"]

def top_tokens(q, prefix):
    lp = ask(q, prefix)
    return [(t["token"], math.exp(t["logprob"])) for t in lp[0]["top_logprobs"] if t["token"]] if lp else []

def walk(q, prefix, stop, min_p, acc="", p=1.0, depth=0, out=None):
    out = {} if out is None else out
    if q["calls"] >= MAX_CALLS:
        q["cut"] = True
        return out
    for tok, tp in top_tokens(q, prefix + acc):
        if p * tp < min_p:
            continue
        s = acc + tok
        m = stop.match(s)
        label, raw = ((m.group(1).strip() or "(newline)"), s[:m.end(1)]) if m else (None, s)
        if label is None and depth + 1 >= MAX_DEPTH:
            label = s.strip() or "(whitespace)"
        if label is not None:                        # raw: the text as the model spelled it, kept for the most likely spelling
            old = out.get(label, (0, raw, 0))
            out[label] = (old[0] + p * tp, raw if p * tp > old[2] else old[1], max(old[2], p * tp))
        else:
            walk(q, prefix, stop, min_p, s, p * tp, depth + 1, out)
    return out

def run(body, experiment=None):
    """One request from the page or the command line. `experiment` adds its stop rule and what counts as right or wrong."""
    q = {"model": body["model"], "context": body.get("context", ""), "format": body.get("format", "chat"), "calls": 0, "cut": False,
         "thinking": body.get("thinking") or (thinking(body["model"], experiment) if experiment else "")}
    prefix, mode, t0 = body.get("prefix", ""), body.get("mode", "token"), time.time()
    # `.locator` and `.get` are single tokens. An answer that ends in a lone "." is text the model
    # has rarely seen, so step back over the dot and keep only the results that start with it.
    healed = mode != "line" and prefix.endswith(".") and not prefix.endswith("..")
    base = prefix[:-1] if healed else prefix
    if mode == "line":
        toks = []
        for t in ask(q, prefix, n=int(body.get("max_tokens", 48)), top=5):
            toks.append({"text": t["token"], "p": math.exp(t["logprob"]), "alts": [{"text": a["token"], "p": math.exp(a["logprob"])} for a in t["top_logprobs"]]})
            if "\n" in t["token"]:
                break
        res = {"tokens": toks}
    else:
        own = experiment and mode == "fork" and experiment.get("stop")
        stop = re.compile(own or WORD, re.S)
        if mode == "token":
            pairs = [(k, v, k) for k, v in top_tokens(q, base)]
        else:
            pairs = [(k, v[0], v[1]) for k, v in walk(q, base, stop, float(body.get("min_p", 0.003))).items()]
        if healed:
            pairs = [x for x in pairs if x[0].startswith(".")]
        pairs.sort(key=lambda x: -x[1])
        kind = lambda k: "" if not experiment or mode == "token" else ("right" if re.search(experiment["right"], k) else "wrong" if re.search(experiment["wrong"], k) else "")
        items = [{"text": k, "p": v, "raw": raw, "kind": kind(k)} for k, v, raw in pairs]
        res = {"items": items, "covered": sum(x[1] for x in pairs), "base": base,
               "right": sum(i["p"] for i in items if i["kind"] == "right"), "wrong": sum(i["p"] for i in items if i["kind"] == "wrong")}
    return {**res, "mode": mode, "healed": healed, "calls": q["calls"], "cut": q["cut"], "ms": round((time.time() - t0) * 1000),
            "format": "plain" if q["format"] == "plain" else (family(q["model"]) or "ollama chat template")}
