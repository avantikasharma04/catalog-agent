# Catalog agent

Turns messy supplier line sheets into checked products in Shopify, with a person approving everything before it is listed.

Suppliers send fashion retailers their new season as Excel files, CSVs, PDFs or plain emails, and no two look alike. Someone retypes each product, converts sizes, works out the price and chases missing details. This project does the reading and the arithmetic, stops on anything doubtful, and shows a person exactly what to fix.

The retailer, Linea, and all 10 suppliers are made up. The Shopify store is a real, free development store.

## How it works

```mermaid
flowchart LR
  A[Supplier file] --> B[Code reads the file]
  B --> C{Layout seen before?}
  C -- no --> D[Model proposes column mapping, person approves]
  C -- yes --> E[Model decides title, category, color, fibers]
  D --> E
  E --> F[Code converts sizes and prices, then checks everything]
  F -- clean --> G[Draft in Shopify]
  F -- doubtful --> H[Person fixes it, with a suggestion]
  H --> G
  G --> I[Person approves]
```

The rule behind the design is **the model suggests, code checks, a person approves.**

| Part | Who does it | Why |
|---|---|---|
| Which column means what | Model, approved once per layout | Needs judgment, but a mistake would affect the whole file |
| Title, category, color family | Model | Needs language and judgment |
| Sizes, currency, retail price | Code | Fixed rules, so it gives the same answer every time |
| Fibers | Model reads them, code compares the numbers to the file | The model may read, but may not change a number |
| Missing price, bad size run, duplicate SKU, odd price | Code | Cheap to check and costly to miss |
| Final approval | Person | Nothing is listed without one |

## Results

<!-- results start -->

### The three versions

Average, with the lowest and highest run in brackets.

| 200 products | Rules only | Model for everything | Hybrid |
|---|---|---|---|
| Runs | 1 | 3 | 3 |
| Products read | 142 | 200 | 200 |
| Fully right, no person needed | 56 | 153 (150 to 155) | 162 (160 to 165) |
| Passed with something wrong | 1 | 13.3 (10 to 15) | 12.7 (10 to 14) |
| Of which price, size, fiber | 0 | 2 (0 to 3) | 0 |
| Planted problems missed | 0 | 0 | 0 |
| Clean products sent to review | 66 | 8.7 (5 to 11) | 0.3 (0 to 1) |
| Cost, cents | 0 | 4.6 (4.5 to 4.7) | 3.3 |
| Seconds | 0.1 | 173 (169.8 to 178.3) | 111.2 (107.7 to 114.1) |

### Products it had never seen

Written after the prompts and the style guide were frozen. No planted problems, so this only tests judgment.

| 36 products | Model for everything | Hybrid |
|---|---|---|
| Runs | 3 | 3 |
| Products read | 36 | 36 |
| Fully right, no person needed | 28 (25 to 31) | 34.3 (34 to 35) |
| Passed with something wrong | 2.7 (2 to 3) | 1.7 (1 to 2) |
| Of which price, size, fiber | 0 | 0 |
| Clean products sent to review | 5.3 (2 to 9) | 0 |
| Cost, cents | 0.9 | 0.6 |
| Seconds | 41.5 (40.1 to 42.6) | 26.7 (24.2 to 29.2) |

### What goes wrong

Hybrid, among products that passed without a person.

| Cause | Products per run | Same product wrong in every run | Examples |
|---|---|---|---|
| Color choice | 7.0 | 5 | BW13-RAV, BW15-MOS, DH506-TAN, FJ-01-GLA |
| Category choice | 5.7 | 4 | G-2003-DUN, G-2003-WEI, HS2203-MID, HS2203-PEO |

### Does the model know when it is wrong?

Hybrid. The lower of its category and color confidence, all runs together.

| Confidence | Products | Wrong | Share wrong |
|---|---|---|---|
| 90 to 100 | 111 | 0 | 0% |
| 80 to 89 | 217 | 5 | 2% |
| 70 to 79 | 93 | 9 | 10% |
| under 70 | 103 | 24 | 23% |

Sending low-confidence products to a person, average per run:

| Send everything under | Extra reviews | Wrong products caught |
|---|---|---|
| 60 | 17 | 6.7 of 12.7 |
| 70 | 34 | 8.0 of 12.7 |
| 75 | 51 | 9.7 of 12.7 |
| 80 | 65 | 11.0 of 12.7 |
| 90 | 138 | 12.7 of 12.7 |

<!-- results end -->

