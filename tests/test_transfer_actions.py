"""Offline tests for the administrator's transfer-review workflow."""
from datetime import date
from types import SimpleNamespace

import pytest
from app import transfer_actions as actions
from app.workflow import TransferPreflightError
from app.repository import DatabaseNotConfigured

END = date(2027, 5, 15)
MOVE = date(2026, 11, 17)


def proposal():
    return SimpleNamespace(request_id="REQ_1", destination_bed_id="BED_2",
                           proposed_new_end_date=END)


def setup(monkeypatch, reviewed):
    monkeypatch.setattr(actions.repository, "write_database_url", lambda: "private")
    monkeypatch.setattr(actions, "audit_table_exists", lambda: True)
    monkeypatch.setattr(actions, "refresh_preview", lambda *args: reviewed)
    calls = []
    monkeypatch.setattr(actions.transfer_service, "approve_transfer",
                        lambda *args: calls.append(args) or "receipt")
    return calls


def test_confirmed_approval_calls_service(monkeypatch):
    reviewed = proposal()
    calls = setup(monkeypatch, reviewed)
    assert actions.approve_reviewed(reviewed, True) == "receipt"
    assert calls == [("REQ_1", "BED_2", END, "2026-27", "local-demo-admin")]


def test_unconfirmed_review_never_writes(monkeypatch):
    reviewed = proposal()
    calls = setup(monkeypatch, reviewed)
    with pytest.raises(TransferPreflightError, match="Confirm"):
        actions.approve_reviewed(reviewed, False)
    assert not calls


def test_changed_review_never_writes(monkeypatch):
    reviewed = proposal()
    calls = setup(monkeypatch, reviewed)
    monkeypatch.setattr(actions, "refresh_preview", lambda *args: object())
    with pytest.raises(TransferPreflightError, match="changed"):
        actions.approve_reviewed(reviewed, True)
    assert not calls


def test_missing_migration_never_writes(monkeypatch):
    reviewed = proposal()
    calls = setup(monkeypatch, reviewed)
    monkeypatch.setattr(actions, "audit_table_exists", lambda: False)
    with pytest.raises(TransferPreflightError, match="07_transfer"):
        actions.approve_reviewed(reviewed, True)
    assert not calls


def test_disabled_writes_never_approve(monkeypatch):
    reviewed = proposal()
    calls = setup(monkeypatch, reviewed)
    def blocked():
        raise DatabaseNotConfigured("Writes disabled")
    monkeypatch.setattr(actions.repository, "write_database_url", blocked)
    with pytest.raises(DatabaseNotConfigured):
        actions.approve_reviewed(reviewed, True)
    assert not calls


@pytest.mark.parametrize("source_end", [date(2027, 4, 15), date(2027, 8, 1)])
def test_refresh_rejects_different_source_end(monkeypatch, source_end):
    req = {"request_id": "REQ_1", "resident_id": "RES_1", "status": "pending",
           "desired_move_date": MOVE, "max_semester_price_usd": 3900}
    bed = {"request_id": "REQ_1", "bed_id": "BED_2", "building_name": "Pride Hall",
           "room_number": "301", "semester_rate_usd": 3221.50}
    old = {"resident_id": "RES_1", "assignment_id": "ASG_1", "bed_id": "BED_1",
           "start_date": date(2026, 8, 15), "end_date": source_end, "status": "confirmed"}
    monkeypatch.setattr(actions.workflow_repository, "request_context_for_preview", lambda *_: req)
    monkeypatch.setattr(actions.repository, "matching_beds", lambda *_: [bed])
    monkeypatch.setattr(actions.workflow_repository, "resident_assignments_for_preview", lambda *_: [old])
    with pytest.raises(TransferPreflightError, match="end date must match"):
        actions.refresh_preview("REQ_1", "BED_2", END)
