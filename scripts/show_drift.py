import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.mapping import FIELDS, REQUIRED, drift
from catalog.parse import parse_file

FOLDER = ROOT / "data" / "suppliers"
PAIRS = [("S01_aldine_ss27.xlsx", "S01_aldine_aw27.xlsx"), ("S07_garrick_ss27.csv", "S07_garrick_aw27.csv")]


def broken_fields(mapping, columns):
    return [name for name in FIELDS if mapping[name]["column"] and mapping[name]["column"] not in columns]


def by_position(old_columns, new_columns, mapping):
    moved = {}
    for name in FIELDS:
        column = mapping[name]["column"]
        if column:
            place = old_columns.index(column)
            moved[name] = new_columns[place] if place < len(new_columns) else ""
    return moved


def main():
    load_dotenv(ROOT / ".env")
    suppliers = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
    try:
        with db.connect() as conn:
            mappings = db.approved_mappings(conn)
    except db.DatabaseError as error:
        sys.exit(f"FAILED: {error}")
    for old_name, new_name in PAIRS:
        old, new, supplier_id = parse_file(FOLDER / old_name), parse_file(FOLDER / new_name), old_name[:3]
        mapping = mappings.get((supplier_id, tuple(old.columns)))
        if not mapping:
            sys.exit(f"{old_name} has no approved mapping yet. Run scripts/map_suppliers.py first.")
        change, broken = drift(old.columns, new.columns), broken_fields(mapping, new.columns)
        print(f"\n{suppliers[supplier_id]['name']}: {old_name} to {new_name}")
        print(f"  Columns gone: {', '.join(change['missing'])}\n  Columns new:  {', '.join(change['added'])}")
        needed = [name for name in broken if name in REQUIRED]
        print(f"  Old mapping by name: {len(needed)} of {len(REQUIRED)} required fields would come out empty")
        wrong = by_position(old.columns, new.columns, mapping)
        first = new.rows[0]
        print(f"  Old mapping by position: price would be read from \"{wrong['wholesale_price']}\", "
              f"giving \"{first.get(wrong['wholesale_price'], '')}\"")
        current = mappings.get((supplier_id, tuple(new.columns)))
        if current:
            column = current["wholesale_price"]["column"]
            print(f"  What happens instead: the file stops until a person approves a new mapping. "
                  f"Approved now, price from \"{column}\", giving \"{first.get(column, '')}\"")
        else:
            print("  What happens instead: the file stops until a person approves a new mapping. None approved yet.")


if __name__ == "__main__":
    main()
