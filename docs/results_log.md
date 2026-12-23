# Results log

Every scored run, in order, including the ones that were wrong.

## Column mapping

**Run 1, Dec 22.** 9 layouts, Haiku 5.5, 1 run, $0.0049. Scored 106/108 against the first mapping key.

- Ilex: used the Garment column for both description and department. Caught by the "column used twice" check.
- Aldine SS27: marked wrong on currency. The file never states a currency, so the key was unfair. The key also expected EU sizes for Aldine SS27 and euros for both Garrick files, none of which those files state.

**Changes before run 2.** The key now expects "unknown" for those four values. The prompt asks the model to report a currency or size system only if the file states it, and to leave department empty when it only appears in the product name. Missing values come from the retailer's supplier record, and a file that contradicts the record is flagged. The prompt was changed after seeing run 1 on these same files, so run 2 is not an independent test.

**Run 2, Dec 22.** Same 9 layouts, revised prompt and key, 1 run, $0.0051. Scored 108/108. The model answered "unknown" for all four unstated values. Garrick AW27: chose the dealer price over the retail price column, and the second price column was flagged for a person.

Open point: Casa Moretti states its country of origin in a footnote, not a column, so mapping alone cannot carry it. Extraction has to read the notes as well.

## Product extraction

**Hybrid run 1, Dec 22.** 200 products, 13 files, Haiku 5.5, 1 run, 27 calls, $0.0300. Saved in `results/hybrid_run1.json`. Answer key not yet signed off by a person.

- Field accuracy 2322/2338 (99.3%). Most of those fields are filled by code. The two fields the model decides are lower: subcategory 194/200 (97%) and color family 190/200 (95%).
- 159 of the 175 clean products passed with every field right (91%). The other 16 passed with a wrong category or color and nothing flagged them.
- Planted problems caught 25/25, false alarms 0/175. The same author wrote the problems and the checks, so this shows the checks work as designed. It does not show they would catch problems nobody planned for.
- No wrong price, size or fiber value was passed.

The 16 misses are all judgment calls: checked shirts filed by main color and not Multi (3), silk shirts filed as Blouses (3), waffle tops filed as Knitwear (3), and near colors such as Moss as Olive (7). The answer key was left unchanged.

Titles were not scored. Only 73/200 match the key word for word, mostly from hyphens and word order, so they need a judge.

**Confidence, from the same run.** Among the 175 products that passed, sending every product with a category or color confidence below 70 to a person would add 77 reviews and catch 12 of the 16 wrong ones. Below 75 it would add 111 reviews and catch 15. The score carries some signal but is an expensive filter.

## Shopify

**Dec 22.** 175 clean products sent to the development store as drafts, 0 failures. The 25 problem products stayed in the review queue.

Seen while reading the output: color names are not translated in the product title ("Oxford Button-Down Shirt in Weiss"), and some titles only expand the supplier's shorthand ("Chunky Cable Crew", "Half Zip Rib"). No metric caught either one. To fix before the final run.

## Comparing three versions

**Run 1, Dec 22.**

| | Rules only | Model for everything | Hybrid |
|---|---|---|---|
| Products read | 142/200 | 200/200 | 200/200 |
| Fully right, no person needed | 56/200 | 86/200 | 159/200 |
| Passed with something wrong | 1/57 | 10/96 | 16/175 |
| Planted problems caught | 19/19 | 25/25 | 25/25 |
| Clean products sent to review | 66 | 79 | 0 |

The model-only column is not a fair result. Its prompt never said that letter sizes are the same in the US, so it left them empty and asked for review. Nearly all of its 79 unneeded reviews and all 84 size misses come from that. Prompt corrected before run 2.

What the run does show: the model alone got 188/188 retail prices right, including the currency conversion and rounding, and caught 25/25 planted problems with no code checks. The expectation that it would get the arithmetic wrong was not supported.

**Run 2, Dec 22.** Size rule fixed in the model-only prompt. Same 200 products.

| | Model for everything | Hybrid |
|---|---|---|
| Fully right, no person needed | 128/200 | 156/200 |
| Passed with something wrong | 37/165 | 19/175 |
| Planted problems caught | 25/25 | 25/25 |
| Clean products sent to review | 10 | 0 |
| Cost | $0.0409 | $0.0293 |
| Time, 2 files at once | 128s | 98s |

