"""HousingOps Streamlit dashboard with private development editing. Run: python -m streamlit run app/dashboard.py."""
from __future__ import annotations
import sys
from datetime import date
from dataclasses import asdict
from uuid import uuid4
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st
from app import repository, admin_pages, transfer_actions, presentation as p
from app.workflow import TransferPreflightError
from app.admin_validation import AdminError
from app.logic import DEMO_DATE, DEFAULT_STAY_END, as_currency, scenario_totals, sum_column, checkpoint_dates

st.set_page_config(page_title="HousingOps | Operational Register", layout="wide")
p.install_style()

NAV = (
    ("CAMPUS / 01–03", (("Overview","01  Overview"),("Bed availability","02  Bed availability"),("RA coverage","03  RA coverage"))),
    ("ADMINISTRATION / 04–06", (("Room-change matching","04  Mobility Engine"),("Request management","05  Request management"),("RA staffing management","06  RA staffing"))),
    ("ANALYSIS / 07–08", (("Demand and supply","07  Demand & supply"),("Historical occupancy","08  Historical occupancy"))),
)
if "ho_page" not in st.session_state:
    st.session_state["ho_page"] = "Overview"

def navigate(target):
    st.session_state["ho_page"] = target

with st.sidebar:
    st.markdown("### HousingOps.")
    st.caption("RESIDENTIAL OPERATIONS / REGISTER")
    for group, pages in NAV:
        p.section(group)
        for value, label in pages:
            st.button(label, key="nav_"+value, use_container_width=True,
                      type="primary" if st.session_state["ho_page"] == value else "secondary",
                      on_click=navigate, args=(value,))
    p.section("REFERENCE DATE")
    as_of = st.date_input(
        "Operational reference date", value=DEMO_DATE,
        help="The fictional dataset was generated for 2026-10-28. Other dates query stored assignment intervals.",
    )
    st.caption("Development editing requested" if repository.writes_enabled() else "Read-only baseline")
    st.caption("Fictional residents, inventory, staffing and requests. Public historical aggregate counts: 2022–24.")
page = st.session_state["ho_page"]

if not isinstance(as_of, date):
    st.error("Select one valid reference date.")
    st.stop()


def show_table(rows, empty_message="No matching rows.", **kwargs):
    p.table(rows, empty_message, **kwargs)


def overview():
    p.page_header("01 / CAMPUS","Current conditions", f"Operational briefing · {as_of:%d %b %Y} · modeled inventory")
    rows = repository.inventory_on(as_of)
    if not rows:
        st.info("No modeled buildings are available.")
        return
    floors = repository.ra_coverage_on(as_of)
    gaps = [r for r in floors if not r["covered"]]
    total = sum_column(rows,"total_beds")
    occupied = sum_column(rows,"occupied_beds")
    vacant = sum_column(rows,"available_beds")
    p.brief(f"{occupied:,} of {total:,} modeled beds occupied. {vacant:,} spaces available.")
    st.caption(f"{occupied/total:.1%} occupancy" if total else "No modeled capacity")
    left, right = st.columns([2.2,1])
    with left:
        p.section("01 / Residential inventory")
        p.inventory_chart(rows,"overview_inventory")
        show_table(rows, order=["building_name","total_beds","occupied_beds","available_beds"])
    with right:
        p.section("02 / Coverage exceptions")
        p.brief(f"{len(floors)-len(gaps)} of {len(floors)} floors covered")
        if not floors:
            st.info("No modeled floors.")
        elif not gaps:
            st.success("All modeled floors have active RA coverage.")
        for row in gaps:
            p.exception(row["building_name"], row["floor_number"])
        st.caption("Coverage rule: at least one active RA on the reference date.")
    p.section("03 / Vacancy outlook")
    future = repository.vacancy_checkpoints(as_of)
    if future:
        totals = scenario_totals(future)
        p.facts([(f"{when:%d %b} / {label}",f"{totals[label]} beds")
                 for label,when in checkpoint_dates(as_of) if label in totals])
    st.caption("Confirmed fictional assignment checkpoints; not a forecast of real student movements. Sections are queried separately.")


def availability():
    p.page_header("02 / CAMPUS","Bed availability",f"Inventory checkpoints · {as_of:%d %b %Y}")
    rows = repository.vacancy_checkpoints(as_of)
    if not rows:
        st.info("No modeled beds found.")
        return
    totals = scenario_totals(rows)
    checkpoints = checkpoint_dates(as_of)
    p.facts([(f"{when:%d %b} / {label}",f"{totals[label]} available")
             for label,when in checkpoints if label in totals])
    p.section("01 / Vacancy trajectory")
    p.vacancy_chart(rows,"availability_trajectory")
    p.section("02 / Inventory register")
    frame = pd.DataFrame(rows).pivot(index="building_name",columns="checkpoint",values="available_beds")
    frame = frame.reindex(columns=[label for label,_ in checkpoints])
    frame = frame.rename(columns={label:f"{when:%d %b} ({label})" for label,when in checkpoints})
    show_table(frame.reset_index().to_dict("records"))
    with st.expander("All dated inventory records"):
        show_table(rows,order=["building_name","check_date","checkpoint","available_beds","occupied_beds","total_beds"])
    st.caption("Each point is a snapshot. Availability between checkpoints and for an entire stay is not guaranteed.")


