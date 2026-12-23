import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import make_supplier_files as maker

OUT = ROOT / "data" / "new_products"
FILES = {"S02": "S02_brightwell_aw27.csv", "S06": "S06_fjordline_aw27.xlsx", "S10": "S10_juno_aw27.txt"}
STYLES = """
S02|BW20|Wool mix skater skirt|Wool-Blend Skater Skirt|women/Bottoms/Skirts|8-16|60 wool,40 polyester|29|Merlot=Red,Charcoal=Grey
S02|BW21|Cord pinafore dress, short|Short Corduroy Pinafore Dress|women/Dresses/Mini|6-14|100 cotton|34|Cinnamon=Brown,Dark Teal=Green
S02|BW22|Satin shirt|Satin Shirt|women/Tops/Shirts|8-16|100 polyester|22.5|Sapphire=Blue,Pearl=Ivory
S02|BW23|Quilted longline coat|Longline Quilted Coat|women/Outerwear/Coats|8-18|100 polyamide|61|Pewter=Grey,Pine=Green
S02|BW24|Bootcut jean|Bootcut Jeans|women/Bottoms/Jeans|6-16|98 cotton,2 elastane|25|Dark Indigo=Navy,Grey Wash=Grey
S02|BW25|High neck jersey top|High-Neck Jersey Top|women/Tops/T-Shirts|8-16|95 viscose,5 elastane|12|Cocoa=Brown,Leopard=Multi
S06|FJ-10|Roll neck jumper|Roll-Neck Jumper|women/Tops/Knitwear|XS-L|80 wool,20 polyamide|39|Cranberry=Red,Cream=Ivory
S06|FJ-11|Fisherman rib cardigan|Fisherman-Rib Cardigan|men/Tops/Knitwear|S-XXL|100 wool|58|Navy Marl=Navy,Moss=Green
S06|FJ-12|V-neck knitted vest|V-Neck Knitted Vest|men/Tops/Knitwear|S-XL|70 wool,30 acrylic|31|Camel=Brown,Black=Black
S06|FJ-13|Knit mini dress|Knitted Mini Dress|women/Dresses/Mini|XS-L|80 viscose,20 polyamide|42|Lilac=Purple,Graphite=Grey
S06|FJ-14|Cropped cable cardi|Cropped Cable Cardigan|women/Tops/Knitwear|XS-XL|60 cotton,40 acrylic|36|Butter=Yellow,Rust=Orange
S06|FJ-15|Fair isle crew|Fair Isle Crewneck Jumper|men/Tops/Knitwear|M-XXL|100 wool|47|Blue Pattern=Multi,Red Pattern=Multi
S10|JB-M10|fleece jogger, full length|Fleece Joggers|men/Bottoms/Trousers|S-XL|80 cotton,20 polyester|14|navy=Navy,heather grey=Grey
S10|JB-M11|pocket tee|Pocket T-Shirt|men/Tops/T-Shirts|S-XXL|100 cotton|7|forest=Green,bone=Ivory
S10|JB-M12|henley, long sleeve|Long-Sleeve Henley|men/Tops/T-Shirts|S-XL|60 cotton,40 polyester|10.5|maroon=Red,charcoal=Grey
S10|JB-W10|ribbed tank|Ribbed Tank Top|women/Tops/T-Shirts|XS-L|95 cotton,5 elastane|6|black=Black,coral=Orange
S10|JB-W11|tee dress, midi|Midi T-Shirt Dress|women/Dresses/Midi|XS-XL|100 cotton|13|navy stripe=Multi,black=Black
S10|JB-W12|legging, full length|Leggings|women/Bottoms/Trousers|XS-L|90 cotton,10 elastane|8.5|black=Black,espresso=Brown
"""
ALSO_ACCEPT = {"cinnamon": "Orange", "dark teal": "Blue", "pearl": "White", "dark indigo": "Blue", "camel": "Beige",
               "rust": "Brown", "bone": "White Beige", "coral": "Pink", "cranberry": "Pink"}
COLUMNS = ["id", "file", "supplier_id", "supplier_sku", "expected_outcome", "review_reason", "title", "department",
           "category", "subcategory", "supplier_color", "color_family", "size_system", "sizes", "us_sizes", "fibers",
           "wholesale_price", "currency", "retail_price_usd", "country_of_origin", "care", "also_accept_color"]


def key_row(number, p):
    return {
        "id": f"N{number:02d}", "file": FILES[p["supplier"]], "supplier_id": p["supplier"], "supplier_sku": p["sku"],
        "expected_outcome": "draft", "review_reason": "", "title": p["title"], "department": p["department"],
        "category": p["category"], "subcategory": p["subcategory"], "supplier_color": p["color"],
        "color_family": p["family"], "size_system": p["system"], "sizes": " ".join(p["key_sizes"]),
        "us_sizes": " ".join(maker.us_sizes(p["key_sizes"], p["system"])),
        "fibers": "; ".join(f"{n} {f}" for n, f in p["key_fibers"]), "wholesale_price": f"{p['price']:.2f}",
        "currency": p["currency"], "retail_price_usd": maker.retail(p["price"], p["currency"]),
        "country_of_origin": p["origin"], "care": p["care"], "also_accept_color": ALSO_ACCEPT.get(p["color"].lower(), ""),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    maker.STYLES = STYLES
    products = maker.build_products()
    makers = {"S02": maker.brightwell, "S06": maker.fjordline, "S10": maker.juno}
    for supplier, make in makers.items():
        make([p for p in products if p["supplier"] == supplier], OUT / FILES[supplier])
    email = OUT / FILES["S10"]
    email.write_text(email.read_text(encoding="utf-8").replace("ss27", "aw27"), encoding="utf-8")
    with open(OUT / "answer_key.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(key_row(i, p) for i, p in enumerate(products, 1))
    print(f"{len(products)} new products in {len(FILES)} files")


if __name__ == "__main__":
    main()
