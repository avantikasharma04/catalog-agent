import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from catalog.extract import Judgments, RawProducts
from catalog.llm import Model
from catalog.parse import parse_file
from catalog.pipeline import process
from catalog.score import load_key, score
from tests.test_mapping import mapping_for

DATA = Path(__file__).resolve().parent.parent / "data"
KEY = load_key(DATA / "answer_key.csv")
SUPPLIERS = json.loads((DATA / "suppliers.json").read_text(encoding="utf-8"))
TABLES = ["S01_aldine_ss27.xlsx", "S01_aldine_aw27.xlsx", "S02_brightwell_ss27.csv", "S03_casa_moretti_ss27.pdf",
          "S04_denholm_ss27.xlsx", "S06_fjordline_ss27.xlsx", "S07_garrick_ss27.csv", "S07_garrick_aw27.csv",
          "S09_ilex_ss27.xlsx"]
PLANTED_FIBERS = {"AL106-KHA": [60, 30], "BW13-EME": [63, 33, 14], "CM-A3-GRI": [64, 22, 4],
                  "DH504-MAR": [97, 5], "FJ-03-SNO": [48, 32, 10]}


class PerfectReader:
    def __init__(self, name, change=None):
        self.messages = self
        self.rows = [r for r in KEY if r["file"] == name]
        self.change = change

    def parse(self, output_format, messages, **_):
        prompt = messages[0]["content"]
        if output_format is RawProducts:
            answer = RawProducts(products=[])
        else:
            sheet = json.loads(prompt)
            products = [self.judge(r["row"]) for r in sheet["rows"]]
            if self.change:
                products = self.change(products)
            made = "Italy" if any("Made in Italy" in n for n in sheet["notes"]) else ""
            answer = Judgments(country_of_origin=made, care="", products=products)
        return SimpleNamespace(parsed_output=answer, stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=1, output_tokens=1))

    def judge(self, index):
        key = self.rows[index]
        fibers = [{"fiber": p.split()[1], "percent": float(p.split()[0])} for p in key["fibers"].split("; ") if p]
        if not fibers:
            numbers = PLANTED_FIBERS[key["supplier_sku"]]
            fibers = [{"fiber": f, "percent": n} for f, n in zip(["cotton", "linen", "elastane"], numbers)]
        return {"row": index, "title": key["title"], "color_family": key["color_family"],
                "color_name": key["supplier_color"], "fibers": fibers,
                "path": f"{key['department']} > {key['category']} > {key['subcategory']}",
                "confidence": {"title": 90, "path": 90, "color_family": 90, "fibers": 90}}


def run(name, change=None):
    supplier_id = name[:3]
    model = Model(PerfectReader(name, change))
    return process(parse_file(DATA / "suppliers" / name), supplier_id, SUPPLIERS[supplier_id],
                   mapping_for(name).model_dump(), model)


@pytest.mark.parametrize("name", TABLES)
def test_with_perfect_judgment_code_gets_every_field_and_problem_right(name):
    scored = score({name: run(name)}, KEY)
    assert scored["misses"] == []
    assert not {"planted_missed", "false_alarm", "false_approval", "missing", "extra"} & set(scored["outcome"])


def test_model_quietly_fixing_fibers_is_caught():
    def fix(products):
        products[0]["fibers"] = [{"fiber": "linen", "percent": 50}, {"fiber": "viscose", "percent": 50}]
        return products
    result = run("S01_aldine_ss27.xlsx", fix)[0]
    assert result["problems"][0]["code"] == "fibers_changed"


def test_row_skipped_by_the_model_goes_to_review():
    result = run("S01_aldine_ss27.xlsx", lambda products: products[1:])[0]
    assert result["problems"][0]["code"] == "no_judgment"


def test_scorer_counts_a_wrong_price_as_a_false_approval():
    name = "S01_aldine_ss27.xlsx"
    results = run(name)
    results[0]["data"]["wholesale_price"] = 24.0
    assert score({name: results}, KEY)["outcome"]["false_approval"] == 1


def test_category_outside_the_suppliers_departments_goes_to_review():
    def swap(products):
        products[0]["path"] = "men > Tops > Shirts"
        return products
    result = run("S01_aldine_ss27.xlsx", swap)[0]
    assert result["problems"][0]["code"] == "department_conflict"


def test_unreadable_row_goes_to_review_and_the_rest_continue():
    name = "S02_brightwell_ss27.csv"
    parsed = parse_file(DATA / "suppliers" / name)
    parsed.rows[0] = {"_broken": "BW10-GAR,oops", "_first": "BW10-GAR"}
    results = process(parsed, "S02", SUPPLIERS["S02"], mapping_for(name).model_dump(), Model(PerfectReader(name)))
    assert len(results) == 18
    assert results[0]["raw"]["supplier_sku"] == "BW10-GAR"
    assert [p["code"] for p in results[0]["problems"]] == ["unreadable_row"]
    assert results[1]["problems"] == []