Reading the misses closes most of the gap. 15 of the model-only misses are care = "See label" for Casa Moretti, which is what the footnote says. Without them it is 22 wrong against 19. 8 of its 10 unneeded reviews asked whether Garrick's AW27 sheet is menswear, which the sheet never states. The hybrid assumed men's without telling anyone.

So on these files the two are close to tied on accuracy. Neither passed a wrong price, size or fiber in run 2. The hybrid was cheaper and faster, and its sizes, prices and review decisions were identical in both runs. Its category changed on 6 products and its color family on 9.

Almost all remaining misses are category and color choices that no instruction covered. 13 hybrid misses repeated in both runs, and 16 were shared with the model-only version.

**Changes before the next runs, applied to both versions.** A written style guide for categories, colors and care. The supplier record now lists which departments a supplier makes, and code flags a product outside them. Color names are translated for the product title. The guide was written after seeing these misses, so scores on these 200 products will be optimistic. New products are needed for a fair test.

**Style guide run 1, Dec 22.** Both versions given the first style guide. 1 run each.

| | Model for everything | Hybrid |
|---|---|---|
| Fully right, no person needed | 152/200 | 149/200 |
| Passed with something wrong | 10/162 | 25/174 |
| of which wrong price, size or fiber | 3 | 0 |
| Clean products sent to review | 13 | 1 |

- **Model for everything invented a size.** It added XXL to all three colors of Fjordline's merino polo, which is only made in S to XL. It passed them with confidence 80 to 90. The hybrid reads that table with code and cannot do this.
- **Hybrid: 18 products had origin "Made in Turkey" where the field should hold "Turkey".** It copied the sentence. A formatting bug, now removed in code. Rescoring the saved output with that fix gives 163 fully right and 11 passed with something wrong.
- **The style guide caused new mistakes.** It said polos are T-Shirts, so knitted merino polos moved out of Knitwear, and ribbed knit tops followed. Rule reworded.

Scores on these products are optimistic, because the guide was written after reading their misses.

**Idempotency on the real store.** Sending 3 products a second time gave "updated 3, created 0".

## Blind test 1

**Dec 22.** Avantika edited 6 lines of Brightwell's CSV without saying what she changed. 1 run each.

| | Model for everything | Hybrid |
|---|---|---|
| Her mistakes caught | 4/4 | 0/4 |
| Brightwell products in the output | 18/18 | 3/18 |

**The hybrid lost 15 products without any warning.** One line had an opening quote and no closing quote. Python's CSV reader treated the rest of the file as part of that one cell. No check compared the number of lines in the file with the number of products that came out. The model-only version read the raw rows and explained the broken quote.

She labelled two more edits as harmless that also changed the price (27.50 to 0.2750, and 23.00 to 2.300). The model flagged both. Counting them as mistakes gives 6/6 against 1/6.

**Fixed after this run.** A line that cannot be read, or has the wrong number of cells, is now kept as an unreadable row and sent to a person, and the lines after it are read normally. Any rerun on this file is no longer blind.

**Blind test 1, rerun after the fix.** Hybrid 4/4, model for everything 4/4. Not blind any more, so this only shows the fix works.

## Full pipeline with the reworded style guide

**Dec 22.** Hybrid, 200 products, 1 run, $0.0397 including suggested fixes for the review queue. Saved in `results/pipeline_dec22.json`.

- 166/200 fully right with no person needed. 8 of the 174 products that passed had a wrong category or color. No wrong price, size or fiber.
- 25/25 planted problems caught, 1 clean product sent to review.
- 4 of the 9 misses are the ribbed vest top, now filed as Knitwear. The reworded guide says "ribbed knit tops" are Knitwear, and the model stretched that to a ribbed jersey vest. Each guide edit has fixed some products and moved others.
- Sent to Shopify again: created 0, updated 174, failed 0.

Still optimistic, because the guide was written from misses on these same products.

