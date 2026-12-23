import json
import os
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog import db, details, review, rules
from catalog.shopify import ShopifyClient, ShopifyError

load_dotenv(ROOT / ".env")
SUPPLIERS = json.loads((ROOT / "data" / "suppliers.json").read_text(encoding="utf-8"))
PAGE = Path(__file__).with_name("index.html")
login = HTTPBasic()
shops = []
pools = []


def person(credentials: HTTPBasicCredentials = Depends(login)):
    password = os.environ.get("APP_PASSWORD", "")
    if not password:
        raise HTTPException(503, "APP_PASSWORD is not set")
    if not secrets.compare_digest(credentials.password.encode(), password.encode()):
        raise HTTPException(401, "Wrong password", {"WWW-Authenticate": "Basic"})
    return credentials.username or "reviewer"


async def visitor(request: Request):
    if os.environ.get("PUBLIC_VIEW") == "1":
        return "visitor"
    return person(await login(request))


def shop():
    if not shops:
        shops.append(ShopifyClient.from_env())
    return shops[0]


def database():
    if not pools:
        pools.append(db.open_pool())
    return pools[0].connection()


def store_row(product, supplier_name):
    data = product["data"]
    return {
        "id": product["id"], "supplier": supplier_name, "sku": product["supplier_sku"], "title": data["title"],
        "color": data.get("color_name") or data["supplier_color"], "family": data["color_family"],
        "path": f"{data['department']} > {data['category']} > {data['subcategory']}",
        "sizes": data["us_sizes"], "price": data["retail_price_usd"],
        "missing": details.missing(data), "published": product["status"] == "published",
    }


@asynccontextmanager
async def lifespan(app):
    yield
    while pools:
        pools.pop().close()


app = FastAPI(title="Linea catalog review", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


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
    price_confirmed: bool = False


class Answers(BaseModel):
    ids: list[int]
    country_of_origin: str = ""
    care: str = ""


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page(user: str = Depends(visitor)):
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/state")
def state(user: str = Depends(visitor)):
    with database() as conn:
        items = [{
            "id": r["id"], "supplier": r["supplier_name"], "file": r["filename"],
            "broken": r["raw"].get("broken") or r["raw"].get("skipped", ""), "currency": SUPPLIERS[r["supplier_id"]]["currency"],
            "problems": [p["message"] for p in r["problems"]], "suggestions": r["suggestions"],
            "form": (form := review.form_values(r["raw"], r["data"])),
            "confirm_price": review.price_needs_confirming(form, form, r["problems"]),
        } for r in db.open_review_items(conn)]
        products = [store_row(r, r["supplier_name"]) for r in db.products_in_store(conn)]
        return {"items": items, "products": products,
                "public": user == "visitor", "paths": rules.PATHS, "colors": rules.COLORS}


@app.post("/api/review/{item_id}/approve")
def approve(item_id: int, form: Form, user: str = Depends(person)):
    with database() as conn:
        item = db.lock_review_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Already handled by someone else")
        supplier_id = item["supplier_id"]
        supplier = SUPPLIERS[supplier_id]
        values = form.model_dump(exclude={"price_confirmed"})
        before = review.form_values(item["raw"], item["data"])
        data, problems = review.resolve(values, supplier_id, supplier)
        needs_confirming = review.price_needs_confirming(values, before, item["problems"])
        if needs_confirming and not form.price_confirmed:
            problems.setdefault("wholesale_price", "Tick the box once the supplier has confirmed this price")
        existing = db.find_product(conn, supplier_id, data["supplier_sku"])
        is_update = existing and existing["file_id"] != item["file_id"] and data["supplier_sku"] == item["supplier_sku"]
        if not problems and existing and not is_update:
            problems["supplier_sku"] = "Another product already uses this SKU"
        if problems:
            return {"ok": False, "problems": problems}
        try:
            draft = shop().save_draft(data, supplier["name"])
        except (ShopifyError, httpx.HTTPError) as error:
            raise HTTPException(502, f"Shopify refused it: {error}")
        db.save_product(conn, supplier_id, data["supplier_sku"], item["file_id"], data, item["raw"])
        saved = db.find_product(conn, supplier_id, data["supplier_sku"])
        db.mark_drafted(conn, saved["id"], draft["id"])
        db.close_review_item(conn, item_id, "resolved")
        changed = {k: [before[k], v] for k, v in values.items() if before[k] != v}
        detail = {"by": user, "item": item_id, "changed": changed}
        if needs_confirming:
            detail["price_confirmed"] = True
        db.save_trace(conn, "review", detail,
                      file_id=item["file_id"], supplier_sku=data["supplier_sku"])
        return {"ok": True, "product": store_row(saved, supplier["name"])}


@app.post("/api/review/{item_id}/reject")
def reject(item_id: int, user: str = Depends(person)):
    with database() as conn:
        item = db.lock_review_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Already handled by someone else")
        db.close_review_item(conn, item_id, "rejected")
        db.save_trace(conn, "review", {"by": user, "item": item_id, "rejected": True},
                      file_id=item["file_id"], supplier_sku=item["supplier_sku"])
        return {"ok": True}


@app.post("/api/drafts/{product_id}/publish")
def publish(product_id: int, user: str = Depends(person)):
    with database() as conn:
        product = db.lock_product(conn, product_id)
        if not product or product["status"] != "drafted":
            raise HTTPException(404, "Not waiting for approval")
        if db.is_held(conn, product["supplier_id"], product["supplier_sku"]):
            raise HTTPException(409, "A newer file has a problem with this product. Settle it under Needs a fix first")
        if details.missing(product["data"]):
            raise HTTPException(409, "Waiting for the supplier to send the missing details")
        try:
            shop().publish(product["shopify_id"])
        except (ShopifyError, httpx.HTTPError) as error:
            raise HTTPException(502, f"Shopify refused it: {error}")
        db.mark_published(conn, product_id)
        db.save_trace(conn, "publish", {"by": user}, file_id=product["file_id"], supplier_sku=product["supplier_sku"])
        return {"ok": True}


@app.post("/api/products/details")
def add_details(answers: Answers, user: str = Depends(person)):
    rows = []
    with database() as conn:
        for product_id in answers.ids:
            product = db.lock_product(conn, product_id)
            if not product or product["status"] not in ("drafted", "published"):
                raise HTTPException(404, "One of these products is no longer in the store")
            data, changed = details.fill(product["data"], answers.model_dump(exclude={"ids"}))
            if not changed:
                raise HTTPException(422, "Write the detail itself. \"See label\" does not count.")
            status = "ACTIVE" if product["status"] == "published" else "DRAFT"
            try:
                shop().save_draft(data, product["supplier_name"], status)
            except (ShopifyError, httpx.HTTPError) as error:
                raise HTTPException(502, f"Shopify refused it: {error}")
            db.update_product_data(conn, product_id, data)
            db.save_trace(conn, "details", {"by": user, "added": changed},
                          file_id=product["file_id"], supplier_sku=product["supplier_sku"])
            rows.append(store_row({**product, "data": data}, product["supplier_name"]))
    return {"ok": True, "products": rows}
