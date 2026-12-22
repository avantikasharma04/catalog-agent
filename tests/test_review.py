import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from catalog.llm import Model
from catalog.review import form_values, price_needs_confirming, resolve
from catalog.suggest import Suggestions, suggest

SUPPLIERS = json.loads((Path(__file__).resolve().parent.parent / "data" / "suppliers.json").read_text(encoding="utf-8"))
FORM = {"supplier_sku": "BW14-NAV", "title": "Tailored Shorts", "path": "women > Bottoms > Shorts", "supplier_color": "Navy",
        "color_name": "Navy", "color_family": "Navy", "sizes": "8/10/12", "fibers": "55% linen, 45% cotton",
        "wholesale_price": "£16.50", "country_of_origin": "", "care": ""}


def test_a_correct_form_becomes_a_product_with_prices_from_code():
    data, problems = resolve(FORM, "S02", SUPPLIERS["S02"])
    assert problems == {}
    assert data["us_sizes"] == ["4", "6", "8"]
    assert data["retail_price_usd"] == 48


@pytest.mark.parametrize("field,value", [("fibers", "55% linen, 4.5% cotton"), ("sizes", "8/1012"), ("wholesale_price", "TBC"),
                                         ("path", ""), ("path", "men > Bottoms > Shorts"), ("supplier_sku", " "), ("color_family", "Sky")])
def test_a_person_cannot_save_a_product_that_breaks_the_rules(field, value):
    _, problems = resolve({**FORM, field: value}, "S02", SUPPLIERS["S02"])
    assert list(problems) == [field]


def test_an_unreadable_row_gives_an_almost_empty_form():
    form = form_values({"supplier_sku": "X1", "broken": "X1,oops"}, {"supplier_id": "S02"})
    assert form["supplier_sku"] == "X1"
    assert form["title"] == form["path"] == ""


def test_suggestions_only_attach_to_flagged_products():
    results = [{"raw": {"supplier_sku": "A"}, "problems": []},
               {"raw": {"supplier_sku": "B"}, "problems": [{"message": "Fibers add up to 59.5%"}]}]
    answer = Suggestions(suggestions=[
        {"item": 1, "field": "fibers", "value": "55% linen, 45% cotton", "reason": "Other colors say 45%"},
        {"item": 0, "field": "title", "value": "x", "reason": "x"}])
    client = SimpleNamespace(messages=SimpleNamespace(parse=lambda **_: SimpleNamespace(
        parsed_output=answer, stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1))))
    found = suggest(results, Model(client))
    assert list(found) == [1]
    assert found[1][0]["value"] == "55% linen, 45% cotton"


def test_a_new_or_suspicious_price_needs_the_supplier_to_confirm_it():
    before = {**FORM, "wholesale_price": ""}
    outlier = [{"code": "price_outlier", "message": "x"}]
    fibers = [{"code": "fiber_sum", "message": "x"}]
    assert price_needs_confirming(FORM, before, fibers)
    assert price_needs_confirming(FORM, FORM, outlier)
    assert not price_needs_confirming(FORM, FORM, fibers)
