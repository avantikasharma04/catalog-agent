import csv
import json
import math
from pathlib import Path

from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "data" / "rules"
OUT = ROOT / "data" / "suppliers"
SIZES = json.loads((RULES / "sizes.json").read_text())
PRICING = json.loads((RULES / "pricing.json").read_text())

SUPPLIERS = {
    "S01": ("Aldine Atelier", "EU", "EUR", "Portugal"),
    "S02": ("Brightwell London", "UK", "GBP", ""),
    "S03": ("Casa Moretti", "IT", "EUR", "Italy"),
    "S04": ("Denholm Denim", "waist", "USD", "Mexico"),
    "S05": ("Esme & Co", "letter", "GBP", ""),
    "S06": ("Fjordline Knit", "letter", "EUR", "Lithuania"),
    "S07": ("Garrick Hemden", "letter", "EUR", ""),
    "S08": ("Hana Studio", "EU", "EUR", "Turkey"),
    "S09": ("Ilex Outerwear", "letter", "GBP", ""),
    "S10": ("Juno Basics", "letter", "USD", "India"),
}

STYLES = """
S01|AL101|Linen blend midi dress|Linen Blend Midi Dress|women/Dresses/Midi|36-44|55 linen,45 viscose|42|Midnight=Navy,Sand=Beige,Poppy=Red
S01|AL102|Pleated maxi dress|Pleated Maxi Dress|women/Dresses/Maxi|34-42|100 polyester|48|Ink=Navy,Sage=Green,Blush=Pink
S01|AL103|Wide leg trouser|Wide-Leg Trousers|women/Bottoms/Trousers|36-46|70 viscose,30 linen|36.5|Onyx=Black,Ecru=Ivory,Tobacco=Brown
S01|AL104|Poplin shirt oversized|Oversized Poplin Shirt|women/Tops/Shirts|34-44|100 cotton|24|Optic=White,Sky=Blue,Lemon=Yellow
S01|AL105|Bias cut skirt|Bias-Cut Skirt|women/Bottoms/Skirts|36-42|100 viscose|29|Champagne=Beige,Bottle=Green,Petrol=Blue
S01|AL106|Boxy cropped jacket|Boxy Cropped Jacket|women/Outerwear/Jackets|36-44|60 cotton,40 linen|58|Chalk=White,Khaki=Olive,Noir=Black
S02|BW10|Tea dress - midi, floral|Floral Midi Tea Dress|women/Dresses/Midi|8-16|100 viscose|27.5|Garden Print=Multi,Meadow Print=Multi,Dusk Print=Multi
S02|BW11|Puff slv blouse|Puff-Sleeve Blouse|women/Tops/Blouses|6-16|100 cotton|18|Ivory=Ivory,Rose=Pink,Cobalt=Blue
S02|BW12|HW straight jean|High-Waisted Straight Jeans|women/Bottoms/Jeans|8-18|99 cotton,1 elastane|23|Mid Wash=Blue,Washed Black=Black,Rinse=Navy
S02|BW13|Mini shift dress|Mini Shift Dress|women/Dresses/Mini|6-14|63 polyester,33 viscose,4 elastane|25|Raven=Black,Fuchsia=Pink,Emerald=Green
S02|BW14|Tailored short|Tailored Shorts|women/Bottoms/Shorts|8-16|55 linen,45 cotton|16.5|Stone=Beige,Navy=Navy,Tangerine=Orange
S02|BW15|Longline trench|Longline Trench Coat|women/Outerwear/Coats|8-16|65 polyester,35 cotton|52|Camel=Brown,Black=Black,Moss=Green
S03|CM-A1|Camicia seta|Silk Shirt|women/Tops/Shirts|38-46|100 silk|64|Panna=Ivory,Nero=Black,Cipria=Pink
S03|CM-A2|Abito lungo crepe|Crepe Maxi Dress|women/Dresses/Maxi|38-48|96 polyester,4 elastane|71|Nero=Black,Bordeaux=Red,Smeraldo=Green
S03|CM-A3|Pantalone sigaretta|Cigarette Trousers|women/Bottoms/Trousers|38-48|64 viscose,32 polyamide,4 elastane|46|Blu Notte=Navy,Grigio=Grey,Cammello=Brown
S03|CM-A4|Gonna midi plissé|Pleated Midi Skirt|women/Bottoms/Skirts|38-46|100 polyester|41|Oro=Yellow,Nero=Black,Malva=Purple
S03|CM-A5|Cappotto doppiopetto|Double-Breasted Coat|women/Outerwear/Coats|38-48|80 wool,20 polyamide|118|Cammello=Brown,Antracite=Grey,Rosso=Red
S03|CM-A6|Maglia cashmere girocollo|Cashmere Crewneck Jumper|women/Tops/Knitwear|38-46|100 cashmere|89|Avena=Beige,Azzurro=Blue,Grigio=Grey
S04|DH501|Slim taper 5pkt|Slim Tapered Jeans|men/Bottoms/Jeans|28-36|98 cotton,2 elastane|31|Indigo=Navy,Jet=Black,Stonewash=Blue
S04|DH502|Relaxed straight 5pkt|Relaxed Straight Jeans|men/Bottoms/Jeans|30-40|100 cotton|33|Raw=Navy,Bleach=Blue,Ash=Grey
S04|DH503|Carpenter pant|Carpenter Trousers|men/Bottoms/Trousers|29-38|100 cotton|35|Duck=Brown,Fatigue=Olive,Bone=Ivory
S04|DH504|Chino, garment dyed|Garment-Dyed Chinos|men/Bottoms/Trousers|28-38|97 cotton,3 elastane|28|Dune=Beige,Marine=Navy,Rust=Orange
S04|DH505|Jean short 9in|Denim Shorts|men/Bottoms/Shorts|28-36|100 cotton|22|Light Wash=Blue,Black=Black,Ecru=Ivory
S04|DH506|Cord trouser|Corduroy Trousers|men/Bottoms/Trousers|30-38|100 cotton|34|Tan=Brown,Forest=Green,Wine=Red
S05|LX204|Satin slip dress, midi|Satin Midi Slip Dress|women/Dresses/Midi|XS-L|100 viscose|31|sand=Beige,black=Black,moss=Green
S05|LX210|Crepe wide trousers|Wide-Leg Crepe Trousers|women/Bottoms/Trousers|XS-XL|95 polyester,5 elastane|26|navy=Navy,cream=Ivory,taupe=Beige
S05|LX215|Ribbed vest top|Ribbed Vest Top|women/Tops/T-Shirts|XS-L|95 cotton,5 elastane|9.5|white=White,black=Black,cocoa=Brown
S05|LX221|Denim mini skirt|Denim Mini Skirt|women/Bottoms/Skirts|XS-L|100 cotton|19|blue wash=Blue,grey wash=Grey,ecru=Ivory
S05|LX230|Wrap blouse|Wrap Blouse|women/Tops/Blouses|S-XL|100 lyocell|24|lilac=Purple,olive=Olive,ivory=Ivory
S05|LX238|Quilted jacket|Quilted Jacket|women/Outerwear/Jackets|S-L|100 polyamide|44|black=Black,sage=Green,butter=Yellow
S06|FJ-01|Chunky cable crew|Chunky Cable Crewneck Jumper|women/Tops/Knitwear|XS-L|70 wool,30 acrylic|37|Oat=Beige,Moss=Green,Glacier=Blue
S06|FJ-02|Fine merino polo|Fine Merino Polo Jumper|men/Tops/Knitwear|S-XL|100 wool|41|Coal=Black,Fjord=Navy,Rye=Brown
S06|FJ-03|Mohair-feel cardigan|Brushed Cardigan|women/Tops/Knitwear|XS-XL|48 acrylic,32 polyamide,20 wool|34|Petal=Pink,Mauve=Purple,Snow=White
S06|FJ-04|Half zip rib|Ribbed Half-Zip Jumper|men/Tops/Knitwear|M-XXL|50 cotton,50 acrylic|29|Slate=Grey,Pine=Green,Ember=Red
S06|FJ-05|Knit midi dress|Knitted Midi Dress|women/Dresses/Midi|XS-L|80 viscose,20 polyamide|45|Charcoal=Grey,Oat=Beige,Berry=Purple
S06|FJ-06|Shawl collar cardi|Shawl-Collar Cardigan|men/Tops/Knitwear|S-XXL|60 wool,40 cotton|52|Bark=Brown,Ink=Navy,Stone=Beige
S07|G-1001|Popeline-Hemd slim|Slim-Fit Poplin Shirt|men/Tops/Shirts|S-XXL|97 cotton,3 elastane|18.5|Weiss=White,Hellblau=Blue,Schwarz=Black
S07|G-1002|Oxford-Hemd button-down|Button-Down Oxford Shirt|men/Tops/Shirts|S-XXL|100 cotton|21|Weiss=White,Rosa=Pink,Dunkelblau=Navy
S07|G-1003|Leinenhemd Kurzarm|Short-Sleeve Linen Shirt|men/Tops/Shirts|M-XXL|100 linen|24.9|Sand=Beige,Olivgrün=Olive,Terrakotta=Orange
S07|G-1004|Flanellhemd kariert|Checked Flannel Shirt|men/Tops/Shirts|S-XL|100 cotton|23|Rot kariert=Multi,Grün kariert=Multi,Blau kariert=Multi
S07|G-1005|Jersey-Shirt Rundhals|Crewneck Jersey T-Shirt|men/Tops/T-Shirts|S-XXL|100 cotton|8.9|Weiss=White,Grau=Grey,Schwarz=Black
S07|G-1006|Overshirt Twill|Twill Overshirt|men/Outerwear/Jackets|S-XL|100 cotton|34.5|Khaki=Olive,Dunkelblau=Navy,Braun=Brown
S08|HS2201|Tiered cotton maxi dress|Tiered Cotton Maxi Dress|women/Dresses/Maxi|36-44|100 cotton|39|Lagoon=Blue,Saffron=Yellow,Milk=Ivory
S08|HS2202|Linen shirt dress, short|Mini Linen Shirt Dress|women/Dresses/Mini|34-42|100 linen|35|Clay=Brown,Teal=Green,White=White
S08|HS2203|Balloon slv top|Balloon-Sleeve Blouse|women/Tops/Blouses|36-44|80 cotton,20 polyamide|22|Peony=Pink,Midnight=Navy,Pistachio=Green
S08|HS2204|Paperbag short|Paperbag-Waist Shorts|women/Bottoms/Shorts|34-42|52 linen,48 viscose|19.5|Terracotta=Orange,Sand=Beige,Black=Black
S08|HS2205|Straight jean, ankle|Straight Ankle Jeans|women/Bottoms/Jeans|34-44|99 cotton,1 elastane|27|Vintage Blue=Blue,Off White=Ivory,Coal=Black
S08|HS2206|Kimono jacket|Kimono Jacket|women/Outerwear/Jackets|36-42|100 viscose|43|Koi Print=Multi,Jade=Green,Plum=Purple
S09|IX-J1|M's waxed field jkt|Waxed Field Jacket|men/Outerwear/Jackets|S-XXL|100 cotton|68|Olive=Olive,Peat=Brown,Navy=Navy
S09|IX-J2|W's bomber|Bomber Jacket|women/Outerwear/Jackets|XS-L|100 polyamide|46|Black=Black,Dusty Pink=Pink,Fern=Green
S09|IX-J3|M's light puffer|Lightweight Puffer Jacket|men/Outerwear/Jackets|S-XL|100 polyester|54|Graphite=Grey,Royal=Blue,Flame=Orange
S09|IX-C1|W's wool wrap coat|Wool Wrap Coat|women/Outerwear/Coats|XS-XL|70 wool,30 polyester|92|Oatmeal=Beige,Claret=Red,Black=Black
S09|IX-C2|M's car coat|Car Coat|men/Outerwear/Coats|S-XXL|60 wool,40 polyester|88|Charcoal=Grey,Camel=Brown,Midnight=Navy
S09|IX-C3|W's parka|Hooded Parka|women/Outerwear/Coats|XS-XL|65 polyester,35 cotton|74|Army=Olive,Stone=Beige,Ink=Navy
S10|JB-M1|heavy tee|Heavyweight T-Shirt|men/Tops/T-Shirts|S-XXL|100 cotton|7.5|white=White,black=Black,heather grey=Grey
S10|JB-M2|long sleeve waffle|Long-Sleeve Waffle T-Shirt|men/Tops/T-Shirts|S-XL|60 cotton,40 polyester|10|oatmeal=Beige,navy=Navy,brick=Red
S10|JB-M3|jogger short|Jersey Jogger Shorts|men/Bottoms/Shorts|S-XL|80 cotton,20 polyester|11|black=Black,army=Olive,ash=Grey
S10|JB-W1|baby tee|Fitted T-Shirt|women/Tops/T-Shirts|XS-L|95 cotton,5 elastane|6.5|white=White,bubblegum=Pink,sky=Blue
S10|JB-W2|boxy tee|Boxy T-Shirt|women/Tops/T-Shirts|XS-XL|100 cotton|7.25|black=Black,butter=Yellow,lavender=Purple
S10|JB-W3|tank mini dress|Mini Tank Dress|women/Dresses/Mini|XS-L|95 cotton,5 elastane|12.5|black=Black,cherry=Red,sage=Green
S01N|AL201|Tie waist midi dress|Tie-Waist Midi Dress|women/Dresses/Midi|36-44|100 lyocell|44|Fig=Purple,Midnight=Navy
S01N|AL202|Tapered trouser|Tapered Trousers|women/Bottoms/Trousers|34-44|63 polyester,32 viscose,5 elastane|38|Onyx=Black,Sand=Beige
S01N|AL203|Collarless coat|Collarless Coat|women/Outerwear/Coats|36-44|75 wool,25 polyamide|96|Camel=Brown,Chalk=White
S01N|AL204|Ribbed knit top|Ribbed Knit Top|women/Tops/Knitwear|34-42|80 viscose,20 polyamide|26|Poppy=Red,Ink=Navy
S07N|G-2001|Popeline-Hemd regular|Regular-Fit Poplin Shirt|men/Tops/Shirts|S-XXL|100 cotton|19.5|Weiss=White,Hellblau=Blue
S07N|G-2002|Cordhemd|Corduroy Shirt|men/Tops/Shirts|S-XL|100 cotton|27|Braun=Brown,Dunkelgrün=Green
S07N|G-2003|Polo Piqué|Piqué Polo Shirt|men/Tops/T-Shirts|S-XXL|100 cotton|16.9|Dunkelblau=Navy,Weiss=White
S07N|G-2004|Chino-Short|Chino Shorts|men/Bottoms/Shorts|S-XL|98 cotton,2 elastane|22|Sand=Beige,Schwarz=Black
S05N|LX204|Satin slip dress, midi|Satin Midi Slip Dress|women/Dresses/Midi|XS-XL|100 viscose|31|sage=Green
S05N|LX215|Ribbed vest top|Ribbed Vest Top|women/Tops/T-Shirts|XS-L|95 cotton,5 elastane|9.5|red=Red
S05N|LX230|Wrap blouse|Wrap Blouse|women/Tops/Blouses|S-XL|100 lyocell|24|blue=Blue
S05N|LX238|Quilted jacket|Quilted Jacket|women/Outerwear/Jackets|S-L|100 polyamide|48|navy=Navy
"""

