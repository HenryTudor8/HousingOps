"""Read-only demand analysis using a single SQL snapshot."""
from app.repository import fetch_all
from app.logic import validate_stay_window

SQL_DEMAND = """
WITH pending AS (
    SELECT q.request_id, q.desired_move_date, q.room_type_id,
           q.max_semester_price_usd, q.preferred_floor_number,
           res.eligibility_group, res.student_level
    FROM room_change_requests q JOIN residents res ON res.resident_id = q.resident_id
    WHERE q.status = 'pending' AND q.synthetic_record AND res.synthetic_record
      AND q.desired_move_date >= %s AND q.desired_move_date < %s
), preferences AS (
    SELECT q.*, p.building_id, p.rank
    FROM pending q JOIN request_preferences p ON p.request_id = q.request_id
    WHERE p.synthetic_record
), candidates AS (
    SELECT p.request_id, p.building_id, p.room_type_id, bed.bed_id
    FROM preferences p
    JOIN buildings b ON b.building_id = p.building_id
    JOIN floors f ON f.building_id = b.building_id
    JOIN rooms r ON r.floor_id = f.floor_id AND r.room_type_id = p.room_type_id
    JOIN beds bed ON bed.room_id = r.room_id
    JOIN housing_rates rate ON rate.building_id = b.building_id
        AND rate.room_type_id = p.room_type_id AND rate.academic_year = '2026-27'
    WHERE b.synthetic_inventory AND f.synthetic_inventory AND r.synthetic_inventory AND bed.synthetic_inventory
      AND (b.eligible_group = 'coed' OR b.eligible_group = p.eligibility_group)
      AND b.eligible_level = p.student_level
      AND rate.semester_rate_usd <= p.max_semester_price_usd
      AND (p.preferred_floor_number IS NULL OR p.preferred_floor_number = f.floor_number)
      AND NOT EXISTS (
          SELECT 1 FROM bed_assignments a WHERE a.bed_id = bed.bed_id
            AND a.status = 'confirmed'
            AND daterange(a.start_date, a.end_date, '[)') &&
                daterange(p.desired_move_date, %s, '[)')
      )
)
SELECT b.building_name, rt.room_type_name,
       COUNT(DISTINCT p.request_id)::int AS interested_requests,
       COUNT(DISTINCT p.request_id) FILTER (WHERE p.rank = 1)::int AS first_choice_requests,
       COUNT(DISTINCT c.bed_id)::int AS distinct_eligible_beds,
       COUNT(DISTINCT p.request_id) FILTER (WHERE c.request_id IS NULL)::int AS requests_without_match
FROM preferences p
JOIN buildings b ON b.building_id = p.building_id
JOIN room_types rt ON rt.room_type_id = p.room_type_id
LEFT JOIN candidates c ON c.request_id = p.request_id
    AND c.building_id = p.building_id AND c.room_type_id = p.room_type_id
GROUP BY b.building_name, rt.room_type_name
ORDER BY b.building_name, rt.room_type_name
"""

def demand_by_building(start, stay_end):
    validate_stay_window(start, stay_end)
    rows = fetch_all(SQL_DEMAND, (start, stay_end, stay_end))
    return [dict(row, pressure_gap=max(0, row["interested_requests"] - row["distinct_eligible_beds"]))
            for row in rows]
