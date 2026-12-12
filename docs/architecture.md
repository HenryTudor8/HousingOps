# HousingOps system architecture

## Components and data flow

```mermaid
flowchart TD
    W[Historical workbook: Demographics] --> E[Python historical ETL]
    E --> H[3 historical CSVs]
    H --> S[Seeded fictional generator]
    S --> C[13 operational CSVs and manifest]
    H --> L[Validated transactional loader]
    C --> L
    L --> P[(Neon production baseline: 16 tables)]
    P --> D[(housingops-dev: 17 tables)]
    P --> T[(housingops-final-test: 17 tables)]
    U[Streamlit Operational Register] --> R[Read-only parameterized repository]
    R --> M{Write mode enabled?}
    M -->|No| P
    M -->|Private demo| D
    M -->|Isolated test| T
    U --> A[Validated administrative actions]
    A --> B[Transactional CRUD and transfer service]
    B -->|Private demo| D
    B -->|Isolated test| T
```

- **Data:** source aggregate counts are historical observations; all operating records are fictional. Generator seed 532 and reference date 2026-10-28 make the baseline reproducible.
- **Database:** normalized relational design; primary/foreign keys, checks, partial unique and exclusion constraints. Migration 07 adds audit history only on writable branches.
- **Data access:** `repository.fetch_all` opens a read-only PostgreSQL transaction per query and binds parameters. The admin and transfer service use separate validated write cursors and transactions. No persistent application views are required.
- **Application:** Python 3.11, Streamlit, pandas and Plotly. Eight routes organized in Campus, Administration and Analysis. Pure logic and validation helpers separate presentation from business rules. The dossier adds SELECT-only context.
- **Branch routing:** with HOUSINGOPS_ENABLE_WRITES=0, all reads use DATABASE_URL. With 1, all reads and writes use HOUSINGOPS_DEV_DATABASE_URL. The endpoint guard rejects equivalent baseline/dev Neon hosts, but the operator must verify actual branch identity in Neon. Changing modes can intentionally change the dataset.

## Deployment boundary

Local private demo: loopback Streamlit server, distinct migrated development endpoint, explicit write opt-in. Final-test is a disposable populated child of the original baseline, not a clone of the already modified demo branch. Preserve both until evidence is collected.

Public demo: host the same application with writes disabled and a dedicated SELECT-only login on the baseline. Use hosting secrets/environment configuration; never commit .env or .streamlit/secrets.toml. Do not expose owner credentials or private development endpoints. Verify effective database privileges and all eight routes in an independent session before sharing the public URL. Deployment is not yet verified at the Stage 6 documentation checkpoint.

## Limitations

No actual resident data, authentication or production authorization system. The development actor label is not identity verification. A date snapshot is not a full-stay availability guarantee; preview is not a reservation. Distinct candidate-bed counts do not establish simultaneous feasible allocation. Historical counts do not measure current capacity or predict occupancy. Database reads for separate dashboard sections are separate snapshots. No claim of full accessibility, security penetration testing or production scalability.