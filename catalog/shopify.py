import html
import os
import re
import time
import unicodedata

import httpx

API_VERSION = "2026-10"
MAX_ATTEMPTS = 6
PRODUCT_SET = """
mutation SaveDraft($identifier: ProductSetIdentifiers, $input: ProductSetInput!) {
  productSet(identifier: $identifier, input: $input, synchronous: true) {
    product { id title status handle createdAt variantsCount { count } }
    userErrors { field message }
  }
}
"""
LIST = """
query Drafts($after: String) {
  products(first: 100, after: $after, query: "status:draft") {
    nodes { id title handle }
    pageInfo { hasNextPage endCursor }
  }
}
"""
SET_STATUS = """
mutation SetStatus($product: ProductUpdateInput!) {
  productUpdate(product: $product) {
    product { id status }
    userErrors { field message }
  }
}
"""


class ShopifyError(Exception):
    pass


class ShopifyClient:
    def __init__(self, domain, client_id, client_secret, http=None, sleep=time.sleep):
        self.domain = domain
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = http or httpx.Client(timeout=30)
        self.sleep = sleep
        self._token = None
        self._expires_at = 0.0

    @classmethod
    def from_env(cls):
        names = ["SHOPIFY_STORE_DOMAIN", "SHOPIFY_CLIENT_ID", "SHOPIFY_CLIENT_SECRET"]
        missing = [n for n in names if not os.environ.get(n, "").strip()]
        if missing:
            raise ShopifyError(f"Missing in .env: {', '.join(missing)}")
        return cls(*(os.environ[n].strip() for n in names))

    def token(self):
        if self._token and time.time() < self._expires_at - 60:
            return self._token
        response = self.http.post(
            f"https://{self.domain}/admin/oauth/access_token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        if response.status_code != 200:
            raise ShopifyError(f"Token request failed ({response.status_code}): {response.text[:300]}")
        body = response.json()
        self._token = body["access_token"]
        self._expires_at = time.time() + body.get("expires_in", 3600)
        return self._token

    def graphql(self, query, variables=None):
        for attempt in range(MAX_ATTEMPTS):
            response = self.http.post(
                f"https://{self.domain}/admin/api/{API_VERSION}/graphql.json",
                headers={"X-Shopify-Access-Token": self.token()},
                json={"query": query, "variables": variables or {}},
            )
            body = response.json() if response.status_code == 200 else {}
            if response.status_code == 429 or throttled(body):
                self.sleep(2 ** attempt)
                continue
            if response.status_code != 200:
                raise ShopifyError(f"GraphQL request failed ({response.status_code}): {response.text[:300]}")
            if body.get("errors"):
                raise ShopifyError(f"GraphQL errors: {body['errors']}")
            return body["data"]
        raise ShopifyError("Shopify kept asking us to slow down")

    def save_draft(self, data, supplier_name, status="DRAFT"):
        handle = product_handle(data)
        result = self.graphql(PRODUCT_SET, {"identifier": {"handle": handle}, "input": product_input(data, supplier_name, status)})
        errors = result["productSet"]["userErrors"]
        if errors:
            raise ShopifyError(f"{handle}: " + "; ".join(e["message"] for e in errors))
        return result["productSet"]["product"]

    def drafts(self):
        found, after = [], None
        while True:
            page = self.graphql(LIST, {"after": after})["products"]
            found += page["nodes"]
            if not page["pageInfo"]["hasNextPage"]:
                return found
            after = page["pageInfo"]["endCursor"]

    def publish(self, shopify_id):
        return self.set_status(shopify_id, "ACTIVE")

    def archive(self, shopify_id):
        return self.set_status(shopify_id, "ARCHIVED")

    def set_status(self, shopify_id, status):
        result = self.graphql(SET_STATUS, {"product": {"id": shopify_id, "status": status}})["productUpdate"]
        if result["userErrors"]:
            raise ShopifyError("; ".join(e["message"] for e in result["userErrors"]))
        return result["product"]


def throttled(body):
    return any((e.get("extensions") or {}).get("code") == "THROTTLED" for e in body.get("errors") or [])


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def product_handle(data):
    return slug(f"{data['supplier_id']} {data['supplier_sku']}")


def product_input(data, supplier_name, status="DRAFT"):
    fibers = ", ".join(f"{f['percent']:g}% {f['fiber']}" for f in data["fibers"])
    facts = {
        "supplier_id": data["supplier_id"],
        "supplier_sku": data["supplier_sku"],
        "supplier_color": data["supplier_color"],
        "color_family": data["color_family"],
        "fibers": fibers,
        "country_of_origin": data["country_of_origin"],
        "care": data["care"],
    }
    lines = [fibers, data["care"], data["country_of_origin"] and f"Made in {data['country_of_origin']}"]
    return {
        "handle": product_handle(data),
        "status": status,
        "title": f"{data['title']} in {data.get('color_name') or data['supplier_color'].title()}",
        "vendor": supplier_name,
        "productType": data["subcategory"],
        "tags": [data["department"], data["category"], data["subcategory"], data["color_family"]],
        "descriptionHtml": "".join(f"<p>{html.escape(line)}</p>" for line in lines if line),
        "metafields": [
            {"namespace": "catalog", "key": key, "type": "single_line_text_field", "value": value}
            for key, value in facts.items() if value
        ],
        "productOptions": [{"name": "Size", "values": [{"name": size} for size in data["us_sizes"]]}],
        "variants": [
            {
                "optionValues": [{"optionName": "Size", "name": size}],
                "price": f"{data['retail_price_usd']:.2f}",
                "sku": f"{data['supplier_id']}-{data['supplier_sku']}-{size}",
            }
            for size in data["us_sizes"]
        ],
    }
