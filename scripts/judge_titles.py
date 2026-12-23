import argparse
import csv
import json
import random
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog.llm import Model, ModelError
from catalog.titles import agreement, judge

SAMPLE = ROOT / "data" / "title_labels.csv"
SOURCES = [("pipeline_dec22", 26), ("hybrid_run1", 14), ("rules_run1", 10)]
COLUMNS = ["item", "source", "supplier_wrote", "title", "my_label"]


def titles_in(run):
    saved = json.loads((ROOT / "results" / f"{run}.json").read_text(encoding="utf-8"))
    found = {}
    for items in saved["results"].values():
        for r in items:
            wrote, title = r["raw"].get("description", ""), r["data"].get("title", "")
            if wrote and title:
                found[(wrote, title)] = None
    return list(found)


def sample():
    if SAMPLE.exists():
        sys.exit(f"{SAMPLE.name} is already there, left alone")
    pick, used, rows = random.Random(27), set(), []
    for run, count in SOURCES:
        pool = [pair for pair in titles_in(run) if pair not in used]
        chosen = pick.sample(pool, count)
        used.update(titles_in(run))
        rows += [{"source": run, "supplier_wrote": wrote, "title": title, "my_label": ""} for wrote, title in chosen]
    pick.shuffle(rows)
    write([{"item": i, **row} for i, row in enumerate(rows, 1)])
    print(f"Wrote {len(rows)} titles to {SAMPLE.relative_to(ROOT)}")


def write(rows):
    with open(SAMPLE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read():
    with open(SAMPLE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(text):
    labels = {int(n): {"G": "good", "B": "bad"}[letter] for n, letter in re.findall(r"(\d+)([GB])", text.upper())}
    rows = read()
    missing = [r["item"] for r in rows if int(r["item"]) not in labels]
    if missing:
        sys.exit(f"No label for: {', '.join(missing)}")
    write([{**r, "my_label": labels[int(r["item"])]} for r in rows])
    print(f"Saved {len(rows)} labels, {sum(v == 'bad' for v in labels.values())} bad")


def run(source):
    rows = read()
    if not all(r["my_label"] for r in rows):
        sys.exit("Label the titles first.")
    model = Model()
    verdicts = judge([(int(r["item"]), r["supplier_wrote"], r["title"]) for r in rows], model)
    mine = {int(r["item"]): r["my_label"] == "good" for r in rows}
    result = agreement(mine, {i: v.good for i, v in verdicts.items()})
    print(f"Judge agrees with you on {result['agree']:.0%} of {result['titles']} titles, kappa "
          + (f"{result['kappa']:.2f}" if result["kappa"] is not None else "not defined"))
    print(f"You called {result['bad_titles']} bad. It caught {result['bad_caught']} of them "
          f"and called {result['good_called_bad']} of your good ones bad.")
    for r in rows:
        verdict = verdicts[int(r["item"])]
        if verdict.good != mine[int(r["item"])]:
            print(f"  {r['supplier_wrote']} => {r['title']}\n      you: {r['my_label']}, judge: {verdict.reason}")
    pairs = titles_in(source)
    every = judge([(i, wrote, title) for i, (wrote, title) in enumerate(pairs)], model)
    good = sum(v.good for v in every.values())
    print(f"\n{source}: the judge calls {good}/{len(pairs)} titles good")
    (ROOT / "results" / "title_judge.json").write_text(json.dumps(
        {"agreement": result, "source": source, "good": good, "titles": len(pairs), "cost_usd": model.total.cost_usd,
         "verdicts": {i: v.model_dump() for i, v in verdicts.items()}}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Cost ${model.total.cost_usd:.4f}")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sample")
    commands.add_parser("save").add_argument("labels")
    commands.add_parser("run").add_argument("--source", default="hybrid_final1")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    try:
        {"sample": sample, "save": lambda: save(args.labels), "run": lambda: run(args.source)}[args.command]()
    except (ModelError, ValueError) as error:
        sys.exit(f"FAILED: {error}")


if __name__ == "__main__":
    main()
