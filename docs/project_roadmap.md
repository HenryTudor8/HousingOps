# HousingOps development and delivery record

## Evolution

| Increment | Implemented outcome |
| --- | --- |
| Milestone 1 | Housing capacity, RA coverage and room-change decision-support proposal; provisional relational design |
| Milestone 2 | 16-table schema, deterministic data pipeline, SQL analytics, CRUD and integrity demonstrations |
| Application development | Streamlit analytics, guarded request CRUD and RA staffing, demand/supply register, read-only transfer preview |
| Transaction integration | Partner's transfer service, audit migration and integration tests; reviewed approval and receipt UI |
| Stage 4A / 4B | Operational Register interface and remediation of browser audit findings |
| Stage 5 | 87 offline and four opt-in live integration tests passed; 26 write-mode browser checks and eight read-only routes passed, with scoped limitations |
| Stage 6 | Documentation reconciliation, merge into main (79346f7), and operator-reported post-merge regression: 87 passed, four intentionally skipped |
| Stage 7 | Public read-only Streamlit deployment and independent unauthenticated eight-workspace acceptance; pass with limitations |

## Baseline checks

On the seed reference date 2026-10-28: 144 modeled beds, 110 occupied, 34 vacant; vacancy checkpoints 34/39/45/49; 11 of 13 floors covered; Cooper 3 and Pride 2 uncovered; first four requests 7/10/0/0 full-stay matches. Historical totals: 5873/5732/452/5705/5702/257. Private development/test data may differ after mutations.

## Remaining delivery work

Archive sanitized evidence, independently author individual reports and record a 3–5 minute accessible demonstration with both contributors. The public read-only app is available at https://housingops-d532.streamlit.app/. Demonstrate write workflows on the private local application; ensure this split satisfies the instructor's requirements. Submission and video access verification remain outstanding.

## Deferred enhancements

Authenticated administrator roles, complete authorization enforcement, full accessibility review, contextual links, responsive polish, detailed per-condition match exclusion diagnostics, simultaneous allocation optimization and predictive models remain potential extensions. The current demand report is candidate-set analysis, not an actual forecast or reservation system. Do not use actual student records.

See [architecture](architecture.md), [acceptance checks](app_acceptance_checks.md), [Stage 4B](stage4b_audit_remediation.md) and [workflow handoff](workflow_handoff.md).