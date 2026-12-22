import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog.shopify import ShopifyClient, ShopifyError

QUERY = """
{
  shop { name currencyCode }
  currentAppInstallation { accessScopes { handle } }
  products(first: 5) { nodes { title status } }
}
"""


def main():
    load_dotenv(ROOT / ".env")
    try:
        data = ShopifyClient.from_env().graphql(QUERY)
    except ShopifyError as error:
        sys.exit(f"FAILED: {error}")
    scopes = sorted(s["handle"] for s in data["currentAppInstallation"]["accessScopes"])
    print("Store:   ", data["shop"]["name"])
    print("Currency:", data["shop"]["currencyCode"])
    print("Scopes:  ", ", ".join(scopes))
    print("Products:", len(data["products"]["nodes"]))


if __name__ == "__main__":
    main()
