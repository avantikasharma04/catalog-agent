import argparse
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from catalog.analysis import confidence_bands, confidence_routing, error_causes
from catalog.score import load_key
from scripts.compare import RESULTS, SETS, load_run, numbers

NAMES = {"rules": "Rules only", "model": "Model for everything", "hybrid": "Hybrid"}
START, END = "<!-- results start -->", "<!-- results end -->"
SHOWN = ["Products read", "Fully right, no person needed", "Passed with something wrong", "  of which price, size, fiber",
         "Planted problems missed", "Clean products sent to review", "Cost, cents", "Seconds"]


def load(label):
    return {v: [load_run(p) for p in sorted(RESULTS.glob(f"{v}_{label}[0-9]*.json"))] for v in NAMES}


def spread(values):
    middle, low, high = (f"{v:.1f}".removesuffix(".0") for v in (mean(values), min(values), max(values)))
    return middle if low == high else f"{middle} ({low} to {high})"


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *("| " + " | ".join(map(str, r)) + " |" for r in rows), ""]


def comparison(runs, products):
    versions = [v for v in NAMES if runs[v]]
    found = {v: [numbers(r) for r in runs[v]] for v in versions}
    rows = [["Runs", *(len(runs[v]) for v in versions)]]
    for name in SHOWN:
        if name.startswith("Planted") and not any(n["Planted problems missed"] for v in versions for n in found[v]) and products < 200:
            continue
        rows.append([name.strip().capitalize(), *(spread([n[name] for n in found[v]]) for v in versions)])
    return table([f"{products} products", *(NAMES[v] for v in versions)], rows)


def report(main_label, new_label):
    main, new = load(main_label), load(new_label)
    if not main["hybrid"]:
        sys.exit(f"No saved runs called hybrid_{main_label}. Run scripts/compare.py first.")
    key = load_key(SETS["main"][1])
    out = ["### The three versions", "", "Average, with the lowest and highest run in brackets.", "", *comparison(main, len(key))]
    if new["hybrid"]:
        out += ["### Products it had never seen", "",
                "Written after the prompts and the style guide were frozen. No planted problems, so this only tests judgment.", "",
                *comparison(new, len(load_key(SETS["new"][1])))]
    out += ["### What goes wrong", "", "Hybrid, among products that passed without a person.", ""]
    out += table(["Cause", "Products per run", "Same product wrong in every run", "Examples"],
                 [[c["cause"], f"{c['per_run']:.1f}", c["every_run"], ", ".join(c["examples"])] for c in error_causes(main["hybrid"], key)])
    out += ["### Does the model know when it is wrong?", "", "Hybrid. The lower of its category and color confidence, all runs together.", ""]
    out += table(["Confidence", "Products", "Wrong", "Share wrong"],
                 [[band, c["right"] + c["wrong"], c["wrong"], f"{100 * c['wrong'] / (c['right'] + c['wrong']):.0f}%"]
                  for band, c in confidence_bands(main["hybrid"], key).items()])
    out += ["Sending low-confidence products to a person, average per run:", ""]
    out += table(["Send everything under", "Extra reviews", "Wrong products caught"],
                 [[r["cutoff"], f"{r['extra_reviews']:.0f}", f"{r['caught']:.1f} of {r['wrong']:.1f}"] for r in confidence_routing(main["hybrid"], key)])
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label", nargs="?", default="final")
    parser.add_argument("--new", default="new")
    parser.add_argument("--readme", action="store_true")
    args = parser.parse_args()
    text = report(args.label, args.new)
    print(text)
    if args.readme:
        path = ROOT / "README.md"
        before, rest = path.read_text(encoding="utf-8").split(START)
        path.write_text(f"{before}{START}\n\n{text}\n{END}{rest.split(END)[1]}", encoding="utf-8")
        print("Written into README.md")


if __name__ == "__main__":
    main()
