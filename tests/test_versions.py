import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from catalog import versions
from catalog.llm import Model
from catalog.parse import parse_file
from tests.test_mapping import mapping_for

DATA = Path(__file__).resolve().parent.parent / "data"
SUPPLIERS = json.loads((DATA / "suppliers.json").read_text(encoding="utf-8"))


def record(**values):
    return {"description": "", "department": "", "section": "", "color": "", "fibers": "", **values}


@pytest.mark.parametrize("text,system,path", [
    ("Linen blend midi dress", "EU", "women > Dresses > Midi"),
    ("W's wool wrap coat", "letter", "women > Outerwear > Coats"),
    ("M's car coat", "letter", "men > Outerwear > Coats"),
    ("Camicia seta", "IT", ""),
    ("heavy tee", "letter", "")])
def test_keyword_categories(text, system, path):
    assert versions.rule_path(record(description=text), system) == path


def test_unknown_colors_are_not_guessed():
    assert versions.rule_color("Glacier") == ""
    assert versions.rule_color("Washed Black") == "Black"


def test_rule_fibers_read_abbreviations_and_refuse_unknown_words():
    assert [f.fiber for f in versions.rule_fibers("64%CV 32%PA 4%EA")] == ["viscose", "polyamide", "elastane"]
    assert versions.rule_fibers("97% Baumwolle, 3% Elasthan") == []


def test_rules_only_cannot_read_an_email():
    parsed = parse_file(DATA / "suppliers" / "S10_juno_email.txt")
    assert versions.rules_only(parsed, "S10", SUPPLIERS["S10"], None) == []


def test_rules_only_sends_what_it_does_not_know_to_review():
    name = "S03_casa_moretti_ss27.pdf"
    results = versions.rules_only(parse_file(DATA / "suppliers" / name), "S03", SUPPLIERS["S03"],
                                  mapping_for(name).model_dump())
    codes = {p["code"] for p in results[0]["problems"]}
    assert {"unknown_category", "unknown_color"} <= codes


def test_model_version_has_no_code_safety_net():
    product = versions.FullProduct(
        supplier_sku="A", supplier_color="Ink", color_name="Ink", title="Dress", path="women > Dresses > Midi", color_family="Navy",
        sizes=["36"], us_sizes=["99"], fibers=[{"fiber": "linen", "percent": 40}], wholesale_price=1,
        currency="EUR", retail_price_usd=7, country_of_origin="", care="", needs_review=False, review_reason="", confidence=99)
    answer = versions.FullSheet(products=[product])
    client = SimpleNamespace(messages=SimpleNamespace(parse=lambda **_: SimpleNamespace(
        parsed_output=answer, stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1))))
    parsed = parse_file(DATA / "suppliers" / "S01_aldine_ss27.xlsx")
    assert versions.model_for_everything(parsed, "S01", SUPPLIERS["S01"], None, Model(client))[0]["problems"] == []
