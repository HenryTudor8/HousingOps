# HousingOps validation

## Local Python tests

Generate the public and synthetic CSVs first (see the root [README](../README.md)), then run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_public_data.py tests\test_synthetic_data.py -v
```

- `test_public_data.py`: 5 tests of historical counts, unique keys, references, nonnegative values, and published six-term totals.
- `test_synthetic_data.py`: 13 tests of seeded determinism, relationships, assignment overlaps, room-type/rate compatibility, request scenarios, RA gaps, and manifest output.

These Python tests validate generated datasets before loading. They are **not database constraint tests**.

## PostgreSQL integrity demonstrations

After loading the database, execute each statement in [`sql/06_integrity_tests.sql`](../sql/06_integrity_tests.sql) **individually** in a SQL Editor.

| Invalid operation | Expected PostgreSQL outcome |
| --- | --- |
| Assignment with nonexistent `bed_id` | Rejected, SQLSTATE `23503` (foreign key) |
| Overlapping confirmed assignment | Rejected, SQLSTATE `23P01` (exclusion constraint) |
| Final SELECT | Both invalid test assignment IDs absent |

Neon screenshots are archived in [`docs/evidence/screenshots/`](../docs/evidence/README.md). Expected SQL errors are evidence that the constraints work.

## Post-Milestone 2 workflow tests

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_workflow.py tests\test_workflow_repository.py -v
```

These are offline, read-only preview and parameterized SQL contract tests. They do **not** execute an approval transaction. PostgreSQL transaction/rollback/concurrency tests are implemented separately.

## Final regression and integration runs

Run from the root after generating the data:

```powershell
Remove-Item Env:HOUSINGOPS_RUN_TRANSFER_INTEGRATION -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m compileall -q app
.\.venv\Scripts\python.exe -m pytest -v --tb=no
```

Recorded December 12 result on 7361d65: 87 passed, 4 skipped. The opt-in live tests were then run separately on a fresh populated child of the original baseline with migration 07 applied. Set its endpoint in the ignored local .env as HOUSINGOPS_DEV_DATABASE_URL, verify the exact branch in Neon, and enable local writes. Baseline DATABASE_URL must remain separate and must not contain the audit table.

```powershell
$env:HOUSINGOPS_RUN_TRANSFER_INTEGRATION="1"
.\.venv\Scripts\python.exe -m pytest tests/test_transfer_service_integration.py -v --tb=no
Remove-Item Env:HOUSINGOPS_RUN_TRANSFER_INTEGRATION
```

Recorded result: 4 passed in 9.88 s. Do not run these tests on the production baseline or either already-mutated demo/acceptance branch; fixed candidate beds may have been occupied by a prior approval. Use a fresh disposable branch for reruns. The browser acceptance checks are separate from the automated suite; see [final acceptance record](../docs/app_acceptance_checks.md).
