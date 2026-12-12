"""Streamlit administrative pages; never approve a room transfer here."""
from datetime import timedelta
import streamlit as st

from app import admin_db, repository, demand, presentation as p
from app.admin_validation import AdminError
from app.logic import DEFAULT_STAY_END


def _table(rows, **kwargs):
    p.table(rows, **kwargs)


def _write_ready():
    if not repository.writes_enabled():
        st.info("Read-only mode. Configure a separate Neon development endpoint to enable local editing.")
        return False
    repository.write_database_url()
    st.warning("Development editing is enabled. Use this only on your private, isolated fictional database.")
    return True


def _action(function, *args):
    try:
        result = function(*args)
    except (AdminError, repository.DatabaseNotConfigured) as exc:
        st.error(str(exc))
    else:
        st.session_state["admin_notice"] = "Saved successfully: " + str(result)
        st.rerun()


def _notice():
    if message := st.session_state.pop("admin_notice", None):
        st.success(message)


def _select(label, options, current=None, key=None):
    ids = list(options)
    return st.selectbox(label, ids, index=ids.index(current) if current in ids else 0,
                        format_func=options.get, key=key)


def _request_fields(types, halls, as_of, row=None):
    row = row or {}
    created = row.get("created_date", as_of)
    left, right = st.columns(2)
    with left:
        move = st.date_input("Desired move date", value=row.get("desired_move_date", created + timedelta(days=7)))
        room_type = _select("Room type", types, row.get("room_type_id"))
    with right:
        budget = st.number_input("Maximum semester price (USD)", min_value=0.0,
                                 max_value=99999999.99, step=50.0,
                                 value=float(row.get("max_semester_price_usd", 3900)), format="%.2f")
        floor = st.number_input("Preferred floor (0 = any)", min_value=0, max_value=2147483647,
                                value=int(row.get("preferred_floor_number") or 0), step=1)
    buildings = st.multiselect("Ranked buildings (select in preference order)", list(halls),
                               default=[b for b in row.get("building_ids", []) if b in halls],
                               format_func=halls.get)
    st.caption("The order of selection becomes the preference rank.")
    return move, room_type, budget, floor or None, buildings


def request_management(as_of):
    p.page_header("05 / ADMINISTRATION","Request register", "Room-change work queue · creation, search, revision and cancellation")
    _notice()
    editable = _write_ready()
    rows = admin_db.requests()
    states = ["draft", "pending", "approved", "rejected", "cancelled"]
    p.facts([(state.capitalize(),sum(r["status"]==state for r in rows)) for state in states])
    p.section("01 / Request queue")
    filters, lookup = st.columns([1.25,1])
    with filters:
        statuses = st.multiselect("Filter by status", states, default=states)
    with lookup:
        search = st.text_input("Search by resident name or request ID").strip().casefold()
    visible = [r for r in rows if r["status"] in statuses and
               (not search or search in (r["display_name"] + " " + r["request_id"]).casefold())]
    st.caption(f"{len(visible)} of {len(rows)} records shown")
    _table([{k: v for k, v in r.items() if k not in ("building_ids", "room_type_id")} for r in visible],
           order=["request_id","status","display_name","desired_move_date","room_type_name","max_semester_price_usd","preferred_buildings"])
    if not editable:
        return
    residents = {r["resident_id"]: r["display_name"] for r in admin_db.residents()}
    types = {r["room_type_id"]: r["room_type_name"] for r in admin_db.room_types()}
    halls = {r["building_id"]: r["building_name"] for r in admin_db.buildings()}
    if not residents or not types or not halls:
        st.warning("Required reference data is missing.")
        return
    p.section("02 / Record actions")
    with st.expander("Create a fictional request"):
        with st.form("create_request"):
            resident = _select("Resident", residents)
            st.caption(f"Request creation date: {as_of} (selected demonstration reference date)")
            fields = _request_fields(types, halls, as_of)
            status = st.selectbox("Initial status", ["draft", "pending"])
            if st.form_submit_button("Create request"):
                _action(admin_db.create_request, resident, as_of, *fields, status)
    choices = {r["request_id"]: r for r in rows if r["status"] in ("draft", "pending")}
    if choices:
        with st.expander("Edit or cancel an existing request"):
            selected = st.selectbox("Editable request", list(choices), key="edit_request_id")
            row = choices[selected]
            with st.form("edit_" + selected):
                fields = _request_fields(types, halls, as_of, row)
                options = ["draft", "pending", "cancelled"] if row["status"] == "draft" else ["pending", "cancelled"]
                status = st.selectbox("New status", options, index=options.index(row["status"]))
                if st.form_submit_button("Save request changes"):
                    _action(admin_db.update_request, selected, row["status"], *fields, status)
    deletable = {r["request_id"]: r for r in rows if r["demo_scenario"] == admin_db.APP_SCENARIO
                 and r["status"] in ("draft", "cancelled")}
    if deletable:
        with st.expander("Delete an app-created draft or cancelled request"):
            selected = st.selectbox("Request to delete", list(deletable), key="delete_request_id")
            with st.form("delete_" + selected):
                confirm = st.checkbox("Permanently delete this request and its ranked preferences.")
                if st.form_submit_button("Delete request"):
                    if confirm:
                        _action(admin_db.delete_request, selected)
                    else:
                        st.warning("Confirm deletion first.")
    st.caption("Request management does not assign beds or approve transfers.")


