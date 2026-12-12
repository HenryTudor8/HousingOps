
from contextlib import contextmanager
from datetime import date
from decimal import Decimal

import pytest

import app.transfer_service as transfer_service
from app.admin_db import AdminError


MOVE_DATE = date(2027, 1, 15)
STAY_END = date(2027, 5, 15)

REQUEST = {
    "request_id": "REQ_TEST_001",
    "resident_id": "RES_TEST_001",
    "desired_move_date": MOVE_DATE,
    "room_type_id": "RT_TEST_001",
    "max_semester_price_usd": Decimal("5000"),
    "preferred_floor_number": 2,
    "status": "pending",
    "synthetic_record": True,
    "eligibility_group": "female",
    "student_level": "first_year",
    "resident_synthetic": True,
}

SOURCE = {
    "assignment_id": "ASG_TEST_001",
    "resident_id": "RES_TEST_001",
    "bed_id": "BED_OLD_001",
    "start_date": date(2026, 8, 1),
    "end_date": STAY_END,
    "status": "confirmed",
    "synthetic_record": True,
}

DESTINATION = {
    "bed_id": "BED_NEW_001",
    "preference_rank": 1,
    "semester_rate_usd": Decimal("4500"),
}


class FakeCursor:
    def __init__(self, fail_on_audit=False):
        self.fetchone_results = []
        self.fetchall_results = []
        self.statements = []
        self.fail_on_audit = fail_on_audit

    def execute(self, query, params=None):
        self.statements.append((query, params))
        if self.fail_on_audit and "INSERT INTO transfer_approval_audit" in query:
            raise RuntimeError("Audit insert failed")

    def fetchone(self):
        if not self.fetchone_results:
            return None
        return self.fetchone_results.pop(0)

    def fetchall(self):
        if not self.fetchall_results:
            return []
        return self.fetchall_results.pop(0)


class FakeTransaction:
    def __init__(self, cursor):
        self.cursor = cursor
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self.cursor

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is None:
            self.committed = True
        else:
            self.rolled_back = True
        return False


def install_fake_transaction(monkeypatch, cursor):
    transaction = FakeTransaction(cursor)

    @contextmanager
    def fake_write_cursor():
        try:
            yield transaction.cursor
        except Exception:
            transaction.rolled_back = True
            raise
        else:
            transaction.committed = True

    monkeypatch.setattr(
        transfer_service,
        "write_cursor",
        fake_write_cursor,
    )

    return transaction


def prepare_success_cursor():
    cursor = FakeCursor()
    cursor.fetchone_results = [
        REQUEST,
        {"resident_id": "RES_TEST_001"},
        DESTINATION,
        {"assignment_id": "ASG_TEST_001"},
        {"request_id": "REQ_TEST_001"},
    ]
    cursor.fetchall_results = [[SOURCE]]
    return cursor


def test_approve_transfer_success(monkeypatch):
    cursor = prepare_success_cursor()
    transaction = install_fake_transaction(monkeypatch, cursor)

    result = transfer_service.approve_transfer(
        request_id="REQ_TEST_001",
        destination_bed_id="BED_NEW_001",
        stay_end=STAY_END,
        academic_year="2026-27",
        approved_by="admin_test",
    )

    assert result.request_id == "REQ_TEST_001"
    assert result.resident_id == "RES_TEST_001"
    assert result.previous_assignment_id == "ASG_TEST_001"
    assert result.previous_bed_id == "BED_OLD_001"
    assert result.destination_bed_id == "BED_NEW_001"
    assert result.move_date == MOVE_DATE
    assert result.stay_end == STAY_END
    assert result.preference_rank == 1
    assert result.semester_rate_usd == Decimal("4500")
    assert transaction.committed
    assert not transaction.rolled_back

    statements = [query for query, _ in cursor.statements]

    assert any("UPDATE bed_assignments" in query for query in statements)
    assert any("INSERT INTO bed_assignments" in query for query in statements)
    assert any("UPDATE room_change_requests" in query for query in statements)
    assert any("INSERT INTO transfer_approval_audit" in query for query in statements)


def test_approve_transfer_rejects_non_pending_request(monkeypatch):
    cursor = FakeCursor()
    cursor.fetchone_results = [{**REQUEST, "status": "approved"}]
    transaction = install_fake_transaction(monkeypatch, cursor)

    with pytest.raises(AdminError, match="pending"):
        transfer_service.approve_transfer(
            request_id="REQ_TEST_001",
            destination_bed_id="BED_NEW_001",
            stay_end=STAY_END,
            academic_year="2026-27",
            approved_by="admin_test",
        )

    assert transaction.rolled_back
    assert not any(
        "UPDATE bed_assignments" in query
        for query, _ in cursor.statements
    )


def test_approve_transfer_rejects_invalid_stay_dates(monkeypatch):
    cursor = FakeCursor()
    cursor.fetchone_results = [REQUEST]
    transaction = install_fake_transaction(monkeypatch, cursor)

    with pytest.raises(AdminError):
        transfer_service.approve_transfer(
            request_id="REQ_TEST_001",
            destination_bed_id="BED_NEW_001",
            stay_end=MOVE_DATE,
            academic_year="2026-27",
            approved_by="admin_test",
        )

    assert transaction.rolled_back
    assert not any(
        "UPDATE bed_assignments" in query
        for query, _ in cursor.statements
    )


@pytest.mark.parametrize(
    "source_end",
    [date(2027, 4, 15), date(2027, 8, 1)],
)
def test_approve_transfer_rejects_source_end_not_equal_to_stay(
    monkeypatch,
    source_end,
):
    cursor = FakeCursor()
    cursor.fetchone_results = [
        REQUEST,
        {"resident_id": "RES_TEST_001"},
    ]
    cursor.fetchall_results = [[
        {
            **SOURCE,
            "end_date": source_end,
        }
    ]]
    transaction = install_fake_transaction(monkeypatch, cursor)

    with pytest.raises(AdminError, match="end date must match"):
        transfer_service.approve_transfer(
            request_id="REQ_TEST_001",
            destination_bed_id="BED_NEW_001",
            stay_end=STAY_END,
            academic_year="2026-27",
            approved_by="admin_test",
        )

    assert transaction.rolled_back
    assert not any(
        "UPDATE bed_assignments" in query
        for query, _ in cursor.statements
    )


def test_approve_transfer_rolls_back_when_audit_insert_fails(monkeypatch):
    cursor = prepare_success_cursor()
    cursor.fail_on_audit = True
    transaction = install_fake_transaction(monkeypatch, cursor)

    with pytest.raises(RuntimeError, match="Audit insert failed"):
        transfer_service.approve_transfer(
            request_id="REQ_TEST_001",
            destination_bed_id="BED_NEW_001",
            stay_end=STAY_END,
            academic_year="2026-27",
            approved_by="admin_test",
        )

    assert transaction.rolled_back
    assert not transaction.committed