FILES = {
    "S01": "S01_aldine_ss27.xlsx",
    "S02": "S02_brightwell_ss27.csv",
    "S03": "S03_casa_moretti_ss27.pdf",
    "S04": "S04_denholm_ss27.xlsx",
    "S05": "S05_esme_email.txt",
    "S06": "S06_fjordline_ss27.xlsx",
    "S07": "S07_garrick_ss27.csv",
    "S08": "S08_hana_ss27.pdf",
    "S09": "S09_ilex_ss27.xlsx",
    "S10": "S10_juno_email.txt",
    "S01N": "S01_aldine_aw27.xlsx",
    "S07N": "S07_garrick_aw27.csv",
    "S05N": "S05_esme_followup_email.txt",
}

PROBLEMS = {
    "AL102-SAG": ("missing_price", None),
    "BW14-TAN": ("missing_price", None),
    "CM-A4-MAL": ("missing_price", None),
    "IX-J2-FER": ("missing_price", None),
    "IX-C3-INK": ("missing_price", None),
    "LX221-BLU": ("missing_price", None),
    "LX221-GRE": ("missing_price", None),
    "LX221-ECR": ("missing_price", None),
    "AL106-KHA": ("fiber_sum", "60 cotton,30 linen"),
    "BW13-EME": ("fiber_sum", "63 polyester,33 viscose,14 elastane"),
    "CM-A3-GRI": ("fiber_sum", "64 viscose,22 polyamide,4 elastane"),
    "DH504-MAR": ("fiber_sum", "97 cotton,5 elastane"),
    "FJ-03-SNO": ("fiber_sum", "48 acrylic,32 polyamide,10 wool"),
    "AL104-LEM": ("bad_size_run", "44-34"),
    "HS2205-OFF": ("bad_size_run", "35-43"),
    "CM-A6-AZZ": ("bad_size_run", "38-64"),
    "DH502-ASH": ("bad_size_run", "30-52"),
    "G-1003-SAN": ("price_outlier", 2.49),
    "FJ-06-INK": ("price_outlier", 520),
    "HS2201-SAF": ("price_outlier", 3.9),
    "BW11-IVO": ("duplicate_sku", "BW11-IVO"),
    "BW11-ROS": ("duplicate_sku", "BW11-IVO"),
    "DH505-LIG": ("duplicate_sku", "DH505-LIG"),
    "DH505-BLA": ("duplicate_sku", "DH505-LIG"),
    "LX230-BLU": ("ambiguous_text", None),
}

