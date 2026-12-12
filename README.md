# HousingOps

**DSCI-D 532 | Fall 2026 | Sanchit Kumar and Viswambhara Chinmaye Palaparthi**

HousingOps is a PostgreSQL and Streamlit decision-support demonstration for university housing administrators. Its eight workspaces combine date-aware inventory, RA coverage, ranked full-stay room-change matching, private administrative CRUD and atomic transfer approval, demand/supply analysis, and public historical occupancy.

**Final implementation:** 16 normalized baseline tables; 17 on migrated private development branches. The Operational Register interface and all existing automated tests were validated locally on December 12, 2026. Public read-only deployment was subsequently independently verified. Submission target: December 13, 2026.

## What is real and what is simulated?

- **Public historical data:** 25 N.C. A&T housing properties, 6 terms (Fall 2022 to Summer 2024), and 150 occupied-space observations from `Project Data.xlsx`, worksheet `Demographics`. These are **occupied-space counts**, not percentages, current vacancies, or resident-level data.
- **2026–27 illustrative operating data:** Reproducibly generated **fictional** room inventory, residents, assignments, RA floor rosters, and move requests. Default seed `532` and reference date `2026-10-28`. The example includes 4 halls, 13 floors, 78 rooms, 144 beds, 111 fictional residents, and 16 pending change requests. It does **not** represent actual university occupancy.
- **Supplemental published references:** Official building profiles, room styles, and housing rates, with source links and reconciliation notes in [data sources](docs/data_sources.md) and [synthetic methodology](docs/synthetic_data.md).

## Repository guide

| Path | Purpose |
| --- | --- |
| [`sql/`](sql/README.md) | Schema, verification, application queries, CRUD, integrity tests and approval audit migration |
| [`scripts/`](scripts/README.md) | Historical cleaning, seeded synthetic data generation, and PostgreSQL loading |
| [`tests/`](tests/README.md) | 91 offline and opt-in live PostgreSQL test cases |
| [`docs/schema_erd.md`](docs/schema_erd.md) | Implemented baseline and audit ERD, keys, and cardinalities |
| [`docs/data_sources.md`](docs/data_sources.md) | Public-data provenance and historical totals |
| [`docs/synthetic_data.md`](docs/synthetic_data.md) | Synthetic rules, source limitations, and test scenarios |
| [`docs/evidence/`](docs/evidence/README.md) | Exported query results and Neon screenshots |
| [`app/`](app/README.md) | Eight workspaces, local setup and guarded writes |
| [`data/`](data/README.md) | Source workbook and reproducible generated CSV locations |
| [`docs/project_roadmap.md`](docs/project_roadmap.md) | Development evolution and remaining delivery steps |

## Prerequisites

- Python **3.11**, standard Windows distribution (other compatible Python versions may work but were not the tested setup).
- PostgreSQL **17 or newer**, local or hosted (tested with **Neon PostgreSQL 18**).
- Access to the original **`Project Data.xlsx`** workbook used for Milestone 1. The original workbook is tracked at `data/raw/Project Data.xlsx` in the final merged repository; see [data instructions](data/README.md).
- A PostgreSQL connection URL with CREATE privileges, stored locally in `.env`.

## Reproduce the database on Windows (PowerShell)

Run all commands from the cloned HousingOps root folder.

**1. Install dependencies**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**2. Prepare public data**

Use the tracked course-approved N.C. A&T workbook at `data/raw/Project Data.xlsx`. Then:

```powershell
.\.venv\Scripts\python.exe scripts\clean_public_data.py
```

Expected: 25 properties, 6 terms, 150 observations; term totals 5,873 / 5,732 / 452 / 5,705 / 5,702 / 257 in chronological order.

**3. Generate fictional operational data**

```powershell
.\.venv\Scripts\python.exe scripts\generate_synthetic.py --seed 532 --as-of 2026-10-28
.\.venv\Scripts\python.exe -m pytest tests\test_public_data.py tests\test_synthetic_data.py -v
```

