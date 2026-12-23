import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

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
SETS = {"main": (ROOT / "data" / "suppliers", ROOT / "data" / "answer_key.csv"),
        "new": (ROOT / "data" / "new_products", ROOT / "data" / "new_products" / "answer_key.csv")}
WORKERS = 2


def run_supplier(version, names, suppliers, mappings, model, folder):
    results = {}
    for name in names:
        started = time.time()
        parsed, supplier_id = parse_file(folder / name), name[:3]
        mapping = mappings.get((supplier_id, tuple(parsed.columns)))
        if parsed.kind == "table" and mapping is None and version != "model":
            raise ModelError(f"No approved mapping for {name}")
        earlier = []
        if parsed.kind != "table":
            earlier = [{k: r["data"][k] for k in EARLIER_FIELDS}
                       for items in results.values() for r in items if not r["problems"]]
        results[name] = VERSIONS[version](parsed, supplier_id, suppliers[supplier_id], mapping, model, earlier)
        print(f"  {version:7} {name:32} {len(results[name]):3} products, {time.time() - started:.0f}s", flush=True)
    return results


def run_version(version, names, suppliers, mappings, folder):
    model = None if version == "rules" else Model()
    groups, started, merged = {}, time.time(), {}
    for name in names:
        groups.setdefault(name[:3], []).append(name)
    with ThreadPoolExecutor(WORKERS) as pool:
        for part in pool.map(lambda g: run_supplier(version, g, suppliers, mappings, model, folder), groups.values()):
            merged.update(part)
    cost, calls = (model.total.cost_usd, model.total.calls) if model else (0.0, 0)
    stats = {"cost_usd": cost, "calls": calls, "seconds": round(time.time() - started, 1), "workers": WORKERS}
    return {name: merged[name] for name in names}, stats


def load_run(path):
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["score"] = score(saved["results"], load_key(SETS[saved.get("set", "main")][1]))
    return saved


def numbers(saved):
    s, o = saved["score"], Counter(saved["score"]["outcome"])
    right = sum(c.get("right", 0) for c in s["fields"].values())
    total = right + sum(c.get("wrong", 0) for c in s["fields"].values())
    passed = o["clean_passed"] + o["planted_missed"]
    return {
        "Products read": s["products"] - o["missing"],
        "Field accuracy %": 100 * right / total if total else 0,
        "Fully right, no person needed": o["fully_right"],
        "Passed": passed,
        "Passed with something wrong": passed - o["fully_right"],
        "  of which price, size, fiber": o["false_approval"],
        "Planted problems missed": o["planted_missed"],
        "Clean products sent to review": o["false_alarm"],
        "Cost, cents": 100 * saved["cost_usd"],
        "Seconds": saved.get("seconds", 0) if saved.get("workers") == WORKERS else 0,
    }


def show_table():
    groups = defaultdict(list)
    for version in VERSIONS:
        for path in sorted(RESULTS.glob(f"{version}_*.json")):
            label = path.stem.rstrip("0123456789")
            groups[label].append(numbers(load_run(path)))
    if not groups:
        return
    print("\nAverages\n" + " " * 32 + "".join(f"{label:>15}" for label in groups))
    print(f"{'Runs':32}" + "".join(f"{len(runs):>15}" for runs in groups.values()))
    for row in next(iter(groups.values()))[0]:
        cells = []
        for runs in groups.values():
            values = [run[row] for run in runs if row != "Seconds" or run[row]]
            cells.append(f"{mean(values):>15.1f}" if values else f"{'-':>15}")
        print(f"{row:32}" + "".join(cells))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("versions", nargs="*")
    parser.add_argument("--label", default="run")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--files", nargs="*")
    parser.add_argument("--set", choices=SETS, default="main")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    folder, key_path = SETS[args.set]
    key = load_key(key_path)
    names = args.files or list(dict.fromkeys(row["file"] for row in key))
    RESULTS.mkdir(exist_ok=True)
    try:
        if args.versions:
            with db.connect() as conn:
                mappings = db.approved_mappings(conn)
        for number in range(1, args.repeat + 1):
            for version in args.versions:
                print(f"{version}, {args.label} {number}")
                results, stats = run_version(version, names, suppliers, mappings, folder)
                scored = score(results, key)
                (RESULTS / f"{version}_{args.label}{number}.json").write_text(
                    json.dumps({**stats, "set": args.set, "score": scored, "results": results}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")
    show_table()


if __name__ == "__main__":
    main()
