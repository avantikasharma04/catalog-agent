import os
import time

import httpx

API_VERSION = "2026-10"


class ShopifyError(Exception):
    pass


class ShopifyClient:
    def __init__(self, domain, client_id, client_secret, http=None):
        self.domain = domain
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = http or httpx.Client(timeout=30)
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
        response = self.http.post(
            f"https://{self.domain}/admin/api/{API_VERSION}/graphql.json",
            headers={"X-Shopify-Access-Token": self.token()},
            json={"query": query, "variables": variables or {}},
        )
        if response.status_code != 200:
            raise ShopifyError(f"GraphQL request failed ({response.status_code}): {response.text[:300]}")
        body = response.json()
        if body.get("errors"):
            raise ShopifyError(f"GraphQL errors: {body['errors']}")
        return body["data"]