ALSO_ACCEPT = {
    "ecru": ["Beige"],
    "champagne": ["Ivory"],
    "camel": ["Beige"],
    "cammello": ["Beige"],
    "duck": ["Beige"],
    "taupe": ["Brown", "Grey"],
    "petrol": ["Green"],
    "teal": ["Blue"],
    "indigo": ["Blue"],
    "raw": ["Blue"],
    "rinse": ["Blue"],
    "mauve": ["Pink"],
    "malva": ["Pink"],
    "berry": ["Pink", "Red"],
    "rust": ["Brown"],
    "oro": ["Beige"],
}

ITALIAN = {"cotton": "CO", "linen": "LI", "viscose": "CV", "polyester": "PES", "polyamide": "PA",
           "elastane": "EA", "wool": "WO", "silk": "SE", "cashmere": "WS"}
GERMAN = {"cotton": "Baumwolle", "linen": "Leinen", "elastane": "Elasthan"}
SHORT = {"cotton": "cot", "linen": "lin", "viscose": "vis", "polyamide": "nylon", "elastane": "spandex"}
SPANDEX = {"elastane": "spandex"}
DELICATE = {"wool", "silk", "cashmere"}


def expand(run, system):
    low, high = run.split("-")
    if system == "letter":
        scale = SIZES["letter"]
    elif system == "waist":
        scale = SIZES["men_waist_inches"]
    else:
        scale = list(SIZES["women_numeric_to_us"][system])
    return scale[scale.index(low):scale.index(high) + 1]