def ra_coverage():
    p.page_header("03 / CAMPUS","RA floor coverage",f"Effective date · {as_of:%d %b %Y}")
    rows = repository.ra_coverage_on(as_of)
    gaps = [r for r in rows if not r["covered"]]
    p.brief(f"{len(rows)-len(gaps)} of {len(rows)} modeled floors covered; {len(gaps)} uncovered.")
    if rows:
        st.caption(f"{(len(rows)-len(gaps))/len(rows):.1%} coverage under the demonstration rule")
    p.section("01 / Residential sections")
    p.floor_matrix(rows)
    p.section("02 / Uncovered floors")
    show_table([{"building_name":r["building_name"],"floor_number":r["floor_number"]} for r in gaps],
               "Every modeled floor has active RA coverage on this date." if rows else "No modeled floors.")
    with st.expander("All floor coverage records"):
        show_table(rows)
    st.caption("RA schedules and coverage policy are fictional.")


def matching():
    p.page_header("04 / ADMINISTRATION","Housing Mobility Engine","Transfer dossier · ranked full-stay candidates and atomic approval")
    editing = repository.writes_enabled()
    if editing:
        st.warning("Private fictional development database only. Approval changes assignments and writes an audit record. This is not authentication.")
        audit_ready = transfer_actions.audit_table_exists()
        receipt = st.session_state.get("last_transfer_receipt")
        if receipt is not None:
            st.success("Transfer committed: " + receipt.request_id)
            p.section("Committed transfer / "+receipt.request_id)
            p.facts([("Resident",receipt.resident_id),("Semester rate",as_currency(receipt.semester_rate_usd)),("Preference rank",receipt.preference_rank)])
            p.transfer_transition(receipt.previous_bed_id,receipt.destination_bed_id,receipt.move_date,receipt.stay_end)
            st.caption("Source shortened · Destination created · Request approved · Audit recorded")
            with st.expander("Committed assignment identifiers"):
                show_table([asdict(receipt)])
            if st.button("Dismiss receipt"):
                del st.session_state["last_transfer_receipt"]
                st.rerun()
        if audit_ready:
            with st.expander("Transfer approval history"):
                audits = transfer_actions.recent_approvals()
                if audits:
                    indexed = {r["request_id"]:r for r in audits}
                    audit_id = st.selectbox("Inspect committed transfer", list(indexed), key="audit_record_select")
                    record = indexed[audit_id]
                    p.facts([("Request",record["request_id"]),("Resident",record["resident_id"]),
                             ("Semester rate",as_currency(record["semester_rate_usd"])),("Rank",record["preference_rank"])])
                    p.transfer_transition(record["previous_bed_id"],record["destination_bed_id"],record["move_date"],record["stay_end"])
                    p.facts([("Actor",record["approved_by"]),("Recorded at",record["approved_at"])])
                show_table(audits, "No approved transfers yet.", order=["request_id","resident_id","previous_bed_id","destination_bed_id","move_date","stay_end","semester_rate_usd","preference_rank","approved_at"])
        else:
            st.warning("Approval unavailable: apply sql/07_transfer_approval.sql on the development branch.")
    else:
        audit_ready = False
        st.info("Read-only mode. No transfers or reservations can be committed.")
        st.session_state.pop("last_transfer_receipt", None)
    requests = repository.pending_requests()
    if not requests:
        st.info("No pending requests were found.")
        return
    by_id = {r["request_id"]: r for r in requests}
    p.section("01 / Request conditions")
    selected = st.selectbox("Pending request", list(by_id))
    request = by_id[selected]
    p.facts([("Scenario",request["demo_scenario"].replace("_"," ")),("Move date",request["desired_move_date"]),
             ("Room type",request["room_type_name"]),("Budget ceiling",as_currency(request["max_semester_price_usd"])),
             ("Preferred floor",request["preferred_floor_number"] if request["preferred_floor_number"] is not None else "Any")])
    end = st.date_input("Proposed stay end (exclusive)", value=DEFAULT_STAY_END, key="end_date")
    if not isinstance(end, date) or end <= request["desired_move_date"]:
        st.warning("The proposed stay end must follow the request's desired move date.")
        st.session_state.pop("transfer_review", None)
        return
    rows = repository.matching_beds(selected, request["desired_move_date"], end)
    p.section("02 / Ranked destinations")
    p.brief(f"{len(rows)} eligible candidate beds for the entire proposed stay")
    show_table(rows, "No candidate bed meets all constraints throughout this stay.", order=["preference_rank","building_name","floor_number","room_number","bed_id","semester_rate_usd","room_type_name"])
    if not rows:
        st.session_state.pop("transfer_review", None)
        return
    p.section("03 / Assignment transition")
    with st.expander("Review a possible transfer", expanded=True):
        st.caption("Review the proposed changes first. The stay end must equal the existing assignment end. No changes occur during preview.")
        by_bed = {str(row["bed_id"]): row for row in rows}
        destination = st.selectbox(
            "Candidate bed", options=list(by_bed),
            format_func=lambda bed: (
                f"{bed} | {by_bed[bed]['building_name']} room {by_bed[bed]['room_number']}"
            ), key="transfer_preview_bed_" + selected,
        )
        selection = (selected, destination, end, editing)
        if st.session_state.get("transfer_review_selection") != selection:
            st.session_state.pop("transfer_review", None)
            st.session_state["transfer_review_selection"] = selection
        if st.button("Build read-only transfer preview", key="preview_transfer"):
            st.session_state.pop("transfer_review", None)
            try:
                proposal = transfer_actions.refresh_preview(selected, destination, end)
            except TransferPreflightError as exc:
                st.warning(str(exc))
            else:
                st.session_state["transfer_review"] = proposal
                st.session_state["transfer_review_nonce"] = uuid4().hex
        proposal = st.session_state.get("transfer_review")
        if proposal is not None:
            st.success("Preflight checks passed for the reviewed snapshot.")
            st.write(
                f"Resident {proposal.resident_id}: proposed move to "
                f"{proposal.destination_building}, room {proposal.destination_room} ({proposal.destination_bed_id})."
            )
            p.facts([("Resident",proposal.resident_id),("Destination rate",as_currency(proposal.destination_semester_rate_usd)),
                     ("Preference rank",by_bed[destination]["preference_rank"])])
            p.transfer_transition(proposal.previous_bed_id,proposal.destination_bed_id,
                                  proposal.proposed_new_start_date,proposal.proposed_new_end_date,proposal.previous_start_date)
            show_table(proposal.as_rows())
            st.caption("Preview only. The transaction revalidates business rules; availability can change before approval.")
            if editing and audit_ready:
                p.section("04 / Commit transaction")
                nonce = st.session_state["transfer_review_nonce"]
                with st.form("approve_transfer_" + nonce):
                    st.caption("Approving actor: local-demo-admin (fictional demonstration label, not verified identity).")
                    confirmed = st.checkbox("I reviewed the proposed transfer and confirm the database changes.")
                    submitted = st.form_submit_button("Approve transfer", type="primary")
                if submitted:
                    if not confirmed:
                        st.warning("Confirm the reviewed transfer first.")
                    else:
                        try:
                            result = transfer_actions.approve_reviewed(proposal, confirmed)
                        except (AdminError, TransferPreflightError) as exc:
                            st.warning(str(exc))
                            st.session_state.pop("transfer_review", None)
                        else:
                            st.session_state["last_transfer_receipt"] = result
                            st.session_state.pop("transfer_review", None)
                            st.rerun()


