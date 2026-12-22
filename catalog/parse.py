import csv
import hashlib
import io
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
import pdfplumber

CELL_GAP = 8
MIN_COLUMNS = 4


@dataclass
class ParsedFile:
    filename: str
    sha256: str
    kind: str
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    text: str = ""


def clean(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def table_from_grid(grid):
    grid = [[clean(c) for c in row] for row in grid]
    grid = [row for row in grid if any(row)]
    if not grid:
        return [], [], []
    filled = [sum(1 for c in row if c) for row in grid]
    header_at = next((i for i, n in enumerate(filled) if n >= MIN_COLUMNS), None)
    if header_at is None:
        return [], [], [" ".join(c for c in row if c) for row in grid]
    header = grid[header_at]
    notes = [" ".join(c for c in row if c) for row in grid[:header_at]]
    rows, pending, section = [], [], ""
    for row, count in zip(grid[header_at + 1:], filled[header_at + 1:]):
        if count == 1:
            pending.append(next(c for c in row if c))
            continue
        if row == header:
            continue
        if pending:
            section, pending = " ".join(pending), []
        record = {name: value for name, value in zip(header, row) if name}
        if section:
            record["_section"] = section
        rows.append(record)
    return [name for name in header if name], rows, notes + pending


def parse_xlsx(data):
    book = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    parsed = [table_from_grid(sheet.iter_rows(values_only=True)) for sheet in book]
    best = max(range(len(parsed)), key=lambda i: len(parsed[i][1]))
    columns, rows, notes = parsed[best]
    extra = [note for i, p in enumerate(parsed) if i != best for note in p[2]]
    return columns, rows, notes + extra


def split_line(line, delimiter):
    try:
        return next(csv.reader([line], delimiter=delimiter, strict=True))
    except (csv.Error, StopIteration):
        return None


def parse_csv(data):
    text = data.decode("utf-8-sig")
    first_line = text.splitlines()[0]
    delimiter = max(",;\t|", key=first_line.count)
    width = len(split_line(first_line, delimiter) or [])
    try:
        grid = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter, strict=True) if any(row)]
        if all(len(row) == width for row in grid):
            return table_from_grid(grid)
    except csv.Error:
        pass
    columns, rows, notes = table_from_grid([split_line(first_line, delimiter)])
    for line in text.splitlines()[1:]:
        if not line.strip():
            continue
        cells = split_line(line, delimiter)
        if cells is None or len(cells) != width:
            rows.append({"_broken": line.strip(), "_first": line.split(delimiter)[0].strip(' "')})
        else:
            rows.append({name: clean(value) for name, value in zip(columns, cells)})
    return columns, rows, notes


def pdf_lines(page):
    lines = {}
    for word in page.extract_words(keep_blank_chars=False):
        lines.setdefault(round(word["top"]), []).append(word)
    result = []
    for top in sorted(lines):
        cells = []
        for word in sorted(lines[top], key=lambda w: w["x0"]):
            if cells and word["x0"] - cells[-1]["x1"] < CELL_GAP:
                cells[-1]["text"] += " " + word["text"]
                cells[-1]["x1"] = word["x1"]
            else:
                cells.append({"text": word["text"], "x0": word["x0"], "x1": word["x1"]})
        result.append(cells)
    return result


def parse_pdf(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(page.extract_text() for page in pdf.pages)
        lines = [line for page in pdf.pages for line in pdf_lines(page)]
    header = next((line for line in lines if len(line) >= MIN_COLUMNS), None)
    if header is None:
        return [], [], [], text
    starts = [cell["x0"] for cell in header]
    grid = []
    for line in lines:
        row = [""] * len(starts)
        for cell in line:
            column = min(range(len(starts)), key=lambda i: abs(starts[i] - cell["x0"]))
            row[column] = f"{row[column]} {cell['text']}".strip()
        grid.append(row)
    title = " ".join(cell["text"] for cell in lines[0])
    columns, rows, notes = table_from_grid(grid)
    rows = [{k: v for k, v in row.items() if k != "_section" or v != title} for row in rows]
    return columns, rows, notes, text


def parse_file(path):
    path = Path(path)
    data = path.read_bytes()
    parsed = ParsedFile(path.name, hashlib.sha256(data).hexdigest(), "text")
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        parsed.columns, parsed.rows, parsed.notes = parse_xlsx(data)
    elif suffix == ".csv":
        parsed.columns, parsed.rows, parsed.notes = parse_csv(data)
    elif suffix == ".pdf":
        parsed.columns, parsed.rows, parsed.notes, parsed.text = parse_pdf(data)
    elif suffix == ".txt":
        parsed.text = data.decode("utf-8")
    else:
        raise ValueError(f"Unsupported file type: {path.name}")
    if parsed.rows:
        parsed.kind = "table"
    return parsed
