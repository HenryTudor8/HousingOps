
CREATE TABLE IF NOT EXISTS transfer_approval_audit (
    audit_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL REFERENCES room_change_requests(request_id),
    resident_id TEXT NOT NULL REFERENCES residents(resident_id),
    previous_assignment_id TEXT NOT NULL REFERENCES bed_assignments(assignment_id),
    new_assignment_id TEXT NOT NULL REFERENCES bed_assignments(assignment_id),
    previous_bed_id TEXT NOT NULL REFERENCES beds(bed_id),
    destination_bed_id TEXT NOT NULL REFERENCES beds(bed_id),
    move_date DATE NOT NULL,
    stay_end DATE NOT NULL,
    academic_year TEXT NOT NULL,
    preference_rank INTEGER NOT NULL CHECK (preference_rank > 0),
    semester_rate_usd NUMERIC NOT NULL CHECK (semester_rate_usd > 0),
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (stay_end > move_date),
    CHECK (previous_bed_id <> destination_bed_id),
    UNIQUE (request_id)
);
