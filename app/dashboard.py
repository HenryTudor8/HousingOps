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
from app import repository, admin_pages, transfer_actions, mobility_context, presentation as p
from app.workflow import TransferPreflightError
from app.admin_validation import AdminError
from app.logic import DEMO_DATE, DEFAULT_STAY_END, as_currency, scenario_totals, sum_column, checkpoint_dates

st.set_page_config(page_title="HousingOps | Operational Register", layout="wide", initial_sidebar_state="collapsed")
p.install_style()

NAV = (
    ("CAMPUS / 01–03", (("Overview","01  Overview"),("Bed availability","02  Bed availability"),("RA coverage","03  RA coverage"))),
    ("ADMINISTRATION / 04–06", (("Room-change matching","04  Mobility Engine"),("Request management","05  Request management"),("RA staffing management","06  RA staffing"))),
    ("ANALYSIS / 07–08", (("Demand and supply","07  Demand & supply"),("Historical occupancy","08  Historical occupancy"))),
)
# Native top-level index avoids a permanent sidebar and phone drawer.
st.markdown("### HousingOps.")
labels = {value:label+" / "+group.split(" / ")[0].title()
          for group,pages in NAV for value,label in pages}
nav, ref_date = st.columns([2,1])
with nav:
    page = st.selectbox("Workspace index", list(labels), format_func=labels.get, key="ho_page")
with ref_date:
    as_of = st.date_input("Operational reference date", value=DEMO_DATE,
        help="Reference date for fictional operations; not the date of the historical archive.")
if st.session_state.get("ho_previous_page") != page:
    st.session_state.pop("transfer_review",None)
    st.session_state["ho_previous_page"] = page
st.caption(("Private development editing" if repository.writes_enabled() else "Read-only baseline")
           + " · Fictional operations / public historical counts (2022–24)")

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
    p.section("01 / Vacancy outlook")
    future = repository.vacancy_checkpoints(as_of)
    if future:
        totals = scenario_totals(future)
        p.facts([(f"{when:%d %b} / {'Reference day' if label=='Today' else label}",f"{totals[label]} beds")
                 for label,when in checkpoint_dates(as_of) if label in totals])
    p.section("02 / Residential inventory")
    p.inventory_chart(rows,"overview_inventory")
    for r in rows:
        p.record(r["building_name"],[f'{r["occupied_beds"]} occupied / {r["available_beds"]} available / {r["total_beds"]} modeled'])
    p.section("03 / Coverage exceptions")
    p.brief(f"{len(floors)-len(gaps)} of {len(floors)} floors covered")
    if not floors:
        st.info("No modeled floors.")
    elif not gaps:
        st.success("All modeled floors have active RA coverage.")
    for row in gaps:
        p.exception(row["building_name"], row["floor_number"])
    st.caption("At least one active RA per floor on the reference date. Vacancy checkpoints are stored assignment snapshots, not forecasts.")



def availability():
    p.page_header("02 / CAMPUS","Bed availability",f"Inventory checkpoints · {as_of:%d %b %Y}")
    rows = repository.vacancy_checkpoints(as_of)
    if not rows:
        st.info("No modeled beds found.")
        return
    totals = scenario_totals(rows)
    checkpoints = checkpoint_dates(as_of)
    p.facts([(f"{when:%d %b} / {'Reference day' if label=='Today' else label}",f"{totals[label]} available")
             for label,when in checkpoints if label in totals])
    p.section("01 / Vacancy trajectory")
    hall = st.selectbox("Show building trajectory", ["All buildings"]+sorted({r["building_name"] for r in rows}))
    p.vacancy_chart([r for r in rows if hall=="All buildings" or r["building_name"]==hall],"availability_trajectory")
    p.section("02 / Inventory register")
    p.vacancy_matrix(rows, checkpoints)
    with st.expander("All dated inventory records"):
        show_table(rows,order=["building_name","check_date","checkpoint","available_beds","occupied_beds","total_beds"])
    st.caption("Each point is a snapshot. Availability between checkpoints and for an entire stay is not guaranteed.")