Expected: 13 synthetic CSVs plus a JSON manifest in `data/processed/synthetic/`; all pytest checks should pass.

**4. Create a fresh PostgreSQL schema**

On an **empty** PostgreSQL database, execute [`sql/01_schema.sql`](sql/01_schema.sql) in the Neon SQL Editor or a PostgreSQL client, followed by [`sql/01_verify_schema.sql`](sql/01_verify_schema.sql). This creates the 16 normalized tables, relationships, checks, and exclusion constraints. Do **not** use it as a migration script on a populated database.

**5. Configure the database connection privately**

Copy `.env.example` to `.env` and replace its placeholder with **your own** PostgreSQL URL:

```powershell
Copy-Item .env.example .env
```

Never commit `.env` or share a URL containing a password. The template itself contains no live credentials.

**6. Load and verify**

```powershell
.\.venv\Scripts\python.exe scripts\load_database.py
```

The loader checks all CSVs and relationships, verifies column compatibility, requires all destination tables to be empty, and inserts the 16 datasets **within one transaction**. Successful completion prints `Success: 16 tables loaded and verified. Transaction committed.` To repeat the import, use another **empty** database. A child of a populated Neon branch is not empty. Do not rerun the loader against the already populated database.

## Run the application queries

Run each statement within a multi-query file **separately** in the SQL Editor.

| Script | Question answered | Expected demonstration |
| --- | --- | --- |
| [`01_ra_coverage.sql`](sql/01_ra_coverage.sql) | Which floors lack active RAs on a specified date? | Cooper floor 3; Pride floor 2 |
| [`02_bed_availability.sql`](sql/02_bed_availability.sql) | Which beds are free today, +7, +14, +30 days, or for an entire stay? | Snapshot totals: 34, 39, 45, 49 |
| [`03_room_change_matching.sql`](sql/03_room_change_matching.sql) | Which available beds satisfy a request's preferences and budget? | `REQ_0001` / 2 / 3 / 4 yield 7 / 10 / 0 / 0 complete-stay matches |
| [`04_historical_occupancy.sql`](sql/04_historical_occupancy.sql) | How do public occupied-space totals vary by property and term? | Six source totals; 150 detailed observations |

- [`05_crud_demo.sql`](sql/05_crud_demo.sql): Execute numbered sections separately. Creates a **fictional test request** and ranked preference, reads them, updates `draft / $3,500` to `pending / $3,900`, then deletes both safely.
- [`06_integrity_tests.sql`](sql/06_integrity_tests.sql): Execute each invalid insert separately; **SQLSTATE 23503** (bad foreign key) and **23P01** (overlapping confirmed assignment) are the expected rejections, not failures of the project.
- [`docs/evidence/`](docs/evidence/README.md) contains representative outputs and screenshots from the Neon demonstration. SQL and Python source files, not screenshots alone, are the reproducible implementation.

## Database design and limitations

The normalized model separates properties, terms, observations, buildings, floors, rooms, beds, rates, residents, dated assignments, RA staffing, and ranked room-change preferences. Half-open date intervals `[start_date, end_date)` allow sequential occupancy but reject overlapping confirmed assignments for the same bed or resident using PostgreSQL GiST exclusion constraints.

Availability at one point in time does **not** guarantee full-stay availability. The room-change SQL checks the entire proposed stay ending `2027-05-15` (exclusive). Matching and preview queries make recommendations only. The separately confirmed approval service performs the source shortening, destination insertion, request approval and audit insertion in one transaction. The proposed stay end must equal the source assignment end. Locking, revalidation and database exclusion constraints protect against overlapping assignments. Local write opt-in is not authenticated user access.

No real student names, housing assignments, or RA rosters are included. Synthetic inventory is an intentionally partial demonstration, not institutional capacity. Historical term totals are not used to claim current vacancies or predictive accuracy.