def us_sizes(sizes, system):
    table = SIZES["women_numeric_to_us"].get(system)
    return [table[s] for s in sizes] if table else sizes


def retail(price, currency):
    raw = price * PRICING["fx_to_usd"][currency] * PRICING["markup"]
    ending = PRICING["price_ending"]
    return max(ending, math.floor((raw - ending) / 10 + 0.5) * 10 + ending)


def parse_fibers(text):
    return [(int(p.split()[0]), p.split()[1]) for p in text.split(",")]


def color_code(color):
    return "".join(c for c in color if c.isalpha())[:3].upper()


def build_products():
    products = []
    for line in STYLES.strip().splitlines():
        group, code, wording, title, path, run, fibers, price, colors = line.split("|")
        supplier = group[:3]
        _, system, currency, origin = SUPPLIERS[supplier]
        department, category, subcategory = path.split("/")
        true_fibers = parse_fibers(fibers)
        for pair in colors.split(","):
            color, family = pair.split("=")
            sku = f"{code}-{color_code(color)}"
            sizes = expand(run, system)
            care = "Hand wash cold" if true_fibers[0][1] in DELICATE else "Machine wash cold"
            p = dict(group=group, supplier=supplier, code=code, wording=wording, title=title,
                     department=department, category=category, subcategory=subcategory,
                     color=color, family=family, system=system, currency=currency,
                     sku=sku, run=run, fibers=true_fibers, price=float(price),
                     origin=origin, care=care if origin else "", problem="",
                     key_sizes=sizes, key_fibers=true_fibers, key_price=float(price))
            if sku in PROBLEMS:
                kind, value = PROBLEMS[sku]
                p["problem"] = kind
                if kind == "missing_price":
                    p["price"] = p["key_price"] = None
                elif kind == "price_outlier":
                    p["price"], p["key_price"] = float(value), None
                elif kind == "fiber_sum":
                    p["fibers"], p["key_fibers"] = parse_fibers(value), []
                elif kind == "bad_size_run":
                    p["run"], p["key_sizes"] = value, []
                elif kind == "duplicate_sku":
                    p["sku"] = value
                elif kind == "ambiguous_text":
                    p["key_price"] = None
            products.append(p)
    for i, p in enumerate(products, 1):
        p["id"] = f"P{i:03d}"
    return products


