from collections import Counter, defaultdict

from catalog.score import FIELDS, is_right

CAUSES = {"category": "Category choice", "subcategory": "Category choice", "department": "Category choice",
          "color_family": "Color choice", "sizes": "Sizes", "us_sizes": "Sizes", "fibers": "Fibers",
          "wholesale_price": "Price or currency", "retail_price_usd": "Price or currency",
          "currency": "Price or currency", "country_of_origin": "Origin or care", "care": "Origin or care"}
CUTOFFS = [60, 70, 75, 80, 90]


def identity(file, raw):
    return file, raw["supplier_sku"], raw["color"].lower()


def passed_products(saved, key):
    rows = {(r["file"], r["supplier_sku"], r["supplier_color"].lower()): r for r in key}
    for file, items in saved["results"].items():
        for item in items:
            row = rows.get(identity(file, item["raw"]))
            if row is None or item["problems"]:
                continue
            wrong = [f for f in FIELDS if not (row["expected_outcome"] == "review" and not row[f])
                     and not is_right(item["data"], row, f)]
            yield identity(file, item["raw"]), item, wrong + (["planted"] if row["expected_outcome"] == "review" else [])


def lowest_confidence(item):
    scores = item["confidence"]
    return scores["all"] if "all" in scores else min(scores["path"], scores["color_family"])


def confidence_bands(runs, key):
    bands = defaultdict(Counter)
    for saved in runs:
        for _, item, wrong in passed_products(saved, key):
            score = lowest_confidence(item)
            band = "90 to 100" if score >= 90 else "80 to 89" if score >= 80 else "70 to 79" if score >= 70 else "under 70"
            bands[band]["wrong" if wrong else "right"] += 1
    return {name: bands[name] for name in ("90 to 100", "80 to 89", "70 to 79", "under 70") if bands[name]}


def confidence_routing(runs, key):
    table = []
    for cutoff in CUTOFFS:
        extra = caught = total = 0
        for saved in runs:
            for _, item, wrong in passed_products(saved, key):
                total += bool(wrong)
                if lowest_confidence(item) < cutoff:
                    extra += 1
                    caught += bool(wrong)
        table.append({"cutoff": cutoff, "extra_reviews": extra / len(runs), "caught": caught / len(runs), "wrong": total / len(runs)})
    return table


def error_causes(runs, key):
    seen = defaultdict(Counter)
    for saved in runs:
        for product, _, wrong in passed_products(saved, key):
            for cause in {CAUSES.get(field, "Problem not noticed") for field in wrong}:
                seen[cause][product] += 1
    return [{"cause": cause, "per_run": sum(products.values()) / len(runs),
             "every_run": sum(1 for n in products.values() if n == len(runs)), "examples": sorted({p[1] for p in products})[:4]}
            for cause, products in sorted(seen.items(), key=lambda pair: -sum(pair[1].values()))]