def ra_coverage():
    p.page_header("03 / CAMPUS","RA floor coverage",f"Effective date · {as_of:%d %b %Y}")
    rows = repository.ra_coverage_on(as_of)
    gaps = [r for r in rows if not r["covered"]]
    p.brief(f"{len(rows)-len(gaps)} of {len(rows)} modeled floors covered; {len(gaps)} uncovered.")
    if rows:
        st.caption(f"{(len(rows)-len(gaps))/len(rows):.1%} coverage; at least one active RA per floor on the reference date")
    p.section("01 / Residential sections")
    p.floor_matrix(rows)
    p.section("02 / Uncovered floors")
    show_table([{"building_name":r["building_name"],"floor_number":r["floor_number"]} for r in gaps],
               "Every modeled floor has active RA coverage on this date." if rows else "No modeled floors.")
    with st.expander("All floor coverage records"):
        show_table(rows)
    st.caption("RA schedules and coverage policy are fictional.")


def _history(audit_ready):
    if not audit_ready:
        return
    with st.expander("Transfer approval history"):
        audits = transfer_actions.recent_approvals()
        if not audits:
            st.info("No approved transfers yet.")
            return
        indexed = {r["request_id"]:r for r in audits}
        audit_id = st.selectbox("Inspect committed transfer", list(indexed), key="audit_record_select")
        record = indexed[audit_id]
        p.facts([("Request",record["request_id"]),("Resident",record["resident_id"]),
                 ("Semester rate",as_currency(record["semester_rate_usd"])),("Building preference",record["preference_rank"])])
        p.transfer_transition(record["previous_bed_id"],record["destination_bed_id"],p.fmt_date(record["move_date"]),p.fmt_date(record["stay_end"]))
        stamp = record["approved_at"]
        p.facts([("Actor",record["approved_by"]),("Recorded at",stamp.strftime("%d %b %Y %H:%M %Z") if hasattr(stamp,"strftime") else stamp)])
        show_table(audits,order=["request_id","resident_id","previous_bed_id","destination_bed_id","move_date","stay_end","semester_rate_usd","preference_rank","approved_at"])


def _location(row):
    return f'{row["building_name"]} / F{row["floor_number"]:02d} / Room {row["room_number"]} / {row["bed_id"]}'


