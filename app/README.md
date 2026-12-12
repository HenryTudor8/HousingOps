# HousingOps application

Eight Streamlit views use the 16-table baseline schema, plus the approval audit table in development. Operational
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
  changes. The preview itself does not write. The proposed stay end must match
  the existing source assignment end.
- Transfer approval: first run sql/07_transfer_approval.sql on the isolated
  development branch only. Select a pending request and candidate in the Mobility Engine, build a preview, confirm and approve. The service commits the source
  assignment update, new assignment, request status and audit together.
  A receipt and recent audit history appear in the matching page.
  The actor label is fictional, not authenticated. The preview is refreshed
  before approval; the backend revalidates eligibility under transaction locks,
  rather than implementing a versioned compare-and-swap of the reviewed snapshot.

Opt-in integration tests require a fresh disposable child of the populated baseline with the audit migration applied and a baseline without the audit table. Do not run against a branch with prior approved transfers that may occupy fixture beds.

    $env:HOUSINGOPS_RUN_TRANSFER_INTEGRATION="1"
    .\.venv\Scripts\python.exe -m pytest tests/test_transfer_service_integration.py -v --tb=no
    Remove-Item Env:HOUSINGOPS_RUN_TRANSFER_INTEGRATION

## Verification

Run from repository root:

    .\.venv\Scripts\python.exe -m pytest -v

See [application acceptance checks](../docs/app_acceptance_checks.md).
Offline tests alone do not prove the UI or live PostgreSQL transactions work.


## Operational Register (Stage 4)

The eight pages are grouped into Campus, Administration and Analysis. The
presentation-only helpers in app/presentation.py and the light theme in
.streamlit/config.toml provide consistent editorial hierarchy, fine rules,
legible tables, and data-driven spatial and chronological graphics. Native
Streamlit forms remain the source of all interactions. No schema changes are needed for this redesign. Stage 4B adds a SELECT-only dossier query and a compact workspace selector. Restart Streamlit from the repository
root to load the theme. Select the light theme in Streamlit settings if a
previous browser theme preference overrides it.

See [design acceptance and regression checks](../docs/stage4_design_review.md)
before recording the final demo.

The final tested revision is 7361d65; see [acceptance results](../docs/app_acceptance_checks.md) and [architecture](../docs/architecture.md). Public deployment remains a separate verification step.
