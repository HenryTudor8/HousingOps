# HousingOps application

Eight Streamlit views use the existing 16-table PostgreSQL schema. Operational
data is fictional; historical occupancy is public aggregate data.

## Run locally

From the repository root in PowerShell:

    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m streamlit run app/dashboard.py --server.address 127.0.0.1

Use the populated baseline Neon database URL in ignored .env for read-only mode.
Do not copy a connection string into GitHub or the report.

## Enable isolated development editing

In Neon, create a separate branch from the populated baseline (for example,
housingops-dev). Create or select a compute endpoint for that branch, then copy
its own connection URL. Verify the branch in the Neon console. Keep DATABASE_URL
pointing to the original baseline. Add these entries to the local .env:

    HOUSINGOPS_ENABLE_WRITES=1
    HOUSINGOPS_DEV_DATABASE_URL=<your separate Neon branch connection URL>

Restart Streamlit. In development mode **all application reads and writes**
use the development connection, including the dashboards. A matching baseline
host is rejected (including the pooled/direct variants). Distinct endpoint
hosts alone cannot prove distinct branches; verify this yourself in Neon.
Set HOUSINGOPS_ENABLE_WRITES=0 and restart to return to baseline reads.

This mode is for private local testing only; it is NOT authentication. Never
enable writes on public hosting. Use a dedicated SELECT-only role for a public
demo. Never expose database owner credentials. Rotate any previously exposed
password, even if the current template no longer contains it.

## Application workflows

- Overview, bed availability, RA coverage, matching and historical occupancy:
  existing read-only analytics. October 28, 2026 is the seed reference date.
- Request management: search/filter; create a synthetic draft or pending request;
  update move date, room type, budget, floor, ranked preferences and status;
  cancel; hard-delete app-created draft/cancelled requests only. Preferences
  are saved in the same transaction; deletion cascades via the existing FK.
- RA staffing management: add and edit coverage for existing synthetic RAs;
  deactivate or cancel assignments. PostgreSQL rejects overlapping active
  assignments for the same staff member.
- Demand and supply: count distinct pending requests and distinct eligible beds
  by preference building and room type, using full-stay vacancy and eligibility
  rules. A bed may serve multiple requests as a candidate; the report is not
  a simultaneous matching solution.
- Transfer preview: refresh request and candidate checks before showing proposed
  changes. Does not modify bed assignments or approve requests.

No schema migration is required. Atomic room-transfer approval, real concurrency
tests and SQL consistency review remain a separate workstream; see
[workflow handoff](../docs/workflow_handoff.md).

## Verification

Run from repository root:

    .\.venv\Scripts\python.exe -m pytest -v

See [application acceptance checks](../docs/app_acceptance_checks.md).
Offline tests alone do not prove the UI or live PostgreSQL transactions work.
