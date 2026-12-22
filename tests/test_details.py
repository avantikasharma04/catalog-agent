import pytest

from catalog.details import clean, fill, missing
from catalog.shopify import product_input
from tests.test_shopify import DRESS


def test_a_product_waits_until_every_required_detail_is_there():
    assert missing(DRESS) == ["care"]
    data, changed = fill(DRESS, {"care": "Machine wash cold"})
    assert missing(data) == []
    assert changed == {"care": "Machine wash cold"}


def test_an_answer_never_replaces_what_the_supplier_already_said():
    data, _ = fill(DRESS, {"country_of_origin": "Italy", "care": "Dry clean"})
    assert data["country_of_origin"] == "Portugal"


@pytest.mark.parametrize("text", ["See label", "please check the label", "refer to care label", "  "])
def test_see_label_is_not_an_answer(text):
    assert clean("care", text) == ""


def test_made_in_is_removed_from_the_country():
    assert clean("country_of_origin", "Made in Turkey") == "Turkey"


def test_a_live_product_can_stay_active_when_a_detail_is_added():
    assert product_input(DRESS, "Aldine", "ACTIVE")["status"] == "ACTIVE"