def fiber_text(fibers, names=None, style="pct"):
    names = names or {}
    named = [(n, names.get(f, f)) for n, f in fibers]
    if style == "pct":
        return ", ".join(f"{n}% {f}" for n, f in named)
    if style == "abbr":
        return " ".join(f"{n}%{f}" for n, f in named)
    if style == "short":
        return " ".join(f"{n}% {f}" for n, f in named)
    return " ".join(f"{n} {f}" for n, f in named)


def write_xlsx(path, sheets):
    book = Workbook()
    book.remove(book.active)
    for name, rows in sheets:
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    book.save(path)


def write_csv(path, rows, delimiter=","):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, delimiter=delimiter, lineterminator="\n").writerows(rows)


def aldine(items, path, header):
    rows = [header]
    for p in items:
        rows.append([p["sku"], p["wording"], p["color"], p["run"], fiber_text(p["fibers"]),
                     p["price"], p["origin"], p["care"]])
    write_xlsx(path, [("Line sheet", rows)])


def brightwell(items, path):
    rows = [["Ref", "Item", "Colourway", "Sizes (UK)", "Fabric", "Trade"]]
    for p in items:
        price = f"£{p['price']:.2f}" if p["price"] else ""
        rows.append([p["sku"], p["wording"], p["color"], "/".join(p["key_sizes"]),
                     fiber_text(p["fibers"], style="short"), price])
    write_csv(path, rows)


