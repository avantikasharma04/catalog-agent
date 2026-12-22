# Discovery brief: supplier catalog onboarding

The customer is fictional. Every number below is an assumption for the project, stated so the design has something concrete to aim at.

## Customer

Linea, a mid-size fashion retailer selling women's and men's clothing online through Shopify. About 1,500 active products. Two new collections a year.

## Why now

Shoppers increasingly find products through AI shopping assistants, and those assistants can only recommend products whose data they can read: clear category, color, size, fiber content and price. For Linea, messy catalog data is no longer just an internal annoyance. It makes products invisible to the channels where discovery is moving. Clean, structured product data is becoming revenue, not just hygiene.

## Users

- Two merchandising assistants who load new products into Shopify.
- One merchandising manager who approves products before they go live.

## The workflow today

1. A supplier emails a line sheet (Excel, CSV, PDF, or product details typed in the email).
2. An assistant opens it and works out what each column or phrase means for that supplier.
3. They copy each product into a spreadsheet template, row by row.
4. They convert sizes to US sizing, normalize colors and fiber content, and calculate retail price from wholesale.
5. They email the supplier about anything missing or unclear, and wait.
6. They paste the cleaned rows into Shopify and create size and color variants by hand.
7. The manager spot-checks a sample and publishes.

## Pain points

- About 200 new products per season from about 10 suppliers. Loading takes roughly 15 minutes per product, so about 50 hours of assistant time per season, spread over weeks.
- No two suppliers use the same format, and some change format between seasons.
- Errors reach the live store: wrong size runs, fiber content that doesn't add up, wrong prices. These cause returns and customer complaints.
- The knowledge of how to read each supplier's file lives in the assistants' heads.

## Systems

- Shopify (system of record for products).
- Email (where line sheets arrive).
- A shared spreadsheet of size conversions, color names and the markup rule.

## Constraints

- Nothing goes live in the store without a person's approval.
- The system must not silently change supplier data. Every change is either a rule the retailer set or a suggestion a person approves.
- Re-sending a file must not create duplicate products.
- Country of origin and care were optional at the start. Linea later made both required before a product can be approved.
- Why: US rules already require catalog and mail order textile listings to say made in USA, imported, or both (16 CFR 303.34). The EU is also preparing a digital product passport for clothing. Its required fields are not final, but care instructions are among those proposed.

## Success metrics

- Field accuracy on a hand-checked set of products.
- Share of products that need no edits before approval (straight-through rate).
- False approvals: wrong values that would have gone live. Target: zero on prices and sizes.
- Planted problems caught by the review queue (exception recall).
- Time and cost per product, compared with about 15 minutes by hand.

## Out of scope

- Product images.
- Writing to a real store. All work uses a free Shopify development store.
- Ordering, inventory and fulfillment.
