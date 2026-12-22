import csv
from collections import defaultdict
from pathlib import Path

import pytest

from catalog.parse import parse_file

DATA = Path(__file__).resolve().parent.parent / "data"
TABLES = {
    "S01_aldine_ss27.xlsx": "Style No",
    "S01_aldine_aw27.xlsx": "Article",
    "S02_brightwell_ss27.csv": "Ref",
    "S03_casa_moretti_ss27.pdf": "Cod.",
    "S04_denholm_ss27.xlsx": "STYLE/COL",
    "S06_fjordline_ss27.xlsx": "Art.",
    "S07_garrick_ss27.csv": "Artikel",
    "S07_garrick_aw27.csv": "Art.-Nr.",
    "S09_ilex_ss27.xlsx": "Code",
}
TEXTS = ["S05_esme_email.txt", "S05_esme_followup_email.txt", "S08_hana_ss27.pdf", "S10_juno_email.txt"]


def expected_skus():
    skus = defaultdict(list)
    with open(DATA / "answer_key.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            skus[row["file"]].append(row["supplier_sku"])
    return skus


@pytest.mark.parametrize("name,sku_column", TABLES.items())
def test_every_table_row_is_read_in_order(name, sku_column):
    parsed = parse_file(DATA / "suppliers" / name)
    assert parsed.kind == "table"
    assert [row[sku_column] for row in parsed.rows] == expected_skus()[name]


@pytest.mark.parametrize("name", TEXTS)
def test_free_text_files_stay_text(name):
    parsed = parse_file(DATA / "suppliers" / name)
    assert parsed.kind == "text"
    assert parsed.text


def test_pdf_cells_land_in_the_right_column():
    row = parse_file(DATA / "suppliers" / "S03_casa_moretti_ss27.pdf").rows[6]
    assert row == {"Cod.": "CM-A3-BLU", "Modello": "Pantalone sigaretta", "Colore": "Blu Notte",
                   "Taglie": "38-48", "Comp.": "64%CV 32%PA 4%EA", "Prezzo": "€ 46,00"}


def test_section_headings_are_attached_to_rows():
    rows = parse_file(DATA / "suppliers" / "S09_ilex_ss27.xlsx").rows
    assert rows[0]["_section"] == "JACKETS"
    assert rows[-1]["_section"] == "COATS"


def test_footnotes_are_notes_and_not_products():
    parsed = parse_file(DATA / "suppliers" / "S04_denholm_ss27.xlsx")
    assert any("waist 35" in note for note in parsed.notes)
    assert not any("_section" in row for row in parsed.rows)


def test_resent_file_has_the_same_fingerprint():
    folder = DATA / "suppliers"
    first = parse_file(folder / "S02_brightwell_ss27.csv").sha256
    assert first == parse_file(folder / "S02_brightwell_ss27_resent.csv").sha256
    assert first != parse_file(folder / "S01_aldine_ss27.xlsx").sha256


def write(tmp_path, *lines):
    path = tmp_path / "x.csv"
    path.write_text("\n".join(["Ref,Item,Color,Price", *lines]), encoding="utf-8")
    return parse_file(path)


def test_an_unclosed_quote_does_not_swallow_the_rows_after_it(tmp_path):
    parsed = write(tmp_path, "A,Dress,Red,1", 'B,"Dress,Red,2', "C,Dress,Red,3", "D,Dress,Red,4")
    assert len(parsed.rows) == 4
    assert parsed.rows[1]["_broken"] == 'B,"Dress,Red,2'
    assert parsed.rows[3]["Ref"] == "D"


def test_a_row_with_a_missing_cell_is_not_shifted_into_the_wrong_columns(tmp_path):
    parsed = write(tmp_path, "A,Dress,Red,1", "B,Red Dress,2", "C,Dress,Red,3")
    assert parsed.rows[1] == {"_broken": "B,Red Dress,2", "_first": "B"}


def test_a_proper_line_break_inside_quotes_still_works(tmp_path):
    parsed = write(tmp_path, 'A,"Long\nDress",Red,1', "B,Dress,Red,2")
    assert [row["Item"] for row in parsed.rows] == ["Long Dress", "Dress"]
