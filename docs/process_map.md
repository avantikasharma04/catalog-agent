# Process map: supplier line sheet to live product

Every step of today's manual process, sorted into four buckets.

- **Delete:** the step only exists because data arrives messy. A good system removes it.
- **Code:** a fixed rule, no judgment.
- **LLM:** needs judgment about language or layout.
- **Human:** risky or uncertain; a person decides.

## Today (manual)

| # | Step | Who does it | Bucket after redesign |
|---|---|---|---|
| 1 | Open the supplier's file and work out its layout | Assistant | LLM proposes a column mapping; human approves it once per supplier |
| 2 | Retype each product into the template spreadsheet | Assistant | Delete |
| 3 | Work out the category from the product name | Assistant | LLM, from the fixed category list |
| 4 | Turn the supplier's color name into a color family | Assistant | LLM, from the fixed color list |
| 5 | Convert sizes to US sizing | Assistant | Code, from `sizes.json` |
| 6 | Expand fiber abbreviations and check they add to 100% | Assistant | LLM reads the text; code expands abbreviations and checks the sum |
| 7 | Convert currency and apply the markup | Assistant | Code, from `pricing.json` |
| 8 | Write a clean product title | Assistant | LLM |
| 9 | Spot missing or impossible values | Assistant, often missed | Code validation |
| 10 | Email the supplier and wait | Assistant | Human, only for items in the review queue |
| 11 | Check whether the product already exists | Assistant, often missed | Code, keyed by supplier and supplier SKU |
| 12 | Paste into Shopify and create size variants by hand | Assistant | Code, through the Admin API, as a draft |
| 13 | Spot-check and publish | Manager | Human approves; code publishes |

## After the redesign

1. File arrives. Code parses it.
2. New supplier: LLM proposes a column mapping, human approves once, mapping is saved and versioned.
3. LLM extracts the judgment fields; code fills the rule-based fields.
4. Code validates everything.
5. Clean products go to Shopify as drafts. Failures go to the review queue with a reason and a suggested fix.
6. Details a supplier never sent are grouped into one message per supplier.
7. Human approves drafts and resolves queue items. Code marks them Active.

## Counts

| Bucket | Steps |
|---|---|
| Delete | 1 (step 2) |
| Code | 6 (steps 5, 7, 9, 11, 12, and the checks in 6) |
| LLM | 5 (steps 1, 3, 4, 6, 8) |
| Human | 3 (approving mappings, the review queue, final approval) |
