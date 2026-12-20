# Battery sourcing review

**Current status · Three catalog candidates, no domestic quote.** The [price references](../evidence/catalog.json) capture web observations from 4 October 2026. The selected battery had a €54.99 page price. The three USD entries are a board reference and two family prices. Leave landed cost blank until comparable quotations arrive.

## Draft request for quotation

Subject — Technical confirmation and domestic supply terms for a 4S inspection payload project

Please quote one pack per candidate, clearly identifying the exact SKU and revision. Include the nominal voltage, capacity, connector and polarity drawing, pack dimensions, maximum mass with leads and any required adapter, and documentation for the intended use. For GNB45004S110A, please resolve the XT60 / XT90 discrepancy.

Please include quote ID, issue and expiry dates, tax-inclusive CNY unit price, freight per order, minimum pack quantity, domestic delivery availability and calendar days to receipt after order. Please list alternatives separately with a revision-specific specification. No order is implied.

## Local comparison

Keep responses under the ignored `local/` directory. Copy [rfq.csv](rfq.csv) there, preserving SKU order and column names. Every response requires both reference fields. Use ISO dates, literal YES or NO for domestic delivery and a numeric zero for free freight. Enter incremental connector and adapter weight in the installed pack mass only once. Leave unanswered fields empty.

```bash
python -m qualification.quotes sourcing/rfq.csv --as-of 2026-12-19
```

For an actual review, substitute `local/rfq.csv`, the proposed order date and an optional `--need-by YYYY-MM-DD`. The program checks date validity, domestic delivery, MOQ, installed mass, connector and design limits. Cost covers MOQ × tax-inclusive unit price plus freight. Projected arrival uses calendar days from the review date. A complete offer advances to engineering review. Purchasing and physical qualification are separate decisions.

| Workstream | Evidence needed before a substitution |
|---|---|
| Sourcing | Valid quotation and domestic delivery commitment |
| Mechanical | Installed mass, envelope and mounting clearance |
| Electrical | Connector revision, polarity and interface compatibility |
| QA | Revised BOM and sizing results, then hardware verification when scheduled |

[Candidate comparison](../reports/batteries.csv) · [Mass model](../docs/design.md) · [Issue I07](../program/issues.csv)
