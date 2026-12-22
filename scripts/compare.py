import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.llm import Model, ModelError
from catalog.parse import parse_file
from catalog.pipeline import process
from catalog.score import load_key, score
from catalog.versions import model_for_everything, rules_only

VERSIONS = {"rules": rules_only, "model": model_for_everything, "hybrid": process}
EARLIER_FIELDS = ["supplier_sku", "title", "supplier_color", "sizes", "fibers", "wholesale_price"]
RESULTS = ROOT / "results"


def run_version(version, names, suppliers, mappings):
    model = None if version == "rules" else Model()
    results, started = {}, time.time()
    for name in names:
        parsed, supplier_id = parse_file(ROOT / "data" / "suppliers" / name), name[:3]
        mapping = mappings.get((supplier_id, tuple(parsed.columns)))
        if parsed.kind == "table" and mapping is None and version != "model":
            raise ModelError(f"No approved mapping for {name}")
        earlier = []
        if parsed.kind != "table":
            earlier = [{k: r["data"][k] for k in EARLIER_FIELDS}
                       for file, items in results.items() if file[:3] == supplier_id
                       for r in items if not r["problems"]]
        results[name] = VERSIONS[version](parsed, supplier_id, suppliers[supplier_id], mapping, model, earlier)
        spent = f"${model.total.cost_usd:.4f} so far" if model else "free"
        print(f"  {version:7} {name:32} {len(results[name]):3} products, {spent}", flush=True)
    cost, calls = (model.total.cost_usd, model.total.calls) if model else (0.0, 0)
    return results, {"cost_usd": cost, "calls": calls, "seconds": round(time.time() - started, 1)}


def summary(saved):
    s, o = saved["score"], Counter(saved["score"]["outcome"])
    right = sum(c.get("right", 0) for c in s["fields"].values())
    total = right + sum(c.get("wrong", 0) for c in s["fields"].values())
    passed = o["clean_passed"] + o["planted_missed"]
    return {
        "Products read": f"{s['products'] - o['missing']}/{s['products']}",
        "Field accuracy": f"{right / total:.1%}" if total else "-",
        "Fully right, no person needed": f"{o['fully_right']}/{s['products']}",
        "Passed with something wrong": f"{passed - o['fully_right']}/{passed}",
        "  of which price, size, fiber": str(o["false_approval"]),
        "Planted problems caught": f"{o['planted_caught']}/{o['planted_caught'] + o['planted_missed']}",
        "Clean products sent to review": str(o["false_alarm"]),
        "Extra or duplicate rows": str(o["extra"]),
        "Cost for the run": f"${saved['cost_usd']:.4f}",
    }


def show_table(labels):
    columns = {}
    for label in labels:
        path = RESULTS / f"{label}.json"
        if path.exists():
            columns[label] = summary(json.loads(path.read_text(encoding="utf-8")))
    if not columns:
        return
    print("\n" + " " * 32 + "".join(f"{label:>15}" for label in columns))
    for row in next(iter(columns.values())):
        print(f"{row:32}" + "".join(f"{values[row]:>15}" for values in columns.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("versions", nargs="*")
    parser.add_argument("--run", default="run1")
    parser.add_argument("--files", nargs="*")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    key = load_key(ROOT / "data" / "answer_key.csv")
    names = args.files or list(dict.fromkeys(row["file"] for row in key))
    RESULTS.mkdir(exist_ok=True)
    try:
        if args.versions:
            with db.connect() as conn:
                mappings = db.approved_mappings(conn)
        for version in args.versions:
            results, stats = run_version(version, names, suppliers, mappings)
            scored = score(results, key)
            (RESULTS / f"{version}_{args.run}.json").write_text(
                json.dumps({**stats, "score": scored, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")
    show_table([f"{version}_{args.run}" for version in VERSIONS])


if __name__ == "__main__":
    main()