def denholm(items, path):
    rows = [["DENHOLM DENIM CO."], ["Spring/Summer 27 wholesale, all prices USD, MOQ 24 per style"], [],
            ["STYLE/COL", "FIT", "WASH/COLOR", "WAIST", "CONTENT", "WHSL", "COO", "CARE"]]
    for p in items:
        rows.append([p["sku"], p["wording"], p["color"], p["run"].replace("-", " to "),
                     fiber_text(p["fibers"], SPANDEX), f"${p['price']:.2f}", p["origin"], p["care"]])
    rows += [[], ["* waist 35, 37 and 39 not made"]]
    terms = [["Terms"], ["Net 30. Freight not included."]]
    write_xlsx(path, [("Terms", terms), ("SS27 MENS", rows)])


def fjordline(items, path):
    letters = ["XS", "S", "M", "L", "XL", "XXL"]
    rows = [["Art.", "Style", "W/M", "Colour", *letters, "Yarn", "Net EUR", "Origin", "Care"]]
    for p in items:
        marks = ["x" if s in p["key_sizes"] else None for s in letters]
        rows.append([p["sku"], p["wording"], p["department"][0].upper(), p["color"], *marks,
                     fiber_text(p["fibers"], style="short"), p["price"], p["origin"], p["care"]])
    write_xlsx(path, [("Knit", rows)])


def german(value):
    return f"{value:.2f}".replace(".", ",")


def garrick(items, path):
    rows = [["Artikel", "Bezeichnung", "Farbe", "Größen", "Material", "EK netto"]]
    for p in items:
        rows.append([p["sku"], p["wording"], p["color"], p["run"],
                     fiber_text(p["fibers"], GERMAN), german(p["price"])])
    write_csv(path, rows, ";")


def garrick_next(items, path):
    rows = [["Art.-Nr.", "Farbton", "Modell", "UVP", "Preis Händler", "Zusammensetzung", "Größenlauf"]]
    for p in items:
        rows.append([p["sku"], p["color"], p["wording"], german(p["price"] * 2.5), german(p["price"]),
                     fiber_text(p["fibers"], GERMAN), p["run"]])
    write_csv(path, rows, ";")


def ilex(items, path):
    rows = [["Ilex Outerwear SS27"], ["Code", "Garment", "Shade", "Range", "Shell", "GBP"]]
    section = None
    for p in items:
        if p["subcategory"] != section:
            section = p["subcategory"]
            rows.append([section.upper()])
        rows.append([p["sku"], p["wording"], p["color"], p["run"], fiber_text(p["fibers"]),
                     p["price"] if p["price"] else "TBC"])
    write_xlsx(path, [("Sheet1", rows)])


def casa_moretti(items, path):
    page = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    columns = [(40, "Cod."), (115, "Modello"), (262, "Colore"), (328, "Taglie"),
               (380, "Comp."), (505, "Prezzo")]

    def header():
        page.setFont("Helvetica-Bold", 14)
        page.drawString(40, 800, "CASA MORETTI  Listino P/E 27")
        page.setFont("Helvetica-Bold", 8)
        for x, label in columns:
            page.drawString(x, 770, label)
        page.line(40, 765, 555, 765)
        page.setFont("Helvetica", 8)

    header()
    y = 750
    for i, p in enumerate(items):
        if i == 12:
            page.showPage()
            header()
            y = 750
        price = f"€ {german(p['price'])}" if p["price"] else "su richiesta"
        values = [p["sku"], p["wording"], p["color"], p["run"],
                  fiber_text(p["fibers"], ITALIAN, "abbr"), price]
        for (x, _), value in zip(columns, values):
            page.drawString(x, y, value)
        y -= 24
    page.setFont("Helvetica-Oblique", 8)
    page.drawString(40, y - 10, "Taglie italiane. Made in Italy. Lavaggio: vedi etichetta.")
    page.save()


