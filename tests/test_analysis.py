import pytest

from catalog.analysis import confidence_bands, confidence_routing, error_causes
from catalog.titles import agreement

ROW = {"file": "a", "supplier_color": "Red", "expected_outcome": "draft", "also_accept_color": "", "department": "women",
       "category": "Tops", "subcategory": "Shirts", "color_family": "Red", "sizes": "S M", "us_sizes": "S M",
       "fibers": "100 cotton", "wholesale_price": "10.00", "currency": "USD", "retail_price_usd": "18",
       "country_of_origin": "", "care": ""}
KEY = [{**ROW, "supplier_sku": sku} for sku in ("A", "B", "C")]


def item(sku, color="Red", confidence=95, problems=()):
    data = {"department": "women", "category": "Tops", "subcategory": "Shirts", "color_family": color, "sizes": ["S", "M"],
            "us_sizes": ["S", "M"], "fibers": [{"fiber": "cotton", "percent": 100}], "wholesale_price": 10,
            "currency": "USD", "retail_price_usd": 18}
    return {"raw": {"supplier_sku": sku, "color": "Red"}, "data": data, "problems": list(problems),
            "confidence": {"path": 99, "color_family": confidence}}


RUNS = [{"results": {"a": [item("A"), item("B", "Pink", 50), item("C", "Pink", 50, ["flagged"])]}},
        {"results": {"a": [item("A", "Orange", 72), item("B", "Pink", 50), item("C")]}}]


def test_errors_are_grouped_by_cause_and_repeats_are_counted():
    assert error_causes(RUNS, KEY) == [{"cause": "Color choice", "per_run": 1.5, "every_run": 1, "examples": ["A", "B"]}]


def test_confidence_bands_only_count_products_that_passed():
    bands = confidence_bands(RUNS, KEY)
    assert bands["90 to 100"] == {"right": 2}
    assert bands["under 70"] == {"wrong": 2}


def test_routing_shows_what_a_cutoff_costs_and_catches():
    row = next(r for r in confidence_routing(RUNS, KEY) if r["cutoff"] == 70)
    assert (row["extra_reviews"], row["caught"], row["wrong"]) == (1, 1, 1.5)


def test_agreement_is_corrected_for_luck():
    mine = {1: True, 2: True, 3: False, 4: False}
    result = agreement(mine, {1: True, 2: False, 3: False, 4: False})
    assert result["agree"] == 0.75
    assert result["kappa"] == pytest.approx(0.5)
    assert (result["bad_caught"], result["good_called_bad"]) == (2, 1)