def matching():
    p.page_header("04 / ADMINISTRATION","Housing Mobility Engine","Transfer dossier / resident, destination, review")
    editing = repository.writes_enabled()
    audit_ready = False
    if editing:
        repository.write_database_url()
        audit_ready = transfer_actions.audit_table_exists()
        st.warning("Private fictional development only. Approval changes database records. Not authentication.")
        if not audit_ready:
            st.warning("Approval unavailable: apply sql/07_transfer_approval.sql on the development branch.")
        receipt = st.session_state.get("last_transfer_receipt")
        if receipt is not None:
            st.success("Transfer committed: "+receipt.request_id)
            p.facts([("Resident",receipt.resident_id),("Semester rate",as_currency(receipt.semester_rate_usd)),("Building preference",receipt.preference_rank)])
            p.transfer_transition(receipt.previous_bed_id,receipt.destination_bed_id,p.fmt_date(receipt.move_date),p.fmt_date(receipt.stay_end))
            st.caption("Source shortened / Destination created / Request approved / Audit recorded")
            with st.expander("Committed assignment identifiers"):
                show_table([asdict(receipt)])
            if st.button("Dismiss receipt"):
                del st.session_state["last_transfer_receipt"]
                st.rerun()
    else:
        st.info("Read-only mode. No transfers or reservations can be committed.")
        st.session_state.pop("last_transfer_receipt",None)
    requests = mobility_context.pending_dossiers()
    if not requests:
        st.session_state.pop("transfer_review",None)
        st.info("No pending requests were found.")
        _history(audit_ready)
        return
    p.section("01 / Resident and request conditions")
    search = st.text_input("Find pending request by resident or ID",key="mobility_search").strip().casefold()
    by_id = {r["request_id"]:r for r in requests if not search or search in
             (r["request_id"]+" "+r["resident_id"]+" "+r["display_name"]).casefold()}
    if not by_id:
        st.session_state.pop("transfer_review",None)
        st.info("No pending requests match this search.")
        _history(audit_ready)
        return
    previous = st.session_state.get("mobility_selected")
    if st.session_state.get("mobility_request") not in by_id:
        st.session_state["mobility_request"] = previous if previous in by_id else next(iter(by_id))
    selected = st.selectbox("Pending request",list(by_id),key="mobility_request",
        format_func=lambda k:f'{k} | {by_id[k]["resident_id"]} | {p.fmt_date(by_id[k]["desired_move_date"])} | {by_id[k]["room_type_name"]}')
    st.session_state["mobility_selected"] = selected
    request = by_id[selected]
    origins = mobility_context.origin_at_move(selected)
    origin = origins[0] if len(origins)==1 else None
    origin_label = _location(origin) if origin else "No unique confirmed assignment at requested move date"
    p.record(request["request_id"]+" / "+request["resident_id"],[request["display_name"],"Origin at requested move: "+origin_label])
    p.facts([("Move date",p.fmt_date(request["desired_move_date"])),("Room type",request["room_type_name"]),
             ("Budget ceiling",as_currency(request["max_semester_price_usd"])),
             ("Preferred floor",f'F{request["preferred_floor_number"]:02d}' if request["preferred_floor_number"] is not None else "Any"),
             ("Ordered halls"," / ".join(f"{i+1}. {name}" for i,name in enumerate(request["preferred_buildings"])) or "None"),
             ("Existing assignment end",p.fmt_date(origin["end_date"]) if origin else "Not established")])
    st.caption("Scenario: "+request["demo_scenario"].replace("_"," "))
    end = st.date_input("Proposed stay end (exclusive)",value=origin["end_date"] if origin else DEFAULT_STAY_END,key="end_date_"+selected)
    st.caption("Exploratory dates can be queried. Approval requires the proposed stay end to equal the source assignment end.")
    if not isinstance(end,date) or end<=request["desired_move_date"]:
        st.warning("Stay end must follow the requested move date.")
        st.session_state.pop("transfer_review",None)
        _history(audit_ready)
        return
    rows = repository.matching_beds(selected,request["desired_move_date"],end)
    p.section("02 / Ranked destinations")
    p.brief(f'{len(rows)} eligible candidate {"bed" if len(rows)==1 else "beds"} for the entire stay')
    st.caption("Building preference is the requested hall order, so several beds can share a rank. Ties: semester rate, building, floor, room, bed ID.")
    if not rows:
        st.session_state.pop("transfer_review",None)
        st.info("No bed satisfies all displayed constraints throughout this interval. The query does not identify which individual condition excluded each bed.")
        _history(audit_ready)
        return
    by_bed={str(r["bed_id"]):r for r in rows}
    destination=st.selectbox("Candidate bed",list(by_bed),key="transfer_preview_bed_"+selected,
        format_func=lambda k:f'{_location(by_bed[k])} | {as_currency(by_bed[k]["semester_rate_usd"])} | Preference {by_bed[k]["preference_rank"]}')
    candidate=by_bed[destination]
    p.record(_location(candidate),[f'{as_currency(candidate["semester_rate_usd"])} per semester / Building preference {candidate["preference_rank"]}',
                                   f'{as_currency(request["max_semester_price_usd"]-candidate["semester_rate_usd"])} below budget ceiling'])
    with st.expander("All eligible destinations"):
        for row in rows:
            p.record(_location(row),[f'{as_currency(row["semester_rate_usd"])} / Building preference {row["preference_rank"]}'])
    selection=(selected,destination,end,editing)
    if st.session_state.get("transfer_review_selection")!=selection:
        st.session_state.pop("transfer_review",None)
        st.session_state["transfer_review_selection"]=selection
    p.section("03 / Assignment transition")
    if st.button("Build read-only transfer preview",key="preview_transfer"):
        st.session_state.pop("transfer_review",None)
        try:
            proposal=transfer_actions.refresh_preview(selected,destination,end)
        except TransferPreflightError as exc:
            st.warning(str(exc))
        else:
            st.session_state["transfer_review"]=proposal
            st.session_state["transfer_review_nonce"]=uuid4().hex
    proposal=st.session_state.get("transfer_review")
    if proposal is not None:
        st.success("Review checks passed for this snapshot.")
        p.facts([("Resident",proposal.resident_id),("Destination rate",as_currency(proposal.destination_semester_rate_usd)),
                 ("Building preference",candidate["preference_rank"])])
        p.transfer_transition(proposal.previous_bed_id,proposal.destination_bed_id,
                              p.fmt_date(proposal.proposed_new_start_date),p.fmt_date(proposal.proposed_new_end_date),p.fmt_date(proposal.previous_start_date))
        p.record("Shorten existing assignment",[proposal.previous_assignment_id,"Ends "+p.fmt_date(proposal.proposed_previous_end_date)])
        p.record("Create destination assignment",["Starts "+p.fmt_date(proposal.proposed_new_start_date),"Ends "+p.fmt_date(proposal.proposed_new_end_date)])
        p.record("Request status",["Pending to Approved","Record approval audit in the same transaction"])
        st.caption("Preview only. The transaction independently revalidates eligibility and availability.")
        if editing and audit_ready:
            p.section("04 / Confirm transfer")
            nonce=st.session_state["transfer_review_nonce"]
            p.record(proposal.request_id+" / "+proposal.resident_id,["Origin: "+(origin_label if origin and origin["bed_id"]==proposal.previous_bed_id else proposal.previous_bed_id),
                "Destination: "+_location(candidate),"Effective: "+p.fmt_date(proposal.proposed_new_start_date),
                "Stay end: "+p.fmt_date(proposal.proposed_new_end_date),"Semester rate: "+as_currency(proposal.destination_semester_rate_usd)])
            st.caption("Actor: local-demo-admin (fictional demonstration label).")
            # Outside a form so confirmation changes the button's enabled state immediately.
            confirmed=st.checkbox("I confirm this specific transfer.",key="confirm_transfer_"+nonce)
            submitted=st.button("Approve transfer",type="primary",disabled=not confirmed,key="approve_transfer_"+nonce)
            if submitted and confirmed:
                try:
                    result=transfer_actions.approve_reviewed(proposal,confirmed)
                except (AdminError,TransferPreflightError) as exc:
                    st.session_state.pop("transfer_review",None)
                    st.session_state["transfer_notice"]=str(exc)
                    st.rerun()
                else:
                    st.session_state["last_transfer_receipt"]=result
                    st.session_state.pop("transfer_review",None)
                    st.rerun()
    if message:=st.session_state.pop("transfer_notice",None):
        st.warning(message)
    _history(audit_ready)


def history():
    p.page_header("08 / ANALYSIS","Historical occupancy","Observed public aggregate records · Fall 2022 to Summer 2024")
    rows = repository.historical_totals()
    if not rows:
        st.info("No historical occupancy observations found.")
        return
    st.caption("Occupied-space counts only; summer terms are separate observations. The operational reference date does not apply.")
    p.section("01 / Chronological record")
    p.history_chart(rows,"historical_totals")
    show_table([{k:r[k] for k in ("term_name","total_occupied_spaces","properties_reported")} for r in rows])
    with st.expander("Full term records"):
        show_table(rows)
    p.section("02 / Property history")
    with st.expander("Property-level records",expanded=True):
        details = repository.historical_by_property()
        if details:
            property_name = st.selectbox("Property", sorted({r["property_name"] for r in details}))
            selected = [r for r in details if r["property_name"] == property_name]
            p.history_chart(selected,"historical_property",field="occupied_spaces")
            show_table([{k:r[k] for k in ("term_name","occupied_spaces")} for r in selected])
            show_table(selected)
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
