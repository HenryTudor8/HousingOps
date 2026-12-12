# Room-change workflow and transaction handoff

## Implemented responsibilities

- The administrator UI and read-only preview were developed on SanBranch, led by Sanchit Kumar.
- Viswambhara Chinmaye Palaparthi contributed the transaction service, approval audit migration, service tests and live PostgreSQL integration tests on vispalapBranch (integration source commit 052cf54).
- Sanchit integrated the service and reviewed approval action, then coordinated local tests, interface redesign and acceptance review. Both teammates should verify individual contributions and describe their own work independently.

## From request to transaction

1. `app/mobility_context.py` retrieves pending request identity, ordered preferences and source assignment at the requested move date using read-only SQL.
2. `app/repository.py` obtains full-stay candidates from ranked preferences, date intervals, eligibility and budget.
3. `app/workflow_repository.py` reads the request and assignment snapshot; `app/workflow.py` builds a value-object preview without mutation.
4. The Mobility Engine requires a fresh preview and explicit confirmation, scoped to its nonce. Changing request, destination, stay end or workspace clears the old review. `app/transfer_actions.py` rejects unconfirmed, disabled-write, missing-migration and changed-preview cases before invoking the service.
5. `app/transfer_service.py` uses a single write transaction to lock and revalidate the pending request, resident, source assignment, destination and business conditions. The source end must equal the proposed stay end. It shortens the original assignment, creates the new one, changes the request to approved and inserts the audit row.
6. PostgreSQL commits all four changes together or rolls them back. Existing GiST exclusions prevent overlapping confirmed assignments for a bed or resident. A unique audit request key prevents repeated approvals from producing duplicate audit events.
7. The dashboard displays a committed receipt and persistent audit history on the migrated development branch.

```mermaid
flowchart TD
    A[Pending request and source dossier] --> B[Full-stay candidates]
    B --> C[Read-only preview]
    C --> D{Explicit confirmation}
    D -->|No| C
    D -->|Yes| E[Refresh and compare preview]
    E --> F[Lock and revalidate in transaction]
    F --> G[Shorten source and insert destination]
    G --> H[Approve request and insert audit]
    H --> I[Commit and display receipt]
    F -->|Invalid or conflict| J[Reject and roll back]
    G -->|Failure| J
    H -->|Failure| J
```

A preview is neither a lock nor a reservation. The service independently revalidates live business conditions under transaction locks; it does not implement a fully versioned compare-and-swap of every displayed field. The conservative workflow rejects absent/multiple source assignments, an assignment starting on the move date, stale candidates and invalid stay dates. Intervals are half-open, so the old end equals the new start without overlap.

## Testing and boundaries

The four PostgreSQL integration cases cover success, duplicate rejection, audit failure rollback and concurrent destination contention. The 87 offline cases include preview and approval guards. On December 12, all 91 passed in separate runs. Browser acceptance on the disposable test branch approved REQ_0006 and displayed matching receipt/history. Direct SQL inspection of those particular assignment rows was outside browser scope.

Apply migration 07 only to private development/test branches. Public baseline mode must use a SELECT-only role and no write controls. A local-demo-admin actor string is not authentication. See [architecture](architecture.md) and [acceptance checks](app_acceptance_checks.md).