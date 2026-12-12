"""Review and approve fictional room changes using the existing transaction service."""
from app import repository, workflow_repository, transfer_service
from app.workflow import TransferPreflightError, build_transfer_preview

ACADEMIC_YEAR = "2026-27"
DEMO_ACTOR = "local-demo-admin"


def refresh_preview(request_id, destination_bed_id, stay_end):
    current = workflow_repository.request_context_for_preview(request_id)
    if current is None or current["status"] != "pending":
        raise TransferPreflightError("The request is no longer pending. Refresh the selection.")
    if current["desired_move_date"] >= stay_end:
        raise TransferPreflightError("The request date changed or the stay is invalid.")
    candidates = repository.matching_beds(request_id, current["desired_move_date"], stay_end)
    candidate = next((row for row in candidates if row["bed_id"] == destination_bed_id), None)
    if candidate is None:
        raise TransferPreflightError("The destination is no longer eligible. Refresh the selection.")
    assignments = workflow_repository.resident_assignments_for_preview(request_id, stay_end)
    preview = build_transfer_preview(current, candidate, candidates, assignments, stay_end)
    if assignments[0]["end_date"] != stay_end:
        raise TransferPreflightError("The source assignment end date must match the proposed stay end.")
    return preview


def audit_table_exists():
    rows = repository.fetch_all("SELECT to_regclass('public.transfer_approval_audit') IS NOT NULL AS present")
    return bool(rows and rows[0]["present"])


def recent_approvals():
    return repository.fetch_all("""
        SELECT request_id, resident_id, previous_assignment_id, new_assignment_id,
               previous_bed_id, destination_bed_id, move_date, stay_end,
               preference_rank, semester_rate_usd, approved_by, approved_at
        FROM transfer_approval_audit
        ORDER BY approved_at DESC, audit_id DESC LIMIT 100
    """)


def approve_reviewed(preview, confirmed):
    if confirmed is not True:
        raise TransferPreflightError("Confirm the reviewed transfer before approving.")
    repository.write_database_url()
    if not audit_table_exists():
        raise TransferPreflightError("Apply sql/07_transfer_approval.sql to the isolated development branch first.")
    fresh = refresh_preview(preview.request_id, preview.destination_bed_id, preview.proposed_new_end_date)
    if fresh != preview:
        raise TransferPreflightError("The proposed transfer changed. Build a new preview before approving.")
    return transfer_service.approve_transfer(
        preview.request_id, preview.destination_bed_id, preview.proposed_new_end_date,
        ACADEMIC_YEAR, DEMO_ACTOR,
    )
