"""Read-only display context for Mobility; never participates in approval decisions."""
from app.repository import fetch_all


def pending_dossiers():
    return fetch_all("""
        SELECT q.request_id, q.resident_id, res.display_name, q.desired_move_date,
               rt.room_type_name, q.max_semester_price_usd, q.preferred_floor_number,
               q.demo_scenario,
               ARRAY(SELECT b.building_name FROM request_preferences p
                     JOIN buildings b ON b.building_id=p.building_id
                     WHERE p.request_id=q.request_id ORDER BY p.rank) AS preferred_buildings
        FROM room_change_requests q
        JOIN residents res ON res.resident_id=q.resident_id
        JOIN room_types rt ON rt.room_type_id=q.room_type_id
        WHERE q.status='pending'
        ORDER BY q.request_id
    """)


def origin_at_move(request_id):
    # A confirmed assignment covering the requested move date, not necessarily
    # the resident's assignment on today's wall-clock date.
    return fetch_all("""
        SELECT a.assignment_id, a.bed_id, a.start_date, a.end_date,
               b.building_name, f.floor_number, r.room_number
        FROM room_change_requests q
        JOIN bed_assignments a ON a.resident_id=q.resident_id
        JOIN beds bed ON bed.bed_id=a.bed_id
        JOIN rooms r ON r.room_id=bed.room_id
        JOIN floors f ON f.floor_id=r.floor_id
        JOIN buildings b ON b.building_id=f.building_id
        WHERE q.request_id=%s AND q.status='pending' AND a.status='confirmed'
          AND a.start_date<=q.desired_move_date AND a.end_date>q.desired_move_date
        ORDER BY a.assignment_id
    """, (request_id,))
