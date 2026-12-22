import csv
from collections import Counter, defaultdict

FIELDS = ["department", "category", "subcategory", "color_family", "sizes", "us_sizes", "fibers",
          "wholesale_price", "currency", "retail_price_usd", "country_of_origin", "care"]
CRITICAL = ["sizes", "us_sizes", "fibers", "wholesale_price", "currency", "retail_price_usd"]


def load_key(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def expected_value(row, field):
    text = row[field]
    if field in ("sizes", "us_sizes"):
        return text.split()
    if field == "fibers":
        return {part.split()[1]: float(part.split()[0]) for part in text.split("; ") if part}
    if field in ("wholesale_price", "retail_price_usd"):
        return float(text) if text else None
    return text.strip().lower()


def actual_value(data, field):
    value = data.get(field)
    if field in ("sizes", "us_sizes"):
        return value or []
    if field == "fibers":
        return {f["fiber"]: float(f["percent"]) for f in value or []}
    if field in ("wholesale_price", "retail_price_usd"):
        return float(value) if value is not None else None
    return (value or "").strip().lower()


def is_right(data, row, field):
    actual = actual_value(data, field)
    if field == "color_family":
        allowed = [row["color_family"], *row["also_accept_color"].split()]
        return actual in [a.lower() for a in allowed]
    return actual == expected_value(row, field)


def score(results_by_file, key):
    by_product = {(r["file"], r["supplier_sku"], r["supplier_color"].lower()): r for r in key}
    fields, misses, found = defaultdict(Counter), [], set()
    outcome = Counter()
    for file, results in results_by_file.items():
        for result in results:
            raw = result["raw"]
            identity = (file, raw["supplier_sku"], raw["color"].lower())
            row = by_product.get(identity)
            if row is None or identity in found:
                outcome["extra"] += 1
                misses.append((file, raw["supplier_sku"], "product", raw["color"], "not in the answer key"))
                continue
            found.add(identity)
            broken = set()
            for field in FIELDS:
                skip = row["expected_outcome"] == "review" and not row[field]
                if skip:
                    continue
                right = is_right(result["data"], row, field)
                fields[field]["right" if right else "wrong"] += 1
                if not right:
                    broken.add(field)
                    misses.append((file, raw["supplier_sku"], field, result["data"].get(field), row[field]))
            flagged, planted = bool(result["problems"]), row["expected_outcome"] == "review"
            outcome["planted_caught" if flagged and planted else "planted_missed" if planted
                    else "false_alarm" if flagged else "clean_passed"] += 1
            if not flagged and (planted or broken & set(CRITICAL)):
                outcome["false_approval"] += 1
            if not flagged and not planted and not broken:
                outcome["fully_right"] += 1
    wanted = [r for r in key if r["file"] in results_by_file]
    for row in wanted:
        if (row["file"], row["supplier_sku"], row["supplier_color"].lower()) not in found:
            outcome["missing"] += 1
            misses.append((row["file"], row["supplier_sku"], "product", None, "missing from the output"))
    return {"products": len(wanted), "fields": {k: dict(v) for k, v in fields.items()},
            "outcome": dict(outcome), "misses": misses}


def report(scored):
    right = sum(c.get("right", 0) for c in scored["fields"].values())
    total = right + sum(c.get("wrong", 0) for c in scored["fields"].values())
    lines = [f"Field accuracy: {right}/{total} ({right / total:.1%})" if total else "Nothing to score"]
    for field in FIELDS:
        counts = scored["fields"].get(field, {})
        n = sum(counts.values())
        if n:
            lines.append(f"  {field:18} {counts.get('right', 0)}/{n}")
    o = Counter(scored["outcome"])
    planted, clean = o["planted_caught"] + o["planted_missed"], o["clean_passed"] + o["false_alarm"]
    lines += [f"Planted problems caught: {o['planted_caught']}/{planted}",
              f"False alarms: {o['false_alarm']}/{clean} clean products sent to review",
              f"False approvals: {o['false_approval']} products passed with a wrong price, size, fiber or a planted problem",
              f"Passed with every field right: {o['fully_right']}/{scored['products']}",
              f"Missing products: {o['missing']}, extra products: {o['extra']}"]
    return "\n".join(lines)
