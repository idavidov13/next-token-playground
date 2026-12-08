#!/usr/bin/env python3
"""Every experiment in every context, as one table: how often the model writes what the rule asks for.

Usage: python3 measure.py [model] [--md]        default model: deepseek-r1:32b
Writes results/<model>.json (every answer and its probability). --md prints the table as Markdown.
"""
import json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nexttoken as nt

args = [a for a in sys.argv[1:] if not a.startswith("--")]
MODEL, MD = (args[0] if args else "deepseek-r1:32b"), "--md" in sys.argv
pct = lambda p: f"{p:.0%}" if p >= 0.0995 else f"{p:.1%}" if p >= 0.001 else "<0.1%"
out, rows = {"model": MODEL, "experiments": {}}, []
for e in nt.experiments():
    out["experiments"][e["id"]] = {"cursor": e["cursor"], "right": e["right_label"], "wrong": e["wrong_label"], "contexts": {}}
    for c in e["contexts"]:
        r = nt.run({"model": MODEL, "context": c["context"], "prefix": e["answer"], "mode": "fork"}, e)
        out["experiments"][e["id"]]["contexts"][c["name"]] = {"right": round(r["right"], 4), "wrong": round(r["wrong"], 4), "covered": round(r["covered"], 4),
                                                             "answers": {i["text"]: round(i["p"], 4) for i in r["items"]}}
        rows.append((e["tab"], c["name"], pct(r["right"]), pct(r["wrong"]), ", ".join(f"`{i['text']}` {pct(i['p'])}" for i in r["items"][:3])))
        print(f"{e['tab']:14} {c['name']:58} right {pct(r['right']):>6}  wrong {pct(r['wrong']):>6}", file=sys.stderr if MD else sys.stdout, flush=True)
(HERE / "results").mkdir(exist_ok=True)
path = HERE / "results" / (re.sub(r"[^\w.-]", "-", MODEL) + ".json")
path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
if MD:
    print("| Experiment | Context | Right | Wrong | Most likely answers |\n| --- | --- | --- | --- | --- |")
    for r in rows:
        print("| " + " | ".join(r) + " |")
print(f"written {path.relative_to(HERE)}", file=sys.stderr)
