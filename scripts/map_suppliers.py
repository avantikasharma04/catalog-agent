import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.llm import Model, ModelError
from catalog.mapping import FIELDS, check, drift, propose, warnings
from catalog.parse import parse_file

FOLDER = ROOT / "data" / "suppliers"


def compare(mapping, expected):
    pairs = {name: (mapping[name]["column"], expected[name]) for name in FIELDS}
    for name in ("size_columns", "currency", "size_system"):
        pairs[name] = (mapping[name], expected[name])
    return pairs


def show(mapping, problems, notes):
    for name in FIELDS:
        choice = mapping[name]
        print(f"  {name:18} {choice['column'] or '-':20} {choice['reason']}")
    if mapping["size_columns"]:
        print(f"  {'size columns':18} {', '.join(mapping['size_columns'])}")
    print(f"  {'currency':18} {mapping['currency']:20} {mapping['currency_reason']}")
    print(f"  {'size system':18} {mapping['size_system']:20} {mapping['size_system_reason']}")
    for problem in problems:
        print(f"  PROBLEM  {problem}")
    for note in notes:
        print(f"  CHECK    {note}")


def run_propose(conn, names, model, fresh=False):
    if fresh:
        print(f"Dropped {db.drop_unapproved_mappings(conn)} unapproved mappings")
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    key = json.loads((ROOT / "data" / "mapping_key.json").read_text(encoding="utf-8"))
    right = total = 0
    for name in names or key:
        parsed = parse_file(FOLDER / name)
        supplier_id = name[:3]
        print(f"\n{name} ({suppliers[supplier_id]['name']})")
        if parsed.kind != "table":
            print("  Free text, no columns to map")
            continue
        db.save_supplier(conn, supplier_id, suppliers[supplier_id]["name"])
        saved = db.find_mapping(conn, supplier_id, parsed.columns)
        if saved:
            mapping, version = saved["mapping"], saved["version"]
            print(f"  Known layout, reusing version {version} ({saved['status']}), no model call")
        else:
            previous = db.latest_mapping(conn, supplier_id)
            if previous:
                change = drift(previous["source_columns"], parsed.columns)
                print(f"  DRIFT since version {previous['version']}: missing {change['missing']}, new {change['added']}")
            proposal, stats = propose(parsed, model)
            mapping = proposal.model_dump()
            problems, notes = check(proposal, parsed, suppliers[supplier_id]), warnings(proposal, parsed, suppliers[supplier_id])
            version = db.save_mapping(conn, supplier_id, parsed.columns, mapping)
            db.save_trace(conn, "mapping", {"file": name, "version": version, "problems": problems, "warnings": notes},
                          seconds=stats["seconds"], cost_usd=stats["cost_usd"])
            conn.commit()
            show(mapping, problems, notes)
            print(f"  Saved as {supplier_id} version {version}, waiting for approval")
        if name in key:
            pairs = compare(mapping, key[name])
            wrong = {field: pair for field, pair in pairs.items() if pair[0] != pair[1]}
            right += len(pairs) - len(wrong)
            total += len(pairs)
            print(f"  Score {len(pairs) - len(wrong)}/{len(pairs)}")
            for field, (got, expected) in wrong.items():
                print(f"  WRONG    {field}: got {got or 'nothing'}, expected {expected or 'nothing'}")
    if total:
        print(f"\nMapping accuracy: {right}/{total} ({right / total:.0%})")
    print(f"Model calls: {model.total.calls}, cost ${model.total.cost_usd:.4f}")


def run_approve(conn, targets):
    for target in targets:
        supplier_id, version = target.split(":")
        done = db.approve_mapping(conn, supplier_id, int(version))
        print(f"{target} {'approved' if done else 'not found'}")
    conn.commit()


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    proposing = commands.add_parser("propose")
    proposing.add_argument("files", nargs="*")
    proposing.add_argument("--fresh", action="store_true")
    commands.add_parser("approve").add_argument("targets", nargs="+", metavar="S01:1")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    try:
        with db.connect() as conn:
            db.create_tables(conn)
            if args.command == "propose":
                run_propose(conn, args.files, Model(), args.fresh)
            else:
                run_approve(conn, args.targets)
    except (db.DatabaseError, ModelError) as error:
        sys.exit(f"FAILED: {error}")


if __name__ == "__main__":
    main()
