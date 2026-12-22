import csv
from pathlib import Path

import pytest

from catalog import rules

KEY = list(csv.DictReader(open(Path(__file__).resolve().parent.parent / "data" / "answer_key.csv", encoding="utf-8")))


def test_retail_price_agrees_with_the_answer_key():
    for row in KEY:
        if row["wholesale_price"]:
            assert rules.retail_price(float(row["wholesale_price"]), row["currency"]) == int(row["retail_price_usd"])


@pytest.mark.parametrize("text,value", [("£27.50", 27.5), ("€ 46,00", 46.0), ("18,50", 18.5), ("$1,250.00", 1250.0),
                                        ("1.250,00", 1250.0), ("€3.9", 3.9), ("37", 37.0), ("TBC", None),
                                        ("su richiesta", None), ("", None)])
def test_prices_in_every_supplier_style(text, value):
    assert rules.parse_price(text) == value


@pytest.mark.parametrize("text,system,first,last,count", [
    ("36-44", "EU", "36", "44", 5), ("28 to 36", "waist", "28", "36", 8), ("8/10/12/14/16", "UK", "8", "16", 5),
    ("XS to L", "letter", "XS", "L", 4), ("S,M,L,XL", "letter", "S", "XL", 4)])
def test_size_runs(text, system, first, last, count):
    sizes = rules.expand_sizes(text, system)
    assert (sizes[0], sizes[-1], len(sizes)) == (first, last, count)


@pytest.mark.parametrize("text,system", [("44-34", "EU"), ("35-43", "EU"), ("38-64", "IT"), ("30-52", "waist"), ("", "EU")])
def test_impossible_size_runs_are_refused(text, system):
    with pytest.raises(rules.RuleError):
        rules.expand_sizes(text, system)


def test_eu_sizes_convert_to_us():
    assert rules.to_us(["36", "38"], "EU") == ["4", "6"]


@pytest.mark.parametrize("text,expected", [("Made in Turkey", "Turkey"), ("made in Portugal", "Portugal"),
                                           ("Italy", "Italy"), ("", "")])
def test_country_is_only_the_country(text, expected):
    assert rules.country(text) == expected