def _staff_fields(staff, floors, as_of, row=None):
    row = row or {}
    left, right = st.columns(2)
    with left:
        staff_id = _select("RA", staff, row.get("staff_id"))
        start = st.date_input("Start date", value=row.get("start_date", as_of))
    with right:
        floor_id = _select("Floor", floors, row.get("floor_id"))
        end = st.date_input("End date (exclusive)", value=row.get("end_date", as_of + timedelta(days=30)))
    states = ["active", "inactive", "cancelled"]
    status = st.selectbox("Coverage status", states, index=states.index(row.get("status", "active")))
    return staff_id, floor_id, start, end, status


def staffing_management(as_of):
    p.page_header("06 / ADMINISTRATION","RA assignment register","Effective-dated staff-to-floor relationships")
    _notice()
    editable = _write_ready()
    rows = admin_db.staffing()
    current = [r for r in rows if r["status"]=="active" and r["start_date"]<=as_of<r["end_date"]]
    p.facts([("Assignment records",len(rows)),("Active on reference date",len(current)),("Reference date",as_of)])
    p.section("01 / Assignment periods")
    p.staffing_chart(rows,"staffing_periods")
    st.caption("Schedule includes stored active, inactive and cancelled records; only active records spanning the reference date count toward coverage.")
    p.section("02 / Assignment register")
    _table(rows,order=["building_name","floor_number","display_name","status","start_date","end_date","staff_floor_assignment_id"])
    if not editable:
        return
    staff = {r["staff_id"]: r["display_name"] for r in admin_db.ra_staff()}
    floors = {r["floor_id"]: f"{r['building_name']} | floor {r['floor_number']}" for r in admin_db.floors()}
    if not staff or not floors:
        st.warning("RA or floor reference data is missing.")
        return
    p.section("03 / Record actions")
    with st.expander("Create RA coverage assignment"):
        with st.form("new_staffing"):
            fields = _staff_fields(staff, floors, as_of)
            if st.form_submit_button("Create assignment"):
                _action(admin_db.create_staffing, *fields)
    choices = {r["staff_floor_assignment_id"]: r for r in rows}
    if choices:
        with st.expander("Edit or deactivate coverage assignment"):
            selected = st.selectbox("Assignment", list(choices), key="edit_staffing")
            with st.form("staff_" + selected):
                fields = _staff_fields(staff, floors, as_of, choices[selected])
                if st.form_submit_button("Save assignment changes"):
                    _action(admin_db.update_staffing, selected, *fields)
    st.caption("Active overlapping assignments for the same RA are rejected by PostgreSQL. "
               "Inactive/cancelled assignments no longer count as active coverage.")


def demand_page(as_of):
    p.page_header("07 / ANALYSIS","Demand and eligible supply",f"Pending move dates from {as_of} · grouped by building and room type")
    end = st.date_input("Common proposed stay end (exclusive)", value=DEFAULT_STAY_END)
    if end <= as_of:
        st.warning("Choose an end date after the reference date.")
        return
    rows = demand.demand_by_building(as_of, end)
    if rows:
        gaps = [r for r in rows if r["pressure_gap"]>0 or r["requests_without_match"]>0]
        p.brief(f"{len(gaps)} of {len(rows)} preference segments show a positive gap or unmatched requests.")
        p.section("01 / Candidate supply comparison")
        p.demand_chart(rows,"demand_comparison")
        p.section("02 / Pressure register")
        _table(rows,order=["building_name","room_type_name","interested_requests","distinct_eligible_beds","pressure_gap","requests_without_match","first_choice_requests"])
    else:
        st.info("No ranked pending requests in this date window.")
    st.caption("Requests can appear in multiple preference segments. Distinct candidate beds are counted once "
               "per segment, not reserved. A zero gap does not prove all requests can be matched simultaneously; "
               "individual eligibility and overlapping candidate sets matter.")
