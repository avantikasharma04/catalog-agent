import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db
from catalog.shopify import ShopifyClient, ShopifyError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    created = updated = failed = 0
    started = datetime.now(timezone.utc) - timedelta(seconds=30)
    try:
        shop = ShopifyClient.from_env()
        with db.connect() as conn:
            statuses = ["ready", "drafted"] if args.again else ["ready"]
            rows = db.products_to_push(conn, statuses, args.limit)
            print(f"{len(rows)} products to send as drafts")
            for row in rows:
                try:
                    draft = shop.save_draft(row["data"], row["supplier_name"])
                except (ShopifyError, httpx.HTTPError) as error:
                    failed += 1
                    print(f"  FAILED {row['supplier_sku']}: {error}", flush=True)
                    if failed == 3 and not created + updated:
                        sys.exit("Stopping: the first three all failed")
                    continue
                same = datetime.fromisoformat(draft["createdAt"]) < started
                updated, created = updated + same, created + (not same)
                db.mark_drafted(conn, row["id"], draft["id"])
                conn.commit()
                word = "updated" if same else "created"
                print(f"  {word} {draft['status']:6} {draft['variantsCount']['count']} sizes  {draft['title']}", flush=True)
    except (db.DatabaseError, ShopifyError) as error:
        sys.exit(f"FAILED: {error}")
    print(f"Created {created}, updated {updated}, failed {failed}")


if __name__ == "__main__":
    main()
