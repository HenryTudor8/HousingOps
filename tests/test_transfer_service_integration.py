
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import os
import psycopg
import pytest
from dotenv import dotenv_values

from app.admin_validation import AdminError
from app.repository import _endpoint
from app.transfer_service import approve_transfer


MOVE_DATE = date(2027, 1, 15)
STAY_END = date(2027, 5, 15)
ACADEMIC_YEAR = "2026-27"
RATE = Decimal("3221.50")


@pytest.fixture(scope="session")
def integration_config():
    if os.getenv("HOUSINGOPS_RUN_TRANSFER_INTEGRATION") != "1":
        pytest.skip("Transfer integration tests require explicit opt-in.")

    config = dotenv_values(".env")
    baseline = config.get("DATABASE_URL")
    development = config.get("HOUSINGOPS_DEV_DATABASE_URL")

    if not baseline or not development:
        pytest.fail("Both database endpoints must be configured.")

    if _endpoint(baseline) == _endpoint(development):
        pytest.fail("Baseline and development endpoints must differ.")

    try:
        with psycopg.connect(baseline, connect_timeout=10) as conn:
            baseline_has_audit = conn.execute(
                "SELECT to_regclass('public.transfer_approval_audit') IS NOT NULL"
            ).fetchone()[0]

        with psycopg.connect(development, connect_timeout=10) as conn:
            development_has_audit = conn.execute(
                "SELECT to_regclass('public.transfer_approval_audit') IS NOT NULL"
            ).fetchone()[0]
    except psycopg.Error:
        pytest.fail("Could not verify database environments.")

    if baseline_has_audit or not development_has_audit:
        pytest.fail("Database environment verification failed.")

    return {
        "baseline": baseline,
        "development": development,
    }


@pytest.fixture
def write_environment(monkeypatch, integration_config):
    monkeypatch.setenv("DATABASE_URL", integration_config["baseline"])
    monkeypatch.setenv(
        "HOUSINGOPS_DEV_DATABASE_URL",
        integration_config["development"],
    )
    monkeypatch.setenv("HOUSINGOPS_ENABLE_WRITES", "1")


@pytest.fixture
def make_case(integration_config, write_environment):
    created = []
    development = integration_config["development"]

    def create(destination_bed_id):
        token = uuid4().hex.upper()
        resident_id = f"IT_RES_{token}"
        request_id = f"IT_REQ_{token}"
        assignment_id = f"IT_ASG_{token}"
        preference_id = f"IT_PREF_{token}"
        room_id = f"IT_ROOM_{token}"
        source_bed_id = f"IT_BED_{token}"

        with psycopg.connect(development, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO rooms (
                        room_id,
                        floor_id,
                        room_number,
                        room_type_id,
                        synthetic_inventory
                    )
                    VALUES (%s, 'BLD_PRIDE_F1', %s, 'double', TRUE)
                    """,
                    (room_id, f"IT-{token[:12]}"),
                )

                cur.execute(
                    """
                    INSERT INTO beds (
                        bed_id,
                        room_id,
                        bed_label,
                        synthetic_inventory
                    )
                    VALUES (%s, %s, 'A', TRUE)
                    """,
                    (source_bed_id, room_id),
                )

                cur.execute(
                    """
                    INSERT INTO residents (
                        resident_id,
                        display_name,
                        eligibility_group,
                        student_level,
                        synthetic_record
                    )
                    VALUES (%s, %s, 'female', 'upperclass', TRUE)
                    """,
                    (resident_id, f"Integration Test {token}"),
                )

                cur.execute(
                    """
                    INSERT INTO room_change_requests (
                        request_id,
                        resident_id,
                        created_date,
                        desired_move_date,
                        room_type_id,
                        max_semester_price_usd,
                        preferred_floor_number,
                        status,
                        demo_scenario,
                        synthetic_record
                    )
                    VALUES (
                        %s, %s, DATE '2026-12-01',
                        %s, 'double', 3300.00,
                        NULL, 'pending', 'transfer_integration_test', TRUE
                    )
                    """,
                    (request_id, resident_id, MOVE_DATE),
                )

                cur.execute(
                    """
                    INSERT INTO request_preferences (
                        preference_id,
                        request_id,
                        building_id,
                        rank,
                        synthetic_record
                    )
                    VALUES (%s, %s, 'BLD_PRIDE', 1, TRUE)
                    """,
                    (preference_id, request_id),
                )

                cur.execute(
                    """
                    INSERT INTO bed_assignments (
                        assignment_id,
                        resident_id,
                        bed_id,
                        start_date,
                        end_date,
                        status,
                        synthetic_record
                    )
                    VALUES (%s, %s, %s, DATE '2026-08-15', %s, 'confirmed', TRUE)
                    """,
                    (assignment_id, resident_id, source_bed_id, STAY_END),
                )

        case = {
            "resident_id": resident_id,
            "request_id": request_id,
            "assignment_id": assignment_id,
            "source_bed_id": source_bed_id,
            "destination_bed_id": destination_bed_id,
            "room_id": room_id,
        }
        created.append(case)
        return case

    yield create

    for case in reversed(created):
        with psycopg.connect(development, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM transfer_approval_audit WHERE request_id = %s",
                    (case["request_id"],),
                )
                cur.execute(
                    "DELETE FROM bed_assignments WHERE resident_id = %s",
                    (case["resident_id"],),
                )
                cur.execute(
                    "DELETE FROM request_preferences WHERE request_id = %s",
                    (case["request_id"],),
                )
                cur.execute(
                    "DELETE FROM room_change_requests WHERE request_id = %s",
                    (case["request_id"],),
                )
                cur.execute(
                    "DELETE FROM residents WHERE resident_id = %s",
                    (case["resident_id"],),
                )
                cur.execute(
                    "DELETE FROM beds WHERE bed_id = %s",
                    (case["source_bed_id"],),
                )
                cur.execute(
                    "DELETE FROM rooms WHERE room_id = %s",
                    (case["room_id"],),
                )


def read_case(development, case):
    with psycopg.connect(development, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT status
                FROM room_change_requests
                WHERE request_id = %s
                """,
                (case["request_id"],),
            )
            request_status = cur.fetchone()[0]

            cur.execute(
                """
                SELECT end_date
                FROM bed_assignments
                WHERE assignment_id = %s
                """,
                (case["assignment_id"],),
            )
            source_end = cur.fetchone()[0]

            cur.execute(
                """
                SELECT assignment_id
                FROM bed_assignments
                WHERE resident_id = %s
                  AND bed_id = %s
                  AND status = 'confirmed'
                """,
                (case["resident_id"], case["destination_bed_id"]),
            )
            destination_assignments = cur.fetchall()

            cur.execute(
                """
                SELECT COUNT(*)
                FROM transfer_approval_audit
                WHERE request_id = %s
                """,
                (case["request_id"],),
            )
            audit_count = cur.fetchone()[0]

    return request_status, source_end, destination_assignments, audit_count


