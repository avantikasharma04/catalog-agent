from types import SimpleNamespace

import pytest

from catalog.shopify import ShopifyClient, ShopifyError, product_handle, product_input

DRESS = {
    "supplier_id": "S01", "supplier_sku": "AL101-MID", "title": "Linen Blend Midi Dress", "department": "women",
    "category": "Dresses", "subcategory": "Midi", "supplier_color": "Midnight", "color_name": "Midnight", "color_family": "Navy",
    "size_system": "EU", "sizes": ["36", "38"], "us_sizes": ["4", "6"],
    "fibers": [{"fiber": "linen", "percent": 55.0}, {"fiber": "viscose", "percent": 45.0}],
    "wholesale_price": 42.0, "currency": "EUR", "retail_price_usd": 98.0, "country_of_origin": "Portugal", "care": None,
}


class FakeHttp:
    def __init__(self, *bodies):
        self.bodies = list(bodies)
        self.sent = []

    def post(self, url, **request):
        if url.endswith("access_token"):
            return SimpleNamespace(status_code=200, json=lambda: {"access_token": "t", "expires_in": 86399})
        self.sent.append(request["json"])
        body = self.bodies.pop(0)
        return SimpleNamespace(status_code=200, json=lambda: body, text="")


def client(*bodies):
    waits = []
    http = FakeHttp(*bodies)
    return ShopifyClient("shop.example", "id", "secret", http, waits.append), http, waits


def answer(errors=()):
    return {"data": {"productSet": {"product": {"id": "gid://1"}, "userErrors": list(errors)}}}


def test_products_are_always_sent_as_drafts():
    assert product_input(DRESS, "Aldine")["status"] == "DRAFT"


def test_each_size_is_a_variant_with_the_retail_price():
    variants = product_input(DRESS, "Aldine")["variants"]
    assert [(v["sku"], v["price"]) for v in variants] == [("S01-AL101-MID-4", "98.00"), ("S01-AL101-MID-6", "98.00")]


def test_missing_care_is_left_out():
    assert "care" not in [m["key"] for m in product_input(DRESS, "Aldine")["metafields"]]


def test_supplier_text_is_escaped():
    assert "&lt;script&gt;" in product_input({**DRESS, "care": "<script>"}, "Aldine")["descriptionHtml"]


def test_same_product_always_gets_the_same_handle():
    assert product_handle(DRESS) == "s01-al101-mid"
    assert product_handle({"supplier_id": "S07", "supplier_sku": "G-1004-GRÜ"}) == "s07-g-1004-gru"


def test_handle_is_the_lookup_key():
    shop, http, _ = client(answer())
    shop.save_draft(DRESS, "Aldine")
    assert http.sent[0]["variables"]["identifier"] == {"handle": "s01-al101-mid"}


def test_rate_limit_waits_and_retries():
    shop, http, waits = client({"errors": [{"message": "x", "extensions": {"code": "THROTTLED"}}]}, answer())
    assert shop.save_draft(DRESS, "Aldine")["id"] == "gid://1"
    assert waits == [1]


def test_refused_product_is_an_error():
    shop, _, _ = client(answer([{"field": ["title"], "message": "Title is bad"}]))
    with pytest.raises(ShopifyError, match="Title is bad"):
        shop.save_draft(DRESS, "Aldine")