## Attribution, AI use, and collaboration

Source URLs and data-reconciliation notes are in [`docs/data_sources.md`](docs/data_sources.md). The original workbook tracked on main is preserved; no independent public download URL for the exact source has been verified.

ChatGPT (OpenAI) assisted with schema/code drafting, Python generator and tests, SQL query examples, debugging, interface implementation/refinement, test planning, browser acceptance review and technical documentation. Sanchit executed the scripts in Neon and checked database counts, query outputs, CRUD before/after states, and expected constraint failures. Design decisions and responsibility remain with the team.

Milestone 2 implementation was led by **Sanchit Kumar**, following the team's ERD discussion with **Viswambhara Chinmaye Palaparthi**. Viswambhara contributed the transfer transaction service, audit migration and service/integration tests; Sanchit integrated the service into the administrator UI and coordinated local validation and design refinement. Verify individual contributions against commit history and personal work records. Each member writes their own individual report and contribution statement.

## Public demonstration

**[Launch HousingOps on Streamlit Community Cloud](https://housingops-d532.streamlit.app/)**

Independent cloud-browser acceptance on December 12, 2026 confirmed public access without authentication, all eight workspaces, baseline reconciliation, filters and read-only transfer preview. The hosted app deliberately does not expose mutations; the private local demonstration exercises CRUD and committed transfers on a separate migrated development branch. See [deployment verification](docs/deployment_verification.md).

## Run the final application

After populating the baseline and configuring the ignored local `.env`, launch from the repository root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/dashboard.py --server.address 127.0.0.1
```

The workspace index exposes eight routes:

| Campus | Administration | Analysis |
| --- | --- | --- |
| 01 Overview | 04 Mobility Engine | 07 Demand and supply |
| 02 Bed availability | 05 Request management | 08 Historical occupancy |
| 03 RA coverage | 06 RA staffing | |

Read-only is the default. For private local editing, create a separate Neon child of the **populated** baseline, apply [migration 07](sql/07_transfer_approval.sql) to that child, and configure its endpoint as `HOUSINGOPS_DEV_DATABASE_URL` with `HOUSINGOPS_ENABLE_WRITES=1`. All reads and writes then use that child. With writes disabled, reads intentionally return to `DATABASE_URL`. Never enable writes on a public deployment. Use a dedicated SELECT-only database role, not owner credentials. See [app guide](app/README.md) and [architecture](docs/architecture.md).

## Final verification

The tested implementation revision was `7361d65`. On December 12, the operator reported 87 offline tests passed and 4 live integration tests passed separately (9.88 seconds), with zero failures. Browser acceptance exercised 26 write-mode checks and eight read-only routes. The interface audit resolved all nine original high-priority interface findings. See [acceptance results](docs/app_acceptance_checks.md), [Stage 4B remediation](docs/stage4b_audit_remediation.md) and [testing guide](tests/README.md). These are scoped test results, not a claim of exhaustive security or accessibility validation.

The ordinary test command skips the four live tests by design:

```powershell
.\.venv\Scripts\python.exe -m compileall -q app
.\.venv\Scripts\python.exe -m pytest -v --tb=no
```

Run opt-in integration tests only on a separately verified disposable child of the untouched baseline with migration 07 applied. Do not rerun them on the demonstration database: existing approved transfers can occupy fixture beds.

## Delivery

- [Documentation index](docs/README.md)
- [Relational model](docs/schema_erd.md)
- [Workflow and transaction handoff](docs/workflow_handoff.md)
- [Development and delivery status](docs/project_roadmap.md)
- [Evidence index](docs/evidence/README.md)

The [public app](https://housingops-d532.streamlit.app/) is deployed and independently checked. The video URL remains a separate delivery item, to be supplied after recording and access verification. Local development is for fictional demonstration only. The application does not forecast actual demand or guarantee simultaneous matching across overlapping candidate sets. The individual graded report is separately authored by each teammate.
