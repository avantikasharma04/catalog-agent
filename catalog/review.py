from pydantic import ValidationError

from catalog import rules
from catalog.schema import Product
from catalog.versions import rule_fibers


def form_values(raw, data):
    fibers = ", ".join(f"{f['percent']:g}% {f['fiber']}" for f in data.get("fibers") or [])
    path = " > ".join(data[k] for k in ("department", "category", "subcategory")) if data.get("department") else ""
    return {
        "supplier_sku": raw.get("supplier_sku", ""), "title": data.get("title", ""), "path": path,
        "supplier_color": raw.get("color", ""), "color_name": data.get("color_name", ""),
        "color_family": data.get("color_family", ""), "sizes": raw.get("sizes", ""), "fibers": fibers,
        "wholesale_price": raw.get("wholesale_price", ""),
        "country_of_origin": data.get("country_of_origin") or "", "care": data.get("care") or "",
    }


def price_needs_confirming(form, before, problems):
    flagged = any(p.get("code") in ("missing_price", "price_outlier") for p in problems)
    return flagged or form["wholesale_price"].strip() != before["wholesale_price"].strip()


def resolve(form, supplier_id, supplier):
    form = {k: str(v).strip() for k, v in form.items()}
    problems = {}
    data = {
        "supplier_id": supplier_id, "supplier_sku": form["supplier_sku"], "title": form["title"],
        "supplier_color": form["supplier_color"] or form["color_name"], "color_name": form["color_name"],
        "color_family": form["color_family"], "size_system": supplier["size_system"], "currency": supplier["currency"],
        "country_of_origin": form["country_of_origin"] or None, "care": form["care"] or None,
    }
    for name in ("supplier_sku", "title", "color_name"):
        if not form[name]:
            problems[name] = "Required"
    if form["color_family"] not in rules.COLORS:
        problems["color_family"] = "Choose a color family"
    if form["path"] in rules.PATHS:
        data["department"], data["category"], data["subcategory"] = form["path"].split(" > ")
        if data["department"] not in supplier["departments"]:
            problems["path"] = f"{supplier['name']} does not make {data['department']}'s clothing"
    else:
        problems["path"] = "Choose a category"
    price = rules.parse_price(form["wholesale_price"])
    if not price:
        problems["wholesale_price"] = "Enter the wholesale price"
    else:
        data["wholesale_price"] = price
        data["retail_price_usd"] = rules.retail_price(price, supplier["currency"])
    try:
        data["sizes"] = rules.expand_sizes(form["sizes"], supplier["size_system"])
        data["us_sizes"] = rules.to_us(data["sizes"], supplier["size_system"])
    except rules.RuleError as error:
        problems["sizes"] = str(error)
    fibers = [f.model_dump() for f in rule_fibers(form["fibers"])]
    total = sum(f["percent"] for f in fibers)
    if not fibers:
        problems["fibers"] = "Write it like 55% linen, 45% cotton"
    elif abs(total - 100) > 0.01:
        problems["fibers"] = f"Adds up to {total:g}%, not 100%"
    data["fibers"] = fibers
    if not problems:
        try:
            data = Product(**data).model_dump(mode="json")
        except ValidationError as error:
            problems = {str(e["loc"][0]): e["msg"] for e in error.errors()}
    return data, problems
