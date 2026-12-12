
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from app.admin_db import write_cursor
from app.admin_validation import AdminError
from app.logic import validate_stay_window


@dataclass(frozen=True)
class TransferApproval:
    request_id: str
    resident_id: str
    previous_assignment_id: str
    new_assignment_id: str
    previous_bed_id: str
    destination_bed_id: str
    move_date: date
    stay_end: date
    academic_year: str
    preference_rank: int
    semester_rate_usd: Decimal


def _required_id(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise AdminError(f"Invalid {field}.")
    return value.strip()


def _required_date(value: date, field: str) -> date:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise AdminError(f"Invalid {field}.")
    return value


def approve_transfer(
    request_id: str,
    destination_bed_id: str,
    stay_end: date,
    academic_year: str,
    approved_by: str,
) -> TransferApproval:
    request_id = _required_id(request_id, "request ID")
    destination_bed_id = _required_id(
        destination_bed_id, "destination bed ID"
    )
    academic_year = _required_id(academic_year, "academic year")
    approved_by = _required_id(approved_by, "approving actor")
    stay_end = _required_date(stay_end, "stay end date")

    with write_cursor() as cur:
        cur.execute(
            """
            SELECT
                q.request_id,
                q.resident_id,
                q.desired_move_date,
                q.room_type_id,
                q.max_semester_price_usd,
                q.preferred_floor_number,
                q.status,
                q.synthetic_record,
                r.eligibility_group,
                r.student_level,
                r.synthetic_record AS resident_synthetic
            FROM room_change_requests q
            JOIN residents r ON r.resident_id = q.resident_id
            WHERE q.request_id = %s
            FOR UPDATE OF q
            """,
            (request_id,),
        )
        request = cur.fetchone()

        if request is None:
            raise AdminError("Request not found.")

        if request["status"] != "pending":
            raise AdminError("Only a pending request can be approved.")

        if not request["synthetic_record"] or not request["resident_synthetic"]:
            raise AdminError("Only synthetic requests and residents can be approved.")

        resident_id = request["resident_id"]
        move_date = request["desired_move_date"]

        try:
            validate_stay_window(move_date, stay_end)
        except (ValueError, TypeError) as exc:
            raise AdminError(str(exc)) from exc

        cur.execute(
            """
            SELECT resident_id
            FROM residents
            WHERE resident_id = %s
              AND synthetic_record
            FOR UPDATE
            """,
            (resident_id,),
        )

        if cur.fetchone() is None:
            raise AdminError("The synthetic resident no longer exists.")

        cur.execute(
            """
            SELECT
                assignment_id,
                resident_id,
                bed_id,
                start_date,
                end_date,
                status,
                synthetic_record
            FROM bed_assignments
            WHERE resident_id = %s
              AND status = 'confirmed'
              AND daterange(start_date, end_date, '[)')
                  && daterange(%s, %s, '[)')
            ORDER BY start_date, assignment_id
            FOR UPDATE
            """,
            (resident_id, move_date, stay_end),
        )

        source_rows = list(cur.fetchall())

        if len(source_rows) != 1:
            raise AdminError(
                "Exactly one confirmed source assignment must overlap the proposed stay."
            )

        source = source_rows[0]

        if not source["synthetic_record"]:
            raise AdminError("The source assignment is not synthetic.")

        if not (source["start_date"] < move_date < source["end_date"]):
            raise AdminError(
                "The source assignment must begin before and cover the move date."
            )

        if source["end_date"] != stay_end:
            raise AdminError(
                "The source assignment end date must match the proposed stay end."
            )

        if source["bed_id"] == destination_bed_id:
            raise AdminError("The destination bed must differ from the current bed.")

        cur.execute(
            """
            SELECT
                bed.bed_id,
                pref.rank AS preference_rank,
                rate.semester_rate_usd
            FROM beds bed
            JOIN rooms r ON r.room_id = bed.room_id
            JOIN floors f ON f.floor_id = r.floor_id
            JOIN buildings b ON b.building_id = f.building_id
            JOIN request_preferences pref
              ON pref.building_id = b.building_id
             AND pref.request_id = %s
             AND pref.synthetic_record
            JOIN housing_rates rate
              ON rate.building_id = b.building_id
             AND rate.room_type_id = r.room_type_id
             AND rate.academic_year = %s
            WHERE bed.bed_id = %s
              AND bed.synthetic_inventory
              AND r.synthetic_inventory
              AND f.synthetic_inventory
              AND b.synthetic_inventory
              AND r.room_type_id = %s
              AND rate.semester_rate_usd > 0
              AND rate.semester_rate_usd <= %s
              AND (
                  b.eligible_group = 'coed'
                  OR b.eligible_group = %s
              )
              AND b.eligible_level = %s
              AND (
                  %s::integer IS NULL
                  OR f.floor_number = %s
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM bed_assignments a
                  WHERE a.bed_id = bed.bed_id
                    AND a.status = 'confirmed'
                    AND daterange(a.start_date, a.end_date, '[)')
                        && daterange(%s, %s, '[)')
              )
            FOR UPDATE OF bed
            """,
            (
                request_id,
                academic_year,
                destination_bed_id,
                request["room_type_id"],
                request["max_semester_price_usd"],
                request["eligibility_group"],
                request["student_level"],
                request["preferred_floor_number"],
                request["preferred_floor_number"],
                move_date,
                stay_end,
            ),
        )

        destination = cur.fetchone()

        if destination is None:
            raise AdminError(
                "The destination is no longer eligible or available for the complete stay."
            )

        try:
            rate = Decimal(str(destination["semester_rate_usd"]))
            budget = Decimal(str(request["max_semester_price_usd"]))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise AdminError("The destination rate or budget is invalid.") from exc

        if not rate.is_finite() or rate <= 0 or rate > budget:
            raise AdminError("The destination rate exceeds the request budget.")

        cur.execute(
            """
            UPDATE bed_assignments
            SET end_date = %s
            WHERE assignment_id = %s
              AND resident_id = %s
              AND status = 'confirmed'
              AND synthetic_record
            RETURNING assignment_id
            """,
            (move_date, source["assignment_id"], resident_id),
        )

        if cur.fetchone() is None:
            raise AdminError("The source assignment changed.")

        new_assignment_id = "ASG_XFER_" + uuid4().hex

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
            VALUES (%s, %s, %s, %s, %s, 'confirmed', TRUE)
            """,
            (
                new_assignment_id,
                resident_id,
                destination_bed_id,
                move_date,
                stay_end,
            ),
        )

        cur.execute(
            """
            UPDATE room_change_requests
            SET status = 'approved'
            WHERE request_id = %s
              AND status = 'pending'
              AND synthetic_record
            RETURNING request_id
            """,
            (request_id,),
        )

        if cur.fetchone() is None:
            raise AdminError("The request status changed.")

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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                "AUDIT_XFER_" + uuid4().hex,
                request_id,
                resident_id,
                source["assignment_id"],
                new_assignment_id,
                source["bed_id"],
                destination_bed_id,
                move_date,
                stay_end,
                academic_year,
                destination["preference_rank"],
                rate,
                approved_by,
            ),
        )

        result = TransferApproval(
            request_id=request_id,
            resident_id=resident_id,
            previous_assignment_id=source["assignment_id"],
            new_assignment_id=new_assignment_id,
            previous_bed_id=source["bed_id"],
            destination_bed_id=destination_bed_id,
            move_date=move_date,
            stay_end=stay_end,
            academic_year=academic_year,
            preference_rank=destination["preference_rank"],
            semester_rate_usd=rate,
        )

    return result
