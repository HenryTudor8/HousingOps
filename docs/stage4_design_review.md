# Stage 4 design acceptance: Operational Register

Design direction approved: architectural operationalism, editorial hierarchy,
spatial and chronological representation, native Streamlit interactions.

## Implementation review

| Page | Composition |
| --- | --- |
| 01 Current conditions | Inventory briefing, coverage exceptions, dated vacancy outlook |
| 02 Bed availability | Building-by-date register and vacancy trajectories |
| 03 RA coverage | Schematic floor matrix; labeled coverage gaps |
| 04 Mobility Engine | Request conditions, ranked candidates, assignment transition, approval and audit inspection |
| 05 Request register | Status counts, filter/search toolbar, records and CRUD forms |
| 06 RA assignment register | Effective-dated schedule, assignment records and edit forms |
| 07 Demand and eligible supply | Paired horizontal comparisons and pressure register |
| 08 Historical occupancy | Chronological observed totals and property detail |

The graphics use existing query records. No diagram claims actual floor-plan
geometry; the transfer boundary is schematic, not a scaled timeline.
Overview queries are separate snapshots. Candidate supply is not a
simultaneous allocation solution. Historical totals are not current occupancy.
No database migration, new framework, remote fonts or extra packages are
introduced for the redesign.

## Regression and visual checks (execute locally)

Record actual results; this checklist is not proof of successful execution.

1. Pull SanBranch, restart Streamlit from the repository root, choose light
   theme if needed. Run the ordinary suite:
   `python -m pytest -v --tb=no` (expected 87 passed, 4 skipped).
2. Verify the separate, disposable Neon development branch and audit table.
   Run the four opt-in PostgreSQL integration tests if safe test fixtures are
   available. The fixtures use specific candidate beds; a previous manual
   approval may occupy one of them. Use a fresh populated child of the
   untouched baseline, apply sql/07_transfer_approval.sql there, and point
   the private dev URL there for this run. Never clear existing assignments
   merely to make tests pass. Restore the intended dev URL afterward.
3. Visit all eight pages. Change the reference date and verify that the
   summaries, charts and matrices update. Confirm text and values remain
   legible at narrow widths, tables have meaningful labels, and every chart
   has a useful axis/legend. Verify the historical term order and gaps.
4. In private development mode, test request creation, search, edit and delete
   using a disposable draft; RA assignment creation/update/deactivation
   and overlap rejection; demand comparison and no-match segments.
5. In Mobility Engine, inspect the already committed REQ_0002 audit record
   if available. Select a different pending request, preview a candidate,
   change selection and verify preview invalidation. Check that unconfirmed
   submission cannot write. For a disposable eligible case, approve once,
   verify the receipt, approved status, assignment split and audit record.
   Do not reuse an already approved request.
6. Set HOUSINGOPS_ENABLE_WRITES=0 and restart. All eight pages should remain
   readable, with no request/staffing write forms or transfer approval form.
   Restore private development mode only on a verified isolated branch.

## Design quality gate

- Housing-specific without branding: building inventories, floor matrix,
  assignment schedule and transfer boundary provide the identity.
- Distinct compositions: briefing, matrix, record queue, dossier, time series.
- Hierarchy: restrained headings, text annotations, alignment and fine rules.
- Economy: no decorative KPI-card grid; native forms and tables remain usable.
- Accessible meaning: labels accompany coverage and transaction status;
  native controls support keyboard use. Actual contrast, zoom and mobile
  behavior still need manual checks.
- Technical integrity: compare changed paths with pre-redesign commit
  d8c38fc. SQL, transaction service, data access, CRUD and tests should be
  unchanged. Verify the approval keys and rerun behavior locally.

The visual quality gate is complete only after the running application has
been inspected. Static code review alone cannot establish runtime behavior.
