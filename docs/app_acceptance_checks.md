# Final application acceptance record

**Tested implementation:** SanBranch 7361d65, December 12, 2026. This technical record summarizes the operator's terminal output and the supplied browser audit/acceptance reports. It is not the individual graded report.

## Automated tests

| Run | Result |
| --- | --- |
| Git branch/revision and clean working tree | SanBranch, 7361d65; verified by operator |
| compileall app | No errors reported |
| Ordinary pytest | 87 passed; 4 intentionally skipped |
| Opt-in PostgreSQL integration on housingops-final-test | 4 passed in 9.88 s |
| Distinct existing test cases | 91 passed across the two runs, zero reported failures |

Live cases: successful approval, duplicate rejection, audit insertion failure rollback, concurrent approvals cannot share a destination. Offline guards include unconfirmed and changed-preview rejection, missing migration, disabled writes, and source/stay-end mismatch.

## Interface acceptance

First audit identified 44 findings, nine high priority. Stage 4B verification recorded 27 resolved, 15 partial, 2 unresolved, no original regression; all nine high-priority symptoms passed. Three viewport sizes and all eight routes were checked. Remaining refresh lag, navigation reset, spacing and responsive details do not justify reopening design.

## Browser functional acceptance

Disposable test branch was created from the populated production baseline, migrated and verified by the operator before writes.

| Group | Result | Representative observed evidence |
| --- | --- | --- |
| Request CRUD (8) | 8/8 | Created REQ_APP_28a5e17c28b04d30a7ab769fd64ca50e; $3900 to $4125, any floor to 2; verified persistence; rejected unchecked deletion; deleted confirmed draft |
| RA staffing (7) | 7/7 | Created SFA_APP_05f71fc77b954f4791a87439e93c16ba; RA_001, Cooper floor 3, 2027-05-15 to 2027-06-14 exclusive; coverage 0 to 1 floor; rejected overlapping assignment; deactivated, coverage returned to 0 |
| Mobility (11) | 11/11 | REQ_0003 zero candidates; REQ_0006 preview invalidated after destination change; fresh confirmation; approval receipt, approved request, one visible audit entry |
| Read-only (8) | 8/8 | All eight routes accessible; no mutation controls; baseline restored by disabling writes |

### Committed transfer observed on housingops-final-test

REQ_0006 / RES_0087: ASG_0087, BED_0113 (Blair F03 room 306) shortened to 2026-11-04; ASG_XFER_2f8d11069a9b47709f60c2294b7dcc9e, BED_0104 (Blair F02 room 206) begins 2026-11-04 and ends 2027-05-15 exclusive. Semester rate $3283; budget $3783; preference 1. Displayed approval actor local-demo-admin and time 2026-12-12 18:52 GMT. Pending count fell 16 to 15; approved rose 0 to 1. This is separate from REQ_0002 previously approved in housingops-dev.

### Interpretation and limitations

Read-only mode deliberately routes to DATABASE_URL rather than the private dev URL (verified repository.py source). REQ_0006 is therefore pending in the unchanged baseline; this is not evidence of rollback. Browser receipt/history corroborate the operation but are not independent SQL inspection of stored intervals or audit uniqueness. Live integration tests cover rollback and concurrency separately. No adversarial authorization or full accessibility audit was performed; local write mode is not authentication.

The operator supplied HousingOps-Audit.md, HousingOps-Audit-Verification.md, HousingOps-Functional-Acceptance.md and HousingOps-Acceptance-Evidence ZIP. Preserve the original logs and sanitized screenshots for final evidence collection. This summary records their reported outcomes; the original final browser evidence is not archived by this documentation change.

## Post-merge and hosted verification

The operator confirmed 87 tests passed and four opt-in cases skipped after synchronizing main at 79346f7. The hosted application then passed eight of eight read-only route checks in a separate unauthenticated cloud browser, with no observed blocking defects. See [deployment verification](deployment_verification.md) for scope and evidence limitations.

## Future regression guidance

Verify clean checkout, dependencies, source workbook and generated CSVs; run compilation and ordinary pytest. Confirm local launch and all eight routes. Use a distinct disposable migrated branch for any new live writes. Reverify public SELECT-only role, read-only mode and independent access if hosting configuration changes. Do not rerun fixture-based live tests on the existing demo or mutated final-test branch. See [test guide](../tests/README.md) and [architecture](architecture.md).