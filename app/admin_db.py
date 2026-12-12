"""Controlled application CRUD for fictional requests and RA assignments.

The shared transaction context also supports the transfer service. The write switch is a local
development safeguard, not authentication or proof of Neon branch identity.
"""
from contextlib import contextmanager
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app import repository
from app.admin_validation import AdminError, identifier, request_values, staffing_values

APP_SCENARIO = "app_managed"

def _id(prefix):
    return prefix + uuid4().hex

@contextmanager
def write_cursor():
    """A single transaction; failures escape the context and roll back."""
    dsn = repository.write_database_url()
    try:
        with psycopg.connect(dsn, connect_timeout=10, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("SET LOCAL statement_timeout = '10s'")
                cur.execute("SET LOCAL lock_timeout = '5s'")
                yield cur
    except psycopg.Error as exc:
        messages = {
            "23505": "A duplicate record or pending request already exists.",
            "23503": "A referenced record no longer exists. Refresh and try again.",
            "23514": "The database rejected an invalid value or date.",
            "23P01": "An overlapping confirmed bed, resident or active RA assignment conflicts with this operation.",
            "55P03": "Another operation is using this record. Retry shortly.",
            "40001": "Concurrent changes detected. Refresh and retry.",
            "40P01": "Concurrent changes detected. Refresh and retry.",
            "57014": "The database operation timed out. Try again.",
        }
        raise AdminError(messages.get(exc.sqlstate, "Database write failed. Refresh and verify the current database state before retrying.")) from None

def residents():
    return repository.fetch_all("""
        SELECT resident_id, display_name FROM residents
        WHERE synthetic_record ORDER BY display_name, resident_id
    """)

def room_types():
    return repository.fetch_all("SELECT room_type_id, room_type_name FROM room_types ORDER BY room_type_name")

def buildings():
    return repository.fetch_all("""
        SELECT building_id, building_name FROM buildings
        WHERE synthetic_inventory ORDER BY building_name
    """)

def requests():
    return repository.fetch_all("""
        SELECT q.request_id, q.resident_id, r.display_name, q.created_date,
               q.desired_move_date, q.room_type_id, rt.room_type_name,
               q.max_semester_price_usd, q.preferred_floor_number, q.status, q.demo_scenario,
               ARRAY(SELECT p.building_id FROM request_preferences p
                     WHERE p.request_id = q.request_id ORDER BY p.rank) AS building_ids,
               ARRAY(SELECT b.building_name FROM request_preferences p
                     JOIN buildings b ON b.building_id = p.building_id
                     WHERE p.request_id = q.request_id ORDER BY p.rank) AS preferred_buildings
        FROM room_change_requests q
        JOIN residents r ON r.resident_id = q.resident_id
        JOIN room_types rt ON rt.room_type_id = q.room_type_id
        WHERE q.synthetic_record AND r.synthetic_record
        ORDER BY q.created_date DESC, q.request_id
    """)

def _validate_references(cur, resident, room_type, building_ids):
    cur.execute("SELECT resident_id FROM residents WHERE resident_id = %s AND synthetic_record", (resident,))
    if cur.fetchone() is None:
        raise AdminError("Select an existing fictional resident.")
    cur.execute("SELECT room_type_id FROM room_types WHERE room_type_id = %s", (room_type,))
    if cur.fetchone() is None:
        raise AdminError("Select an existing room type.")
    cur.execute("SELECT building_id FROM buildings WHERE synthetic_inventory AND building_id = ANY(%s)", (list(building_ids),))
    if {r["building_id"] for r in cur.fetchall()} != set(building_ids):
        raise AdminError("Select only existing modeled buildings.")

def _replace_preferences(cur, request_id, building_ids):
    # Parent request is new or locked. Replacement is part of the same transaction.
    cur.execute("DELETE FROM request_preferences WHERE request_id = %s", (request_id,))
    for rank, building in enumerate(building_ids, 1):
        cur.execute("""
            INSERT INTO request_preferences
                (preference_id, request_id, building_id, rank, synthetic_record)
            VALUES (%s, %s, %s, %s, TRUE)
        """, (_id("PREF_APP_"), request_id, building, rank))

def create_request(resident, created, move, room_type, budget, floor, building_ids, status):
    identifier(resident)
    if status not in ("draft", "pending"):
        raise AdminError("A new request must be draft or pending.")
    amount, prefs = request_values(created, move, room_type, budget, floor, building_ids, status)
    request_id = _id("REQ_APP_")
    with write_cursor() as cur:
        _validate_references(cur, resident, room_type, prefs)
        cur.execute("""
            INSERT INTO room_change_requests
                (request_id, resident_id, created_date, desired_move_date, room_type_id,
                 max_semester_price_usd, preferred_floor_number, status, demo_scenario, synthetic_record)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
        """, (request_id, resident, created, move, room_type, amount, floor, status, APP_SCENARIO))
        _replace_preferences(cur, request_id, prefs)
    return request_id

def update_request(request_id, expected_status, move, room_type, budget, floor, building_ids, status):
    identifier(request_id)
    with write_cursor() as cur:
        cur.execute("""
            SELECT q.resident_id, q.created_date, q.status
            FROM room_change_requests q JOIN residents r ON r.resident_id = q.resident_id
            WHERE q.request_id = %s AND q.synthetic_record AND r.synthetic_record
            FOR UPDATE OF q
        """, (request_id,))
        row = cur.fetchone()
        if not row or row["status"] != expected_status or row["status"] not in ("draft", "pending"):
            raise AdminError("Request is no longer editable. Refresh the page.")
        if row["status"] == "pending" and status == "draft":
            raise AdminError("A pending request cannot return to draft; cancel it instead.")
        amount, prefs = request_values(row["created_date"], move, room_type, budget, floor, building_ids, status)
        _validate_references(cur, row["resident_id"], room_type, prefs)
        cur.execute("""
            UPDATE room_change_requests SET desired_move_date = %s, room_type_id = %s,
                max_semester_price_usd = %s, preferred_floor_number = %s, status = %s
            WHERE request_id = %s
        """, (move, room_type, amount, floor, status, request_id))
        _replace_preferences(cur, request_id, prefs)
    return request_id

def delete_request(request_id):
    """Hard delete only app-created synthetic draft/cancelled records."""
    identifier(request_id)
    with write_cursor() as cur:
        cur.execute("""
            DELETE FROM room_change_requests q USING residents r
            WHERE q.request_id = %s AND q.resident_id = r.resident_id
                AND q.synthetic_record AND r.synthetic_record AND q.demo_scenario = %s
                AND q.status IN ('draft', 'cancelled')
            RETURNING q.request_id
        """, (request_id, APP_SCENARIO))
        if cur.fetchone() is None:
            raise AdminError("Only app-created draft or cancelled requests can be deleted.")
    return request_id

def ra_staff():
    return repository.fetch_all("""
        SELECT staff_id, display_name FROM staff WHERE synthetic_record AND role = 'RA'
        ORDER BY display_name, staff_id
    """)

def floors():
    return repository.fetch_all("""
        SELECT f.floor_id, f.floor_number, b.building_name
        FROM floors f JOIN buildings b ON b.building_id = f.building_id
        WHERE f.synthetic_inventory AND b.synthetic_inventory
        ORDER BY b.building_name, f.floor_number
    """)

def staffing():
    return repository.fetch_all("""
        SELECT a.staff_floor_assignment_id, a.staff_id, s.display_name, a.floor_id,
               b.building_name, f.floor_number, a.start_date, a.end_date, a.status
        FROM staff_floor_assignments a JOIN staff s ON s.staff_id = a.staff_id
        JOIN floors f ON f.floor_id = a.floor_id JOIN buildings b ON b.building_id = f.building_id
        WHERE a.synthetic_record AND s.synthetic_record AND s.role = 'RA'
          AND f.synthetic_inventory AND b.synthetic_inventory
        ORDER BY b.building_name, f.floor_number, a.start_date
    """)

def _validate_staff_floor(cur, staff_id, floor_id):
    cur.execute("SELECT staff_id FROM staff WHERE staff_id = %s AND synthetic_record AND role = 'RA'", (staff_id,))
    if cur.fetchone() is None:
        raise AdminError("Select an existing fictional RA.")
    cur.execute("""
        SELECT f.floor_id FROM floors f JOIN buildings b ON b.building_id = f.building_id
        WHERE f.floor_id = %s AND f.synthetic_inventory AND b.synthetic_inventory
    """, (floor_id,))
    if cur.fetchone() is None:
        raise AdminError("Select an existing modeled floor.")

def create_staffing(staff_id, floor_id, start, end, status):
    staffing_values(staff_id, floor_id, start, end, status)
    assignment_id = _id("SFA_APP_")
    with write_cursor() as cur:
        _validate_staff_floor(cur, staff_id, floor_id)
        cur.execute("""
            INSERT INTO staff_floor_assignments
                (staff_floor_assignment_id, staff_id, floor_id, start_date, end_date, status, synthetic_record)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
        """, (assignment_id, staff_id, floor_id, start, end, status))
    return assignment_id

def update_staffing(assignment_id, staff_id, floor_id, start, end, status):
    identifier(assignment_id)
    staffing_values(staff_id, floor_id, start, end, status)
    with write_cursor() as cur:
        _validate_staff_floor(cur, staff_id, floor_id)
        cur.execute("""
            UPDATE staff_floor_assignments a SET staff_id = %s, floor_id = %s,
                start_date = %s, end_date = %s, status = %s
            FROM staff s, floors f, buildings b
            WHERE a.staff_floor_assignment_id = %s AND a.synthetic_record
              AND a.staff_id = s.staff_id AND s.synthetic_record AND s.role = 'RA'
              AND a.floor_id = f.floor_id AND f.synthetic_inventory
              AND f.building_id = b.building_id AND b.synthetic_inventory
            RETURNING a.staff_floor_assignment_id
        """, (staff_id, floor_id, start, end, status, assignment_id))
        if cur.fetchone() is None:
            raise AdminError("Assignment no longer exists or is not editable.")
    return assignment_id
