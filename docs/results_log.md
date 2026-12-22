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