Known gap: the sage slip dress (LX204-SAG) was a draft from run 1 and now needs review, but its old draft is still in the store. Nothing withdraws a draft when a later run changes its mind.

## Review page, first real use

**Dec 22.** Avantika used it on the real database and store: fixed one product, approved one.

- The count looked stuck and the page was slow. Every click opened a new database connection and downloaded the whole catalog again. Now connections are reused, the page updates only what changed, and buttons say Saving or Publishing.
- The model suggested a missing price from the other colors and told the person to confirm it, but one click accepted it. Missing, unusual or edited prices now need a "supplier has confirmed" tick, checked on the server and saved in the trace.

## Change request: country of origin and care become required

**Dec 22.** 102 of 200 products lack one or both, because five suppliers (S02, S03, S05, S07, S09) never state them.

- Obvious fix, rejected: flag every product. The review queue goes from 26 to 113, all asking the same question.
- Built instead: products stay as drafts and cannot be approved until complete. The page groups the gaps into one message per supplier, and one answer fills every color of a style. In the store that is 5 messages and 33 styles.
- A supplier's answer survives when the same product arrives again in a later file. Running `process.py --fresh` still wipes everything.
- "See label" is refused as an answer.

Not measured: how long this takes a person, and whether care or origin ever differs between colors of one style. The page assumes it does not.

Approving sets a product to Active in Shopify but adds it to no sales channel (Shopify shows Channels: 0), so shoppers cannot see it yet. The page used to say "live", which was wrong.

## Before the final runs

**Dec 23.** Changes since the last scored run. No prompt and no style guide wording changed.

- **Files that arrive again.** Processing the corrected Ilex file would have sent all 18 products again and left its two old review items open. Rows are now compared with what the supplier sent before: 3 changed, 15 left alone, old items closed.
- **Held products.** If a newer file has a problem with a product, the older draft cannot be approved until a person settles it.
- **Abandoned drafts.** `tidy_store.py` lists drafts in Shopify that the catalog no longer has and asks before archiving them.
- **Skipped products.** In emails, codes that appear in the text but not in the output now go to a person. A color listed without its own code can still be dropped unnoticed.
- **36 new products** in `data/new_products/`, written after the style guide was frozen and committed with their key before any run. The author had already seen the earlier misses, so they are new to the system but not chosen by an outsider.
- **Scoring is redone from saved output.** Corrections to the answer key apply to every saved run without calling the model again.

## Final runs

**Dec 23.** Haiku 5.5, same prompts and style guide for both, 3 runs each, $0.28 in total. The new products and their key were committed before the first run (81a22e0). The answer keys had not been checked by a person yet. Tables are in the README.

- **200 products:** fully right without a person, hybrid 162 (160 to 165), model for everything 153 (150 to 155). Passed with something wrong, 12.7 against 13.3, which is a tie.
- **36 new products:** hybrid 34.3 (34 to 35), model 28 (25 to 31).
- **The model invented a size again.** XXL on all three colors of FJ-02 in 2 of 3 runs, the same mistake as in the earlier style guide run. The hybrid passed no wrong price, size or fiber in any run.
- **Most hybrid mistakes repeat.** 9 products were wrong in all 3 runs: the four ribbed vests, and five near colors such as Tan as Beige and Terracotta as Brown.
- **The same rule failed on new products.** The ribbed tank was filed as Knitwear in 2 of 3 hybrid runs and all 3 model runs. "Ribbed knit tops are Knitwear" is too broad, because ribbed jersey is not knitwear. Left unfixed, because changing the guide now would use up the new products as a fair test.
- **Reviews by the model alone** were mostly questions about things the file does not say, such as woven or jersey. Some are fair questions, so counting them all as false alarms is a little harsh.
- **Confidence is useful for ranking.** 0 of 111 products at 90 or above were wrong, and 24 of 103 under 70. Sending everything under 75 to a person would add 51 reviews per run and catch 9.7 of 12.7 mistakes.

## Answer key review

**Dec 23, after the final runs.** Avantika reviewed the category and color answers for all 90 styles (72 in the main set, 18 new) without being shown which ones the system disagreed with. She changed none, so no score changed. Sizes, prices and fibers follow fixed rules and were not part of this review.
