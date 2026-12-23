import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.llm import Model, ModelError
from catalog.parse import parse_file
from catalog.pipeline import process
from catalog.score import load_key, report, score
from catalog.suggest import suggest

FOLDER = ROOT / "data" / "suppliers"
EARLIER_FIELDS = ["supplier_sku", "title", "supplier_color", "sizes", "fibers", "wholesale_price"]


def run_file(conn, name, suppliers, model):
    parsed = parse_file(FOLDER / name)
    supplier_id = name[:3]
    supplier = suppliers[supplier_id]
    db.save_supplier(conn, supplier_id, supplier["name"])
    if db.find_file(conn, supplier_id, parsed.sha256):
        print(f"{name}: already processed, nothing to do")
        return None
    mapping, earlier = None, []
    if parsed.kind == "table":
        saved = db.find_mapping(conn, supplier_id, parsed.columns)
        if not saved or saved["status"] != "approved":
            print(f"{name}: no approved mapping for this layout, skipped")
            return None
        mapping = saved["mapping"]
    else:
        earlier = [{k: p[k] for k in EARLIER_FIELDS} for p in db.known_products(conn, supplier_id)]
    before = model.total.cost_usd
    results = process(parsed, supplier_id, supplier, mapping, model, earlier)
    suggestions = suggest(results, model)
    file_id = db.save_file(conn, supplier_id, name, parsed.sha256)
    known = db.known_rows(conn, supplier_id)
    fresh = [(i, r) for i, r in enumerate(results) if r["raw"] not in known.get(r["raw"]["supplier_sku"], [])]
    for sku in {r["raw"]["supplier_sku"] for _, r in fresh}:
        db.replace_open_items(conn, supplier_id, sku)
    for i, r in fresh:
        sku = r["raw"]["supplier_sku"]
        if r["problems"]:
            db.save_review_item(conn, supplier_id, sku, file_id, r["raw"], r["data"], r["problems"],
                                suggestions.get(i, []))
        else:
            db.save_product(conn, supplier_id, sku, file_id, r["data"], r["raw"])
        db.save_trace(conn, "product", r, file_id=file_id, supplier_sku=sku)
    conn.commit()
    review = sum(1 for _, r in fresh if r["problems"])
    new = sum(1 for _, r in fresh if r["raw"]["supplier_sku"] not in known)
    print(f"{name}: {new} new, {len(fresh) - new} changed, {len(results) - len(fresh)} unchanged. "
          f"{len(fresh) - review} ready, {review} to review, "
          f"${model.total.cost_usd - before:.4f}", flush=True)
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--save", default="latest")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    key = load_key(ROOT / "data" / "answer_key.csv")
    names = args.files or list(dict.fromkeys(row["file"] for row in key))
    results = {}
    try:
        model = Model()
        with db.connect() as conn:
            db.create_tables(conn)
            if args.fresh:
                db.clear_results(conn)
                conn.commit()
            scored_files = {row["file"] for row in key}
            for name in names:
                outcome = run_file(conn, name, suppliers, model)
                if outcome is not None and name in scored_files:
                    results[name] = outcome
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")
    if results:
        scored = score(results, key)
        folder = ROOT / "results"
        folder.mkdir(exist_ok=True)
        (folder / f"{args.save}.json").write_text(
            json.dumps({"cost_usd": model.total.cost_usd, "calls": model.total.calls,
                        "score": scored, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n" + report(scored))
        print("\nMisses:")
        for file, sku, field, got, expected in scored["misses"]:
            print(f"  {sku:12} {field:18} got {got}, expected {expected}")
        print("\nSent to review:")
        for items in results.values():
            for r in items:
                for p in r["problems"]:
                    print(f"  {r['raw']['supplier_sku']:12} {p['code']:16} {p['message']}")
    print(f"\nModel calls: {model.total.calls}, cost ${model.total.cost_usd:.4f}")


if __name__ == "__main__":
    main()