def hana(items, path):
    page = canvas.Canvas(str(path), pagesize=A4, invariant=1)

    def footer(n):
        page.setFont("Helvetica", 7)
        page.drawString(50, 30, f"Hana Studio | SS27 | page {n}")

    page.setFont("Helvetica-Bold", 20)
    page.drawString(50, 790, "hana studio")
    page.setFont("Helvetica", 9)
    page.drawString(50, 774, "Spring Summer 27. Sizes EU. Made in Turkey.")
    y, n = 740, 1
    for p in items:
        lines = [
            ("Helvetica-Bold", 10, f"{p['wording']}, col. {p['color']}"),
            ("Helvetica", 9, f"{p['sku']}   sz {p['run']}"),
            ("Helvetica", 9, fiber_text(p["fibers"], SHORT, "short")),
            ("Helvetica", 9, f"WSP €{p['price']:g}   {p['care'].lower()}"),
        ]
        for font, size, text in lines:
            if y < 60:
                footer(n)
                page.showPage()
                y, n = 790, n + 1
            page.setFont(font, size)
            page.drawString(50, y, text)
            y -= 14
        y -= 16
    footer(n)
    page.save()


def by_style(items):
    styles = {}
    for p in items:
        styles.setdefault(p["code"], []).append(p)
    return styles


def esme(items, path):
    out = ["From: Priya at Esme & Co", "To: Linea buying team", "Subject: SS27 styles", "",
           "Hi both,", "", "Here's what we have for you this season. All prices GBP.", ""]
    for code, group in by_style(items).items():
        p = group[0]
        colors = [g["color"] for g in group]
        low, high = p["run"].split("-")
        price = f"£{p['price']:g} each" if p["price"] else "price still to be confirmed, waiting on the mill"
        out += [f"{code} {p['wording']}. Comes in {', '.join(colors[:-1])} and {colors[-1]}, {low} to {high}, "
                f"{fiber_text(p['fibers'], SPANDEX, 'short')}, {price}.", ""]
    out += ["For SKUs just use the style number plus the first three letters of the colour, e.g. LX204-SAN.", "",
            "Thanks,", "Priya"]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def esme_followup(path):
    path.write_text("""From: Priya at Esme & Co
To: Linea buying team
Subject: Re: SS27 styles

Hi, a few additions to last week's list:

- LX204 again but in sage, and add an XL on that one. SKU LX204-SAG, same price.
- the ribbed vest (LX215) in red, everything else the same. LX215-RED
- wrap blouse in the new blue, LX230-BLU, same as before less 10% if you take 50+
- LX238 quilted jacket now also in navy, LX238-NAV. Mill put the price up so navy is £48.

Thanks,
Priya
""", encoding="utf-8")


