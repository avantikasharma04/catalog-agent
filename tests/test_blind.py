from scripts.blind import judge

ANSWERS = [
    {"file": "a.csv", "supplier_sku": "1", "what_i_changed": "price gone", "should_go_to_review": "yes"},
    {"file": "a.csv", "supplier_sku": "2", "what_i_changed": "silly fiber", "should_go_to_review": "yes"},
    {"file": "a.csv", "supplier_sku": "3", "what_i_changed": "new color", "should_go_to_review": "no"},
    {"file": "b.csv", "supplier_sku": "9", "what_i_changed": "renamed column", "should_go_to_review": "yes"},
]


def item(sku, *messages):
    return {"raw": {"supplier_sku": sku}, "problems": [{"message": m} for m in messages]}


def test_blind_scoring():
    results = {"a.csv": [item("1", "No price"), item("2"), item("3"), item("4", "why"), item("5"), item("6", "old")],
               "b.csv": None}
    verdict = judge(results, ANSWERS, {("a.csv", "6")})
    assert (verdict["caught"], verdict["wanted"]) == (2, 3)
    assert verdict["false_alarms"] == ["4"]
    assert verdict["untouched"] == 2
    assert "MISSED" in verdict["lines"][1]