def test_postgres_transfer_approval_success(
    integration_config,
    make_case,
):
    case = make_case("BED_0115")

    result = approve_transfer(
        case["request_id"],
        case["destination_bed_id"],
        STAY_END,
        ACADEMIC_YEAR,
        "integration-test",
    )

    status, source_end, destination, audit_count = read_case(
        integration_config["development"],
        case,
    )

    assert result.request_id == case["request_id"]
    assert result.semester_rate_usd == RATE
    assert status == "approved"
    assert source_end == MOVE_DATE
    assert len(destination) == 1
    assert audit_count == 1


def test_postgres_duplicate_approval_rejected(
    integration_config,
    make_case,
):
    case = make_case("BED_0119")

    approve_transfer(
        case["request_id"],
        case["destination_bed_id"],
        STAY_END,
        ACADEMIC_YEAR,
        "integration-test",
    )

    with pytest.raises(AdminError):
        approve_transfer(
            case["request_id"],
            case["destination_bed_id"],
            STAY_END,
            ACADEMIC_YEAR,
            "integration-test",
        )

    status, source_end, destination, audit_count = read_case(
        integration_config["development"],
        case,
    )

    assert status == "approved"
    assert source_end == MOVE_DATE
    assert len(destination) == 1
    assert audit_count == 1


def test_postgres_audit_failure_rolls_back_transfer(
    integration_config,
    make_case,
):
    case = make_case("BED_0123")
    development = integration_config["development"]

    with psycopg.connect(development, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO transfer_approval_audit (
                    audit_id,
                    request_id,
                    resident_id,
                    previous_assignment_id,
                    new_assignment_id,
                    previous_bed_id,
                    destination_bed_id,
                    move_date,
                    stay_end,
                    academic_year,
                    preference_rank,
                    semester_rate_usd,
                    approved_by
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, 1, %s, %s
                )
                """,
                (
                    f"IT_AUDIT_{uuid4().hex.upper()}",
                    case["request_id"],
                    case["resident_id"],
                    case["assignment_id"],
                    case["assignment_id"],
                    case["source_bed_id"],
                    case["destination_bed_id"],
                    MOVE_DATE,
                    STAY_END,
                    ACADEMIC_YEAR,
                    RATE,
                    "integration-test",
                ),
            )

    with pytest.raises(AdminError):
        approve_transfer(
            case["request_id"],
            case["destination_bed_id"],
            STAY_END,
            ACADEMIC_YEAR,
            "integration-test",
        )

    status, source_end, destination, audit_count = read_case(
        development,
        case,
    )

    assert status == "pending"
    assert source_end == STAY_END
    assert destination == []
    assert audit_count == 1


def test_postgres_concurrent_approvals_cannot_share_destination(
    integration_config,
    make_case,
):
    first = make_case("BED_0125")
    second = make_case("BED_0125")
    barrier = Barrier(2)

    def attempt(case):
        barrier.wait(timeout=15)
        try:
            approve_transfer(
                case["request_id"],
                case["destination_bed_id"],
                STAY_END,
                ACADEMIC_YEAR,
                "integration-test",
            )
            return True
        except AdminError:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, (first, second)))

    assert sum(results) == 1

    development = integration_config["development"]

    with psycopg.connect(development, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM bed_assignments
                WHERE bed_id = 'BED_0125'
                  AND status = 'confirmed'
                  AND daterange(start_date, end_date, '[)')
                      && daterange(%s, %s, '[)')
                """,
                (MOVE_DATE, STAY_END),
            )
            assert cur.fetchone()[0] == 1

            cur.execute(
                """
                SELECT COUNT(*)
                FROM transfer_approval_audit
                WHERE request_id IN (%s, %s)
                """,
                (first["request_id"], second["request_id"]),
            )
            assert cur.fetchone()[0] == 1
