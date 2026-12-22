import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from catalog.llm import Model, ModelError, cost
from catalog.mapping import FIELDS, Mapping, build_prompt, check, drift, propose, warnings
from catalog.parse import parse_file

DATA = Path(__file__).resolve().parent.parent / "data"
KEY = json.loads((DATA / "mapping_key.json").read_text(encoding="utf-8"))
SUPPLIERS = json.loads((DATA / "suppliers.json").read_text(encoding="utf-8"))


def mapping_for(name, **changes):
    expected = {**KEY[name], **changes}
    values = {field: {"column": expected[field], "reason": "test"} for field in FIELDS}
    return Mapping(**values, size_columns=expected["size_columns"], currency=expected["currency"],
                   currency_reason="test", size_system=expected["size_system"], size_system_reason="test")


def load(name):
    return parse_file(DATA / "suppliers" / name)


class FakeClient:
    def __init__(self, answer, stop_reason="end_turn"):
        self.messages = self
        self.answer = answer
        self.stop_reason = stop_reason

    def parse(self, **request):
        self.request = request
        usage = SimpleNamespace(input_tokens=1000, output_tokens=500)
        return SimpleNamespace(parsed_output=self.answer, stop_reason=self.stop_reason, usage=usage)


@pytest.mark.parametrize("name", KEY)
def test_the_mapping_key_passes_every_check(name):
    assert check(mapping_for(name), load(name), SUPPLIERS[name[:3]]) == []


def test_invented_column_is_caught():
    name = "S01_aldine_ss27.xlsx"
    assert "Column does not exist: Colour" in check(mapping_for(name, color="Colour"), load(name), SUPPLIERS[name[:3]])


def test_missing_price_and_reused_column_are_caught():
    name = "S01_aldine_ss27.xlsx"
    problems = check(mapping_for(name, wholesale_price="", care="Col."), load(name), SUPPLIERS[name[:3]])
    assert "No column for wholesale_price" in problems
    assert "Column used twice: Col." in problems


def test_second_price_column_is_flagged_for_a_person():
    name = "S07_garrick_aw27.csv"
    assert "Second price column, confirm which is wholesale: UVP" in warnings(mapping_for(name), load(name), SUPPLIERS[name[:3]])


def test_drift_names_the_renamed_columns():
    change = drift(load("S01_aldine_ss27.xlsx").columns, load("S01_aldine_aw27.xlsx").columns)
    assert "WSP" in change["missing"]
    assert "Cost EUR" in change["added"]


def test_corrected_file_has_no_drift():
    change = drift(load("S09_ilex_ss27.xlsx").columns, load("S09_ilex_ss27_corrected.xlsx").columns)
    assert change == {"missing": [], "added": []}


def test_model_sees_only_a_sample_of_rows():
    prompt = build_prompt(load("S01_aldine_ss27.xlsx"))
    assert "AL101-MID" in prompt
    assert "AL106-NOI" not in prompt


def test_propose_counts_cost():
    name = "S01_aldine_ss27.xlsx"
    model = Model(FakeClient(mapping_for(name)))
    _, stats = propose(load(name), model)
    assert stats["cost_usd"] == pytest.approx(0.00035)
    assert model.total.calls == 1


def test_cut_off_answer_is_an_error():
    name = "S01_aldine_ss27.xlsx"
    with pytest.raises(ModelError):
        propose(load(name), Model(FakeClient(None, "max_tokens")))


def test_long_prompts_use_the_higher_price():
    assert cost(100_001, 0) > 4 * cost(100_000, 0)


def test_unstated_currency_falls_back_to_the_supplier_record():
    name = "S01_aldine_ss27.xlsx"
    notes = warnings(mapping_for(name), load(name), SUPPLIERS["S01"])
    assert "File does not state currency, using the supplier record: EUR" in notes


def test_currency_that_contradicts_the_supplier_record_is_caught():
    name = "S02_brightwell_ss27.csv"
    problems = check(mapping_for(name, currency="USD"), load(name), SUPPLIERS["S02"])
    assert "File says currency is USD, supplier record says GBP" in problems
