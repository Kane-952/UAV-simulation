# Working meetings and handoffs

These are prepared agendas and follow-up tools. Each decision stays linked to a test, issue or delivery dependency. No attendee or approval is assumed.

## Internal integration sync, 15 minutes

| Time | Lead role | Question | Record |
|---|---|---|---|
| 0–3 min | Program | Which handoff moved since the last update? | Open [actions](../program/actions.csv) with due trigger |
| 3–8 min | Software and QA | Can the new reader reject a mismatched run and accept zero detections? | I03 and [tests](../tests/test_inspection.py) |
| 8–12 min | Vision and Data | What happens to the three disputed candidates? | D05, label review owner and next test input |
| 12–15 min | Integration | Can W05 and W06 run concurrently? | A01, named capacity and updated review day |

**Pre-read** — [Status](program.md), [change impact](../reports/change_impact.csv), [acceptance results](../reports/qualification.csv). Ask the meeting owner to circulate the updated list after the review. Record actual agreement, dissent and hold conditions separately.

## External technical call, 20 minutes

Choose the [full system RFQ](../sourcing/aircraft-rfq.md) for a supported assembly or the [battery RFQ](../sourcing/request.md) for the 460 mm design. The first five minutes confirm exact part number and revision. Use ten minutes for installed weight, connector evidence, quote validity, minimum quantity and domestic arrival. Reserve five minutes for the supplier's promised documents and the buyer's next check. If a response gives only a family price, leave the selected SKU open.

## Decision review, 25 minutes

Review W05 label exceptions before W07 paired results. QA identifies any newly missed confirmed vehicles. Integration checks all three station IDs and abnormal exits. The program owner records keep, revise or defer with the exact version and the next review trigger. A missing owner or missing evidence keeps the affected action open.

## Minute-taking and escalation

Save a dated copy of [the meeting form](../program/meeting-form.md). Link each action to one role, an expected artifact and a due date or event. Close actions against an observable result. If a P0 compromises the run identity or return verdict, stop the affected acceptance decision, isolate the relevant input and rerun the failing case. If a supplier or reviewer misses the agreed window, show the schedule impact and proposed resequencing at the next sync.