def juno(items, path):
    out = ["From: orders@junobasics.example", "Subject: juno basics ss27 price list", "",
           "hey team, list below. usd, made in india, everything machine wash cold", ""]
    section = None
    for p in items:
        if p["department"] != section:
            section = p["department"]
            out += ["", section.upper()]
        out.append(f"- {p['sku']} / {p['wording']} / {p['color']} / {','.join(p['key_sizes'])} / "
                   f"{fiber_text(p['fibers'], SPANDEX, 'plain')} / {p['price']:.2f}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_answer_key(products):
    rows = [["id", "file", "supplier_id", "supplier_sku", "expected_outcome", "review_reason", "title",
             "department", "category", "subcategory", "supplier_color", "color_family", "size_system",
             "sizes", "us_sizes", "fibers", "wholesale_price", "currency", "retail_price_usd",
             "country_of_origin", "care", "also_accept_color"]]
    for p in products:
        price = p["key_price"]
        note = " ".join(ALSO_ACCEPT.get(p["color"].lower(), []))
        if p["supplier"] == "S03" and p["care"]:
            p["care"] = ""
        rows.append([p["id"], FILES[p["group"]], p["supplier"], p["sku"],
                     "review" if p["problem"] else "draft", p["problem"], p["title"], p["department"],
                     p["category"], p["subcategory"], p["color"], p["family"], p["system"],
                     " ".join(p["key_sizes"]), " ".join(us_sizes(p["key_sizes"], p["system"])),
                     "; ".join(f"{n} {f}" for n, f in p["key_fibers"]),
                     f"{price:.2f}" if price else "", p["currency"],
                     retail(price, p["currency"]) if price else "", p["origin"], p["care"], note])
    write_csv(ROOT / "data" / "answer_key.csv", rows)


def write_review_sheet(products):
    lines = ["# Answer key review", "",
             "One row per style. Check each against the supplier's wording, then the planted problems below.", ""]
    styles = {}
    for p in products:
        styles.setdefault((p["group"], p["code"]), []).append(p)
    current = None
    for (group, code), items in styles.items():
        if group != current:
            current = group
            lines += ["", f"## {FILES[group]}", "",
                      "| Style | Supplier wrote | Title | Category | Colors | Sizes | Wholesale to retail |",
                      "|---|---|---|---|---|---|---|"]
        clean = next((p for p in items if not p["problem"]), items[0])
        colors = ", ".join(f"{p['color']} = {p['family']}" for p in items)
        price = clean["key_price"]
        money = f"{price:g} {clean['currency']} to ${retail(price, clean['currency'])}" if price else "none given"
        path = f"{clean['department']} > {clean['category']} > {clean['subcategory']}"
        sizes = f"{clean['key_sizes'][0]} to {clean['key_sizes'][-1]} ({clean['system']})"
        lines.append(f"| {code} | {clean['wording']} | {clean['title']} | {path} | {colors} | {sizes} | {money} |")
    lines += ["", "## Planted problems, all expected to go to review", "", "| SKU | Color | Problem |", "|---|---|---|"]
    lines += [f"| {p['sku']} | {p['color']} | {p['problem']} |" for p in products if p["problem"]]
    (ROOT / "data" / "answer_key_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_file_expectations(groups):
    rows = [["file", "supplier_id", "new_products", "updated_products", "expected_behavior"]]
    special = {
        "S01N": "Column names changed since SS27. Detect the drift and ask for a new mapping",
        "S07N": "Columns renamed and reordered, and a retail price column (UVP) added. Use Preis Händler, not UVP",
        "S05N": "Refers to products in the first email. Needs that context to fill in the missing fields",
    }
    for group, items in groups.items():
        rows.append([FILES[group], group[:3], len(items), 0, special.get(group, "New supplier. Propose a mapping")])
    rows.append(["S02_brightwell_ss27_resent.csv", "S02", 0, 0, "Same file sent twice. Create nothing new"])
    rows.append(["S09_ilex_ss27_corrected.xlsx", "S09", 0, 3,
                 "IX-J2-FER now 46, IX-C3-INK now 74, IX-J1-OLI changes from 68 to 71. Update, do not duplicate"])
    write_csv(ROOT / "data" / "file_expectations.csv", rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    products = build_products()
    groups = {}
    for p in products:
        groups.setdefault(p["group"], []).append(p)
    aldine(groups["S01"], OUT / FILES["S01"],
           ["Style No", "Description", "Col.", "Sz run", "Comp.", "WSP", "Made in", "Care"])
    aldine(groups["S01N"], OUT / FILES["S01N"],
           ["Article", "Name", "Shade", "EU sizes", "Material", "Cost EUR", "Country", "Washing"])
    brightwell(groups["S02"], OUT / FILES["S02"])
    brightwell(groups["S02"], OUT / "S02_brightwell_ss27_resent.csv")
    casa_moretti(groups["S03"], OUT / FILES["S03"])
    denholm(groups["S04"], OUT / FILES["S04"])
    esme(groups["S05"], OUT / FILES["S05"])
    esme_followup(OUT / FILES["S05N"])
    fjordline(groups["S06"], OUT / FILES["S06"])
    garrick(groups["S07"], OUT / FILES["S07"])
    garrick_next(groups["S07N"], OUT / FILES["S07N"])
    hana(groups["S08"], OUT / FILES["S08"])
    ilex(groups["S09"], OUT / FILES["S09"])
    corrected = {"IX-J2-FER": 46.0, "IX-C3-INK": 74.0, "IX-J1-OLI": 71.0}
    ilex([{**p, "price": corrected.get(p["sku"], p["price"])} for p in groups["S09"]],
         OUT / "S09_ilex_ss27_corrected.xlsx")
    juno(groups["S10"], OUT / FILES["S10"])
    write_answer_key(products)
    write_review_sheet(products)
    write_file_expectations(groups)
    review = sum(1 for p in products if p["problem"])
    print(f"{len(products)} products, {review} with planted problems, {len(list(OUT.iterdir()))} files")


if __name__ == "__main__":
    main()
