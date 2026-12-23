from collections import Counter, defaultdict
from statistics import median

from pydantic import ValidationError

from catalog import rules
from catalog.extract import judge, read_table, read_text, skipped_lines
from catalog.schema import Product

OUTLIER_RATIO = 3


def problem(code, message):
    return {"code": code, "message": message}


def build(record, judgment, supplier_id, supplier, source_numbers):
    problems = []
    system, currency = supplier["size_system"], supplier["currency"]
    data = {
        "supplier_id": supplier_id, "supplier_sku": record["supplier_sku"], "supplier_color": record["color"],
        "size_system": system, "currency": currency,
        "country_of_origin": rules.country(record["country_of_origin"]) or None, "care": record["care"] or None,
    }
    if record.get("skipped"):
        return data, {}, [problem("not_extracted", f"The file mentions this, but it was not read as a product: {record['skipped']}")]
    if record.get("broken"):
        return data, {}, [problem("unreadable_row", f"This line does not match the columns: {record['broken']}")]
    if record["unclear"]:
        problems.append(problem("ambiguous_text", record["unclear"]))
    for name, label in (("supplier_sku", "SKU"), ("description", "Description"), ("color", "Color")):
        if not record[name]:
            problems.append(problem(f"missing_{name}", f"{label} is missing"))

    price = rules.parse_price(record["wholesale_price"])
    if price is None:
        written = f" (file says \"{record['wholesale_price']}\")" if record["wholesale_price"] else ""
        problems.append(problem("missing_price", f"No wholesale price{written}"))
    else:
        data["wholesale_price"] = price
        data["retail_price_usd"] = rules.retail_price(price, currency)
        if source_numbers is not None and price not in source_numbers:
            problems.append(problem("price_not_in_file", f"{price:g} does not appear in the file"))

    try:
        data["sizes"] = rules.expand_sizes(record["sizes"], system)
        data["us_sizes"] = rules.to_us(data["sizes"], system)
    except rules.RuleError as error:
        problems.append(problem("bad_size_run", str(error)))

    if judgment is None:
        problems.append(problem("no_judgment", "The model returned nothing for this product"))
        return data, {}, problems

    data.update(title=judgment.title, color_family=judgment.color_family, color_name=judgment.color_name)
    if not judgment.color_family:
        problems.append(problem("unknown_color", f"No color family for \"{record['color']}\""))
    if judgment.path:
        department, category, subcategory = judgment.path.split(" > ")
        data.update(department=department, category=category, subcategory=subcategory)
        stated = rules.department(record["department"])
        if stated and stated != department:
            problems.append(problem("department_conflict", f"File says {stated}, category says {department}"))
        elif department not in supplier["departments"]:
            problems.append(problem("department_conflict", f"{supplier['name']} does not make {department}'s clothing"))
    else:
        problems.append(problem("unknown_category", f"No category for \"{record['description']}\""))

    fibers = [f.model_dump() for f in judgment.fibers]
    data["fibers"] = fibers
    total = sum(f["percent"] for f in fibers)
    if not record["fibers"]:
        problems.append(problem("missing_fibers", "Fiber composition is missing"))
    elif sorted(f["percent"] for f in fibers) != rules.percentages(record["fibers"]):
        problems.append(problem("fibers_changed", f"Model's fibers do not match the file: {record['fibers']}"))
    elif abs(total - 100) > 0.01:
        problems.append(problem("fiber_sum", f"Fibers add up to {total:g}%"))
    return data, judgment.confidence.model_dump(), problems


def check_across(results):
    counts = Counter(r["raw"]["supplier_sku"] for r in results if r["raw"]["supplier_sku"])
    styles = defaultdict(list)
    for r in results:
        if r["data"].get("wholesale_price"):
            styles[r["raw"]["description"]].append(r["data"]["wholesale_price"])
    for r in results:
        sku, price = r["raw"]["supplier_sku"], r["data"].get("wholesale_price")
        if counts[sku] > 1:
            r["problems"].append(problem("duplicate_sku", f"{counts[sku]} products share the SKU {sku}"))
        if price:
            usual = median(styles[r["raw"]["description"]])
            if max(price / usual, usual / price) > OUTLIER_RATIO:
                r["problems"].append(problem("price_outlier", f"{price:g} but the same style is usually {usual:g}"))


def check_schema(result):
    if result["problems"]:
        return
    try:
        result["data"] = Product(**result["data"]).model_dump(mode="json")
    except ValidationError as error:
        for issue in error.errors():
            field = ".".join(str(part) for part in issue["loc"])
            result["problems"].append(problem("invalid_field", f"{field}: {issue['msg']}"))


def process(parsed, supplier_id, supplier, mapping, model, earlier=()):
    if parsed.kind == "table":
        records, numbers = read_table(parsed, mapping), None
    else:
        records = read_text(parsed, model, list(earlier))
        records += skipped_lines(parsed.text, records)
        numbers = set(rules.numbers(parsed.text)) | {e["wholesale_price"] for e in earlier}
    judgments, origin, care = judge(records, parsed.notes, supplier, model)
    return assemble(records, judgments, origin, care, supplier_id, supplier, numbers)


def assemble(records, judgments, origin, care, supplier_id, supplier, numbers=None):
    results = []
    for i, record in enumerate(records):
        record = {**record, "country_of_origin": record["country_of_origin"] or origin, "care": record["care"] or care}
        data, confidence, problems = build(record, judgments.get(i), supplier_id, supplier, numbers)
        results.append({"raw": record, "data": data, "confidence": confidence, "problems": problems})
    check_across(results)
    for result in results:
        check_schema(result)
    return results
