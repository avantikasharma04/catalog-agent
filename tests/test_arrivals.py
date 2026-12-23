from catalog.extract import skipped_lines
from catalog.pipeline import assemble
from catalog.shopify import ShopifyClient
from scripts.tidy_store import abandoned
from tests.test_shopify import FakeHttp

EMAIL = """SS27 list, all sizes S to L
- JB-M1-WHI / heavy tee / white
- JB-M1-BLA / heavy tee / black
LX204 Satin slip dress in sand"""


def record(sku):
    return {"supplier_sku": sku}


def test_a_product_the_model_skipped_is_noticed():
    lines = skipped_lines(EMAIL, [record("JB-M1-WHI"), record("LX204-SAN")])
    assert [r["supplier_sku"] for r in lines] == ["JB-M1-BLA"]
    assert lines[0]["skipped"] == "- JB-M1-BLA / heavy tee / black"


def test_season_codes_are_not_products():
    assert skipped_lines(EMAIL, [record("JB-M1-WHI"), record("JB-M1-BLA"), record("LX204-SAN")]) == []


def test_a_skipped_product_goes_to_a_person():
    lines = skipped_lines(EMAIL, [record("JB-M1-WHI")])
    supplier = {"name": "Juno", "size_system": "letter", "currency": "USD", "departments": ["men"]}
    result = assemble(lines, {}, "", "", "S10", supplier)[0]
    assert result["problems"][0]["code"] == "not_extracted"


def test_only_our_own_forgotten_drafts_are_abandoned():
    drafts = [{"handle": "s05-lx204-sag"}, {"handle": "s05-lx204-san"}, {"handle": "gift-card"}]
    assert abandoned(drafts, [("S05", "LX204-SAN")]) == [{"handle": "s05-lx204-sag"}]


def test_every_page_of_drafts_is_read():
    def page(node, more):
        return {"data": {"products": {"nodes": [node], "pageInfo": {"hasNextPage": more, "endCursor": "c"}}}}
    shop = ShopifyClient("shop.example", "id", "secret", FakeHttp(page({"id": 1}, True), page({"id": 2}, False)))
    assert shop.drafts() == [{"id": 1}, {"id": 2}]
