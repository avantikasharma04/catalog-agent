import json
import os
import secrets
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db, review, rules
from catalog.shopify import ShopifyClient, ShopifyError

load_dotenv(ROOT / ".env")
SUPPLIERS = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
PAGE = Path(__file__).with_name("index.html")
login = HTTPBasic()
shops = []


def person(credentials: HTTPBasicCredentials = Depends(login)):
    password = os.environ.get("APP_PASSWORD", "")
    if not password:
        raise HTTPException(503, "APP_PASSWORD is not set")
    if not secrets.compare_digest(credentials.password.encode(), password.encode()):
        raise HTTPException(401, "Wrong password", {"WWW-Authenticate": "Basic"})
    return credentials.username or "reviewer"


def shop():
    if not shops:
        shops.append(ShopifyClient.from_env())
    return shops[0]


app = FastAPI(title="Linea catalog review", docs_url=None, redoc_url=None, openapi_url=None)


class Form(BaseModel):
    supplier_sku: str
    title: str
    path: str
    supplier_color: str
    color_name: str
    color_family: str
    sizes: str
    fibers: str
    wholesale_price: str
    country_of_origin: str
    care: str


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page(user: str = Depends(person)):
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/state")
def state(user: str = Depends(person)):
    with db.connect() as conn:
        items = [{
            "id": r["id"], "supplier": r["supplier_name"], "file": r["filename"],
            "broken": r["raw"].get("broken", ""), "currency": SUPPLIERS[r["supplier_id"]]["currency"],
            "problems": [p["message"] for p in r["problems"]], "suggestions": r["suggestions"],
            "form": review.form_values(r["raw"], r["data"]),
        } for r in db.open_review_items(conn)]
        drafts = [{
            "id": r["id"], "supplier": r["supplier_name"], "sku": r["supplier_sku"], "title": r["data"]["title"],
            "color": r["data"].get("color_name") or r["data"]["supplier_color"], "family": r["data"]["color_family"],
            "path": f"{r['data']['department']} > {r['data']['category']} > {r['data']['subcategory']}",
            "sizes": r["data"]["us_sizes"], "price": r["data"]["retail_price_usd"],
        } for r in db.drafted_products(conn)]
        return {"counts": db.counts(conn), "items": items, "drafts": drafts,
                "paths": rules.PATHS, "colors": rules.COLORS}


@app.post("/api/review/{item_id}/approve")
def approve(item_id: int, form: Form, user: str = Depends(person)):
    with db.connect() as conn:
        item = db.lock_review_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Already handled by someone else")
        supplier_id = item["supplier_id"]
        supplier = SUPPLIERS[supplier_id]
        data, problems = review.resolve(form.model_dump(), supplier_id, supplier)
        if not problems and db.find_product(conn, supplier_id, data["supplier_sku"]):
            problems["supplier_sku"] = "Another product already uses this SKU"
        if problems:
            return {"ok": False, "problems": problems}
        try:
            draft = shop().save_draft(data, supplier["name"])
        except (ShopifyError, httpx.HTTPError) as error:
            raise HTTPException(502, f"Shopify refused it: {error}")
        db.save_product(conn, supplier_id, data["supplier_sku"], item["file_id"], data)
        saved = db.find_product(conn, supplier_id, data["supplier_sku"])
        db.mark_drafted(conn, saved["id"], draft["id"])
        db.close_review_item(conn, item_id, "resolved")
        before = review.form_values(item["raw"], item["data"])
        changed = {k: [before[k], v] for k, v in form.model_dump().items() if before[k] != v}
        db.save_trace(conn, "review", {"by": user, "item": item_id, "changed": changed},
                      file_id=item["file_id"], supplier_sku=data["supplier_sku"])
        return {"ok": True, "price": data["retail_price_usd"]}


@app.post("/api/review/{item_id}/reject")
def reject(item_id: int, user: str = Depends(person)):
    with db.connect() as conn:
        item = db.lock_review_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Already handled by someone else")
        db.close_review_item(conn, item_id, "rejected")
        db.save_trace(conn, "review", {"by": user, "item": item_id, "rejected": True},
                      file_id=item["file_id"], supplier_sku=item["supplier_sku"])
        return {"ok": True}


@app.post("/api/drafts/{product_id}/publish")
def publish(product_id: int, user: str = Depends(person)):
    with db.connect() as conn:
        product = db.lock_product(conn, product_id)
        if not product or product["status"] != "drafted":
            raise HTTPException(404, "Not waiting for approval")
        try:
            shop().publish(product["shopify_id"])
        except (ShopifyError, httpx.HTTPError) as error:
            raise HTTPException(502, f"Shopify refused it: {error}")
        db.mark_published(conn, product_id)
        db.save_trace(conn, "publish", {"by": user}, file_id=product["file_id"], supplier_sku=product["supplier_sku"])
        return {"ok": True}
