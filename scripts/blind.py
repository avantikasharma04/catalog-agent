import argparse
import csv
import difflib
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.llm import Model, ModelError
from catalog.parse import parse_file
from catalog.pipeline import process
from catalog.score import load_key
from catalog.versions import model_for_everything

ROUNDS = {1: ("blind", ["S02_brightwell_ss27.csv", "S10_juno_email.txt"]),
          2: ("blind2", ["S07_garrick_ss27.csv", "S10_juno_email.txt"])}
ORIGINALS = ROOT / "data" / "suppliers"
VERSIONS = {"hybrid": process, "model": model_for_everything}


def prepare(number, folder, files):
    folder.mkdir(exist_ok=True)
    for name in files:
        if (folder / name).exists():
            print(f"{name} is already there, left alone")
        else:
            shutil.copy(ORIGINALS / name, folder / name)
            print(f"copied {name}")
    print(f"\nNow change some product lines in those files, save, and run: python scripts/blind.py run --round {number}")


def line_sku(line):
    return re.split(r" / |[,;]", line.removeprefix("- "))[0].strip()


def find_changes(name, folder):
    old = (ORIGINALS / name).read_text(encoding="utf-8").splitlines()
    new = (folder / name).read_text(encoding="utf-8-sig").splitlines()
    skus = {line_sku(line) for line in old if any(c.isdigit() for c in line_sku(line))}
    changes = []
    for kind, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        before, after = old[a:b], new[c:d]
        for i, line in enumerate(after):
            if line.strip():
                previous = before[i] if i < len(before) else ""
                changes.append({"file": name, "supplier_sku": line_sku(line), "before": previous, "after": line,
                                "known": bool(previous) and line_sku(previous) in skus or line_sku(line) in skus})
    return changes


def ask_about(changes, answers_path):
    rows = []
    print(f"You changed {len(changes)} lines. For each one: did your edit make the line wrong, missing something "
          "or impossible to read? A changed price counts as wrong.\n")
    for change in changes:
        print(f"  before: {change['before'] or '(new line)'}\n  after:  {change['after']}")
        answer = ""
        while answer not in ("y", "n"):
            answer = input("  is it wrong now? y or n: ").strip().lower()[:1]
        print()
        rows.append({"file": change["file"], "supplier_sku": change["supplier_sku"],
                     "what_i_changed": f"{change['before']} => {change['after']}",
                     "should_go_to_review": "yes" if answer == "y" else "no"})
    with open(answers_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, ["file", "supplier_sku", "what_i_changed", "should_go_to_review"])
        writer.writeheader()
        writer.writerows(rows)
    return rows


def load_answers(folder, files):
    answers_path = folder / "answers.csv"
    changes = [change for name in files for change in find_changes(name, folder)]
    general = [change for change in changes if not change["known"]]
    changes = [change for change in changes if change["known"]]
    for change in general:
        print(f"Not scored, because it is not a product line: {change['after']}")
    if not changes:
        sys.exit(f"No changed product lines found. Edit the files in data/{folder.name}, save them, then run this again.")
    if answers_path.exists():
        with open(answers_path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if [r["what_i_changed"] for r in rows] == [f"{c['before']} => {c['after']}" for c in changes]:
            return rows
    return ask_about(changes, answers_path)


def run(version, suppliers, mappings, folder, files):
    model, results = Model(), {}
    for name in files:
        parsed, supplier_id = parse_file(folder / name), name[:3]
        mapping = mappings.get((supplier_id, tuple(parsed.columns)))
        if version == "hybrid" and parsed.kind == "table" and mapping is None:
            print(f"  {name}: columns changed, whole file stopped for a person")
            results[name] = None
            continue
        results[name] = VERSIONS[version](parsed, supplier_id, suppliers[supplier_id], mapping, model)
        print(f"  {version} {name}: {len(results[name])} products", flush=True)
    return results, model.total.cost_usd


def judge(results, answers, already_bad):
    decisions = defaultdict(list)
    for name, items in results.items():
        for item in items or []:
            decisions[(name, item["raw"]["supplier_sku"])].append([p["message"] for p in item["problems"]])
    caught, wanted, lines, touched = 0, 0, [], set()
    for row in answers:
        place = (row["file"], row["supplier_sku"])
        touched.add(place)
        should = row["should_go_to_review"].lower().startswith("y")
        if results[row["file"]] is None:
            flagged, why = True, "whole file stopped"
        elif place not in decisions:
            flagged, why = False, "product not in the output"
        else:
            reasons = [reason for item in decisions[place] for reason in item]
            flagged, why = bool(reasons), reasons[0] if reasons else "passed"
        wanted += should
        caught += should and flagged
        verdict = "ok" if flagged == should else "MISSED" if should else "FALSE ALARM"
        after = row["what_i_changed"].split(" => ")[-1]
        lines.append(f"  {verdict:12} {after}\n               system said: {why}")
    untouched = [k for k in decisions if k not in touched and k not in already_bad]
    alarms = [k for k in untouched if any(decisions[k])]
    return {"caught": caught, "wanted": wanted, "untouched": len(untouched),
            "false_alarms": [sku for _, sku in alarms], "lines": lines}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "run"])
    parser.add_argument("--round", type=int, choices=ROUNDS, default=2)
    args = parser.parse_args()
    folder, files = ROOT / "data" / ROUNDS[args.round][0], ROUNDS[args.round][1]
    if args.command == "prepare":
        return prepare(args.round, folder, files)
    load_dotenv(ROOT / ".env")
    answers = load_answers(folder, files)
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    already_bad = {(r["file"], r["supplier_sku"]) for r in load_key(ROOT / "data" / "answer_key.csv")
                   if r["expected_outcome"] == "review"}
    try:
        with db.connect() as conn:
            mappings = db.approved_mappings(conn)
        for version in VERSIONS:
            results, cost = run(version, suppliers, mappings, folder, files)
            verdict = judge(results, answers, already_bad)
            number = 1 + len(list((ROOT / "results").glob(f"blind{args.round}_{version}*.json")))
            (ROOT / "results" / f"blind{args.round}_{version}{number}.json").write_text(
                json.dumps({"cost_usd": cost, "verdict": verdict, "results": results}, ensure_ascii=False, indent=1),
                encoding="utf-8")
            print(f"\n{version}: caught {verdict['caught']}/{verdict['wanted']} of your mistakes, "
                  f"{len(verdict['false_alarms'])}/{verdict['untouched']} untouched products sent to review, ${cost:.4f}")
            print("\n".join(verdict["lines"]) + "\n")
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")


if __name__ == "__main__":
    main()