def history():
    p.page_header("08 / ANALYSIS","Historical occupancy","Observed public aggregate records · Fall 2022 to Summer 2024")
    rows = repository.historical_totals()
    if not rows:
        st.info("No historical occupancy observations found.")
        return
    p.section("01 / Chronological record")
    p.history_chart(rows,"historical_totals")
    show_table(rows,order=["term_name","total_occupied_spaces","properties_reported"])
    p.section("02 / Property comparison")
    with st.expander("Property-level records",expanded=True):
        details = repository.historical_by_property()
        if details:
            property_name = st.selectbox("Property", sorted({r["property_name"] for r in details}))
            selected = [r for r in details if r["property_name"] == property_name]
            p.history_chart(selected,"historical_property",field="occupied_spaces")
            show_table(selected,order=["property_name","term_name","occupied_spaces"])
        else:
            st.info("No property-level records.")
    st.caption("Occupied-space counts only. Not vacancy rates, current occupancy or statistical forecasts.")


try:
    if page == "Overview":
        overview()
    elif page == "Bed availability":
        availability()
    elif page == "RA coverage":
        ra_coverage()
    elif page == "Room-change matching":
        matching()
    elif page == "Request management":
        admin_pages.request_management(as_of)
    elif page == "RA staffing management":
        admin_pages.staffing_management(as_of)
    elif page == "Demand and supply":
        admin_pages.demand_page(as_of)
    else:
        history()
except repository.DatabaseNotConfigured as exc:
    st.error(str(exc))
    st.stop()
except Exception:
    st.error(
        "Could not read the database. Check the private .env connection string, "
        "Neon branch status and schema. Raw database errors are hidden for security."
    )
    st.stop()
