# Public deployment verification

Public URL: https://housingops-d532.streamlit.app/

**Verdict: Pass with limitations for the intended read-only scope.** Independent cloud-browser acceptance, December 12, 2026, 2:53–3:00 PM EST, separate unauthenticated session. The operator supplied the original HousingOps-Deployment-Verification.md and HousingOps-Screenshot-Evidence.zip. The operator separately confirmed creation and permission checks of the restricted reader role. No credentials are recorded here.

## Configuration

Streamlit Community Cloud; repository main; entry point app/dashboard.py; operator-selected Python 3.11; baseline DATABASE_URL configured with a restricted reader role; HOUSINGOPS_ENABLE_WRITES=0. These settings are operator-reported, not independently inspected by the browser assessor. The merged application revision 79346f7 preserves the tested code from 7361d65. Post-merge ordinary pytest: operator reported 87 passed, four opt-in cases skipped.

## Observations

| Workspace | Result |
| --- | --- |
| Overview | 110/144 occupied, 34 available, 76.4%; global date change and restore |
| Bed availability | 34/39/45/49 checkpoints; Holland trajectory filter and chart hover |
| RA coverage | 11/13 covered; Cooper 3 and Pride 2 gaps; table search |
| Mobility Engine | 16 pending; REQ_0002, ten eligible beds, read-only preview from BED_0086 to BED_0115; no commit |
| Request management | 16 pending, zero approved; search and status empty state |
| RA staffing | 11 active assignments; building filter and Gantt |
| Demand and supply | Five of seven segments pressured, one unmatched request; stay-end control |
| Historical occupancy | 5873/5732/452/5705/5702/257 occupied spaces; 25 properties; property filter |

All eight routes loaded, with no authentication prompt, observed connection-error banners or administrative mutation controls. Reference date restored to 2026-10-28. No mutations were attempted. The source implementation's repository.fetch_all connects using psycopg and sets a read-only transaction; the browser assessment alone does not independently prove the actual cloud connection endpoint, role grants or freshness.

## Limitations and evidence

Transient prior content during reruns, reported retained preview date after stay-end change in read-only mode, clipped tooltips, raw detail formatting and singular/plural text are minor observed findings. They do not block the intended public read-only workflow. Console, mobile, screen-reader and CSV download checks were not performed. No public write paths were exercised or are intended. Private local write-mode acceptance and transaction integration are recorded separately in app_acceptance_checks.md. This is not a production authorization/security certification or a claim that the course requires only read-only public access.

The supplied ZIP contains one top-of-workspace PNG for each route, rendered from original one-page PDF browser captures. Below-fold interactions are documented in the supplied report; those interactions are not all visible in the captures. Preserve the source report and archive during evidence collection. Public access was verified at the stated time; recheck the URL immediately before submission.