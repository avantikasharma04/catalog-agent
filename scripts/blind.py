import argparse
import csv
import json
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

FOLDER = ROOT / "data" / "blind"
ANSWERS = FOLDER / "answers.csv"
FILES = ["S02_brightwell_ss27.csv", "S04_denholm_ss27.xlsx", "S05_esme_email.txt",
         "S06_fjordline_ss27.xlsx", "S07_garrick_ss27.csv", "S10_juno_email.txt"]
VERSIONS = {"hybrid": process, "model": model_for_everything}


def prepare():
    FOLDER.mkdir(exist_ok=True)
    for name in FILES:
        if (FOLDER / name).exists():
            print(f"{name} is already there, left alone")
        else:
            shutil.copy(ROOT / "data" / "suppliers" / name, FOLDER / name)
            print(f"copied {name}")
    if not ANSWERS.exists():
        with open(ANSWERS, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["file", "supplier_sku", "what_i_changed", "should_go_to_review"])
    print(f"\nEdit the files in {FOLDER.relative_to(ROOT)}, and write each change in answers.csv")


def load_answers():
    with open(ANSWERS, encoding="utf-8-sig") as f:
        rows = [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(f)]
    rows = [row for row in rows if row["supplier_sku"]]
    unknown = {row["file"] for row in rows} - set(FILES)
    if unknown:
        sys.exit(f"FAILED: answers.csv names files that are not in the test: {', '.join(sorted(unknown))}")
    if not rows:
        sys.exit("FAILED: answers.csv is empty")
    return rows


def run(version, suppliers, mappings):
    model, results = Model(), {}
    for name in FILES:
        parsed, supplier_id = parse_file(FOLDER / name), name[:3]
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
        lines.append(f"  {verdict:12} {row['supplier_sku']:12} {row['what_i_changed']}  ->  {why}")
    untouched = [k for k in decisions if k not in touched and k not in already_bad]
    alarms = [k for k in untouched if any(decisions[k])]
    return {"caught": caught, "wanted": wanted, "untouched": len(untouched),
            "false_alarms": [sku for _, sku in alarms], "lines": lines}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "run"])
    args = parser.parse_args()
    if args.command == "prepare":
        return prepare()
    load_dotenv(ROOT / ".env")
    answers = load_answers()
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    already_bad = {(r["file"], r["supplier_sku"]) for r in load_key(ROOT / "data" / "answer_key.csv")
                   if r["expected_outcome"] == "review"}
    try:
        with db.connect() as conn:
            mappings = db.approved_mappings(conn)
        for version in VERSIONS:
            results, cost = run(version, suppliers, mappings)
            verdict = judge(results, answers, already_bad)
            number = 1 + len(list((ROOT / "results").glob(f"blind_{version}*.json")))
            (ROOT / "results" / f"blind_{version}{number}.json").write_text(
                json.dumps({"cost_usd": cost, "verdict": verdict, "results": results}, ensure_ascii=False, indent=1),
                encoding="utf-8")
            print(f"\n{version}: caught {verdict['caught']}/{verdict['wanted']} of your mistakes, "
                  f"{len(verdict['false_alarms'])}/{verdict['untouched']} untouched products sent to review, ${cost:.4f}")
            print("\n".join(verdict["lines"]) + "\n")
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")


if __name__ == "__main__":
    main()
