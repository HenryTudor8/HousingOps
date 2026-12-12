# Stage 4B: audit remediation and verification

Source: HousingOps-Audit.md, live browser audit dated December 12, 2026.

## Implemented changes (runtime retest required)

- B01: edit/delete targets restricted to filtered records, explicit selection, invalid targets cleared. No edit for empty results.
- B02/B03/B06: chart legends below plotting area, extra margins, full-width inventory chart, exact checkpoint matrix and date ticks.
- B04/S01/S02: native top-of-page workspace selector replaces the permanent sidebar. Navigation from the top reduces scroll and drawer issues; automatic scroll/focus reset is not guaranteed.
- B05/B07: toolbar clearance and singular/plural candidate wording.
- M01/M04: confirmation outside form enables the approval button only when checked; nonce scopes confirmation to a reviewed preview. Specific request, resident, source, destination, date and rate restated. Backend validation unchanged.
- M02/M05/M06/M07/M08/M09/M10/M11/M12: read-only dossier data, searchable pending cases, retained case ID, source assignment at move date, end-date rule, actual constraints, readable candidate selector with rate, explained ranks, stacked proposed changes, history below active workflow and readable audit time.
- S03/S05/S06/S08: stronger label contrast, reference-day wording, compact records and explicit date/location notation where most important.
- P01/P03/P04: briefing outlook first, full-width inventory, exact checkpoint matrix and hall isolation.
- P05/P06: explicit coverage rule; matrix preserved.
- P07/P08: visible request detail, empty status filter means all, global totals labeled.
- P10/P11/P12: staffing chart reference line, modeled floor categories, gap notices, building/status filters and contextual selection labels.
- P13/P14: exception-first demand ordering, unmatched vs aggregate gap explanation, numeric bar labels.
- P15/P16/P17: historical scope before chart, shorter axis labels, simplified default term register and accurate property history heading.

## Deferred or partial

Automatic route focus/scroll restoration, contextual links across workspaces, Streamlit chrome removal, pinned table identifiers, fully consistent date/floor formats, reorderable preference controls, explicit Any floor widget, compressed staffing schedule, second property comparison and same-season changes are not fully implemented. Exact responsive chart and table behavior must be verified. No fabricated diagnostic counts.

## Verification

Run compileall and ordinary pytest (expected 87 passed, 4 skipped), then inspect all eight pages at 1366x900, 806x687 and 390x844. Test queue single/no hit and excluded targets; confirm no unrelated edit/delete action. Test zero/one/two candidates, switch request/bed/dates and navigate away/back, rebuild preview, check disabled approval until confirmation and no stale confirmation. Do not approve or delete in a read-only browser audit. Verify the existing REQ_0002 audit. Confirm legends do not obscure data, all critical details fit, coverage and historical counts remain accurate, and all pages remain reachable.

Run live PostgreSQL tests separately on a disposable, populated child branch with migration 07 applied and baseline unchanged; never reuse the occupied fixture bed or delete existing evidence. The ordinary test suite intentionally skips these four tests.

No schema migration, changes to transaction rules, or new dependencies are required. The new mobility context module only calls the existing read-only fetch helper. The new UI is not authentication.
