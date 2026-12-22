# Results log

Every scored run, in order, including the ones that were wrong.

## Column mapping

**Run 1, Dec 22.** 9 layouts, Haiku 5.5, 1 run, $0.0049. Scored 106/108 against the first mapping key.

- Ilex: used the Garment column for both description and department. Caught by the "column used twice" check.
- Aldine SS27: marked wrong on currency. The file never states a currency, so the key was unfair. The key also expected EU sizes for Aldine SS27 and euros for both Garrick files, none of which those files state.

**Changes before run 2.** The key now expects "unknown" for those four values. The prompt asks the model to report a currency or size system only if the file states it, and to leave department empty when it only appears in the product name. Missing values come from the retailer's supplier record, and a file that contradicts the record is flagged. The prompt was changed after seeing run 1 on these same files, so run 2 is not an independent test.

**Run 2, Dec 22.** Same 9 layouts, revised prompt and key, 1 run, $0.0051. Scored 108/108. The model answered "unknown" for all four unstated values. Garrick AW27: chose the dealer price over the retail price column, and the second price column was flagged for a person.

Open point: Casa Moretti states its country of origin in a footnote, not a column, so mapping alone cannot carry it. Extraction has to read the notes as well.