**How I read this.** On category and color, the hybrid and the model on its own make about the same number of mistakes. The difference is elsewhere. In two of its three runs the model gave a men's polo an XXL that the supplier does not make, in all three colors, and passed it. The hybrid reads sizes with code, so it passed no wrong size, price or fiber. It also sent far fewer good products to a person, cost about 28% less and finished about 36% sooner.

Not every extra review from the model was silly. It asked whether a balloon-sleeve top is jersey or woven, which the file never says and which decides the category.

**Blind test.** I broke lines in a supplier file without telling anyone what I had changed. The first time, the hybrid caught **0 of 4** and the model-only version caught 4 of 4. The first failure below explains why.

Every scored run, including the bad ones, is in [docs/results_log.md](docs/results_log.md).

## Three things that went wrong

**1. It lost 15 products and said nothing.** In the blind test, one line had an opening quote with no closing quote. Python's CSV reader treated the rest of the file as one cell, so 3 of 18 products came out. Nothing compared lines in with products out. Now a line that cannot be read goes to a person and the lines after it are read normally. For emails, codes that appear in the text but not in the output are flagged too.

**2. Fixing the instructions moved the mistakes.** Most wrong answers came from rules nobody had written down, such as whether a checked shirt counts as Multi. I wrote a style guide. It fixed those, but "polos are T-Shirts" then pulled knitted polos out of Knitwear. That is why there is a separate set of new products, written after the guide was frozen. They also show the limits of my own test design, since I had seen the earlier mistakes.

**3. The safe step was too easy to skip.** The model suggested a missing price from the other colors and said to confirm it with the supplier, next to a button that accepted it in one click. Missing, unusual or edited prices now need a tick saying the supplier confirmed. The server checks it and the trace records it.

## A change request

Midway, Linea made country of origin and care required. 102 of 200 products lacked one or both. Flagging each one would have taken the review queue from 26 to 113, all asking the same question. Instead, products wait as drafts, and the page groups the gaps into one message per supplier: 5 messages covering 33 styles.

## What it costs

A full run costs about $0.04 in model calls for 200 products, or roughly $0.0002 each. The design assumes 15 minutes per product by hand, which is an estimate and not a measurement. I have not timed how long a person spends on the review page, so I do not claim a time saving.

## Limits

- **All supplier files are synthetic.** They were generated with an AI assistant, which also wrote the first version of the answer key. I then reviewed the category and color answers for all 90 styles and found nothing to change. Real files will be messier in ways I have not planned for.
- The planted problems and the checks for them came from the same place, so catching them shows the checks work, not that they would catch everything. The blind tests are the fairer signal.
- If an email lists colors without codes and the model drops one color, nothing notices.
- One answer from a supplier fills every color of a style. That is wrong if one color is made elsewhere.
- Approving makes a product Active in Shopify but does not add it to a sales channel.
- No product images.

**Before using this for real:** separate logins for the assistants and the manager, a person's approval on changes to products that are already listed instead of sending them back to draft, alerts when a file is stuck, and a trial on real supplier files next to the manual process.

## Run it

The tests need no keys or accounts:

```
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

For the whole thing, copy `.env.example` to `.env` and fill in an Anthropic key, a Postgres address (Neon's free plan works), the details of a Shopify development store app with `read_products` and `write_products`, and any password for the review page.

```
python scripts/check_shopify.py
python scripts/init_db.py
python scripts/map_suppliers.py propose
python scripts/map_suppliers.py approve S01:1 S01:2 S02:1 S03:1 S04:1 S06:1 S07:1 S07:2 S09:1
python scripts/process.py
python scripts/push_drafts.py
python -m uvicorn web.app:app --port 8000
```

Read each proposed mapping before approving it.

## When something goes wrong

| What you see | What to do |
|---|---|
| "no approved mapping for this layout, skipped" | The supplier changed their columns. Run `map_suppliers.py propose` on the file, read it, approve it, then process again |
| "already processed, nothing to do" | The same file was sent twice. Nothing is needed |
| A corrected file arrives | Process it. Only changed products are updated, and old review items for them are closed |
| A product is stuck and cannot be approved | A newer file has a problem with it. Settle it under Needs a fix |
| Drafts in Shopify the catalog no longer has | Run `tidy_store.py`. It lists them and asks before archiving |

## Where things are

| Folder | What it holds |
|---|---|
| `catalog/` | Reading files, mapping, model calls, rules, checks, Shopify and database |
| `scripts/` | Commands: process files, send drafts, compare versions, blind test, analysis |
| `web/` | The review page |
| `data/rules/` | Linea's size tables, prices, categories, colors and style guide |
| `docs/` | Discovery brief, process map before and after, results log |
