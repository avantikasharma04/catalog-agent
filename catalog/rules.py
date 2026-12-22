import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "data" / "rules"


def load(name):
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))


CATEGORIES = load("categories")
COLORS = load("colors")["families"]
FIBERS = load("fibers")["fibers"]
SIZES = load("sizes")
PRICING = load("pricing")
STYLE_GUIDE = (FOLDER / "style_guide.md").read_text(encoding="utf-8")
PATHS = [f"{department} > {category} > {sub}"
         for department, groups in CATEGORIES.items()
         for category, subs in groups.items() for sub in subs]


class RuleError(Exception):
    pass


def size_scale(system):
    if system == "letter":
        return SIZES["letter"]
    if system == "waist":
        return SIZES["men_waist_inches"]
    return list(SIZES["women_numeric_to_us"][system])


def expand_sizes(text, system):
    scale = size_scale(system)
    text = text.strip().upper()
    if not text:
        raise RuleError("Sizes are missing")
    span = re.fullmatch(r"(\w+)\s*(?:-|–|TO)\s*(\w+)", text)
    sizes = list(span.groups()) if span else [s for s in re.split(r"[\s,/]+", text) if s]
    unknown = [s for s in sizes if s not in scale]
    if unknown:
        raise RuleError(f"Not a {system} size: {', '.join(unknown)}")
    positions = [scale.index(s) for s in sizes]
    if positions != sorted(set(positions)):
        raise RuleError(f"Sizes are out of order or repeated: {text}")
    return scale[positions[0]:positions[-1] + 1] if span else sizes


def to_us(sizes, system):
    table = SIZES["women_numeric_to_us"].get(system)
    return [table[s] for s in sizes] if table else list(sizes)


def parse_price(text):
    match = re.search(r"\d[\d.,]*", text)
    if not match:
        return None
    number = match.group().rstrip(".,")
    if "," in number and "." in number:
        thousands = "," if number.rfind(".") > number.rfind(",") else "."
        number = number.replace(thousands, "")
    return float(number.replace(",", "."))


def retail_price(wholesale, currency):
    raw = Decimal(str(wholesale)) * Decimal(str(PRICING["fx_to_usd"][currency])) * Decimal(str(PRICING["markup"]))
    ending = PRICING["price_ending"]
    tens = ((raw - ending) / 10).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return max(ending, int(tens) * 10 + ending)


def percentages(text):
    return sorted(float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", text))


def department(text):
    letter = text.strip().lower()[:1]
    return {"w": "women", "m": "men"}.get(letter, "")


def numbers(text):
    return [parse_price(n) for n in re.findall(r"\d[\d.,]*", text)]


def country(text):
    return re.sub(r"(?i)^\s*(?:made|produced|manufactured) in\s+", "", text).strip()
