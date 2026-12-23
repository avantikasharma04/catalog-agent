import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.shopify import ShopifyClient, ShopifyError, product_handle


def abandoned(drafts, skus):
    ours = {product_handle({"supplier_id": supplier, "supplier_sku": sku}) for supplier, sku in skus}
    suppliers = {f"{supplier.lower()}-" for supplier, _ in skus}
    return [d for d in drafts if d["handle"] not in ours and any(d["handle"].startswith(s) for s in suppliers)]


def main():
    load_dotenv(ROOT / ".env")
    try:
        with db.connect() as conn:
            skus = db.known_skus(conn)
        shop = ShopifyClient.from_env()
        old = abandoned(shop.drafts(), skus)
        if not old:
            return print("No abandoned drafts.")
        print("These drafts are in Shopify, but the catalog no longer stands behind them:")
        for draft in old:
            print(f"  {draft['handle']:20} {draft['title']}")
        if input("Archive them? They can be restored in Shopify. y or n: ").strip().lower() != "y":
            return print("Nothing changed.")
        for draft in old:
            shop.archive(draft["id"])
        print(f"Archived {len(old)}.")
    except (db.DatabaseError, ShopifyError, httpx.HTTPError) as error:
        sys.exit(f"FAILED: {error}")


if __name__ == "__main__":
    main()
