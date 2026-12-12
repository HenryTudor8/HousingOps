"""HousingOps Operational Register: presentation only; no database access or writes."""
from __future__ import annotations

from html import escape
from decimal import Decimal
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

PAPER = "#F5F4EF"
INK = "#272D29"
MOSS = "#315D50"
OXIDE = "#9A4B2B"
MUTED = "#59645B"
RULE = "#C9CDC3"
LIMESTONE = "#E6E8E1"
NEUTRAL = "#9DA69B"

LABELS = {
    "building_name": "Building", "floor_number": "Floor", "room_number": "Room",
    "room_type_name": "Room type", "bed_id": "Bed ID", "resident_id": "Resident ID",
    "display_name": "Name", "request_id": "Request ID", "status": "Status",
    "created_date": "Created", "desired_move_date": "Move date", "preferred_floor_number": "Preferred floor",
    "preferred_buildings": "Ranked buildings", "max_semester_price_usd": "Budget ceiling",
    "semester_rate_usd": "Semester rate", "preference_rank": "Building preference", "demo_scenario": "Scenario",
    "total_beds": "Modeled beds", "occupied_beds": "Occupied", "available_beds": "Available",
    "check_date": "Date", "checkpoint": "Checkpoint", "covered": "Coverage",
    "staff_floor_assignment_id": "Assignment ID", "staff_id": "RA ID", "floor_id": "Floor ID",
    "start_date": "Starts", "end_date": "Ends (exclusive)", "move_date": "Effective move",
    "stay_end": "Stay end (exclusive)", "previous_assignment_id": "Previous assignment",
    "new_assignment_id": "New assignment", "previous_bed_id": "Origin bed",
    "destination_bed_id": "Destination bed", "approved_by": "Actor", "approved_at": "Recorded at",
    "academic_year": "Academic year", "term_code": "Term code", "term_name": "Term",
    "calendar_year": "Year", "season": "Season", "property_name": "Property",
    "properties_reported": "Properties", "total_occupied_spaces": "Occupied spaces",
    "occupied_spaces": "Occupied spaces", "interested_requests": "Interested requests",
    "first_choice_requests": "First choices", "distinct_eligible_beds": "Candidate beds",
    "requests_without_match": "No match", "pressure_gap": "Pressure gap",
    "step": "Proposed change", "reference": "Reference",
}

def install_style():
    # Only style our own markup plus the main layout margin; no widget DOM hacks.
    st.markdown("""
<style>
.block-container {max-width: 1440px; padding-top: 4.3rem; padding-bottom: 2.5rem;}
.ho-kicker {font-size:.8rem; letter-spacing:.055em; font-weight:600; color:#59645B; margin:0 0 .25rem;}
.ho-title {font-size:1.65rem; font-weight:600; line-height:1.25; letter-spacing:-.035em; margin:0 0 .4rem;}
.ho-page {border-bottom:1px solid #A4ACA0; padding-bottom:.65rem; margin-bottom:.15rem;}
.ho-section {font-size:.79rem; letter-spacing:.065em; font-weight:650; text-transform:uppercase; border-top:1px solid #A4ACA0; padding-top:.5rem; margin:.3rem 0 .2rem;}
.ho-brief {font-size:1.12rem; line-height:1.4; margin:0; font-weight:500;}
.ho-note {font-size:.82rem; color:#59645B; line-height:1.45;}
.ho-facts {display:flex; flex-wrap:wrap; gap:.5rem 1.5rem; border-bottom:1px solid #C9CDC3; padding:.15rem 0 .65rem;}
.ho-fact {min-width:6.5rem; flex:1 0 auto;}
.ho-fact small {display:block; font-size:.8rem; color:#465148;}
.ho-fact span {font-size:.97rem; font-variant-numeric:tabular-nums; font-weight:550; overflow-wrap:anywhere;}
.ho-mono {font-family:ui-monospace,Consolas,monospace; font-variant-numeric:tabular-nums;}
.ho-exception {border-left:3px solid #9A4B2B; padding:.1rem .65rem; margin:.4rem 0;}
.ho-exception small {display:block;color:#9A4B2B;font-size:.76rem;}
.ho-matrix {border-collapse:collapse;width:100%;font-size:.83rem;table-layout:fixed;}
.ho-matrix th,.ho-matrix td {padding:.55rem .35rem;border:1px solid #C9CDC3;text-align:center;overflow-wrap:anywhere;}
.ho-matrix th {font-weight:600;background:#E6E8E1;}
.ho-matrix .gap {background:#F0DFD2;color:#803D23;font-weight:600;}
.ho-matrix .covered {background:#DCE5D9;color:#315D50;}
.ho-matrix .absent {background:transparent;color:#59645B;}
.ho-transition {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);border-bottom:1px solid #C9CDC3;margin:.3rem 0 .5rem;}
.ho-origin,.ho-dest {padding:.6rem .55rem .55rem 0; min-width:0; overflow-wrap:anywhere;}
.ho-origin {border-top:5px solid #9DA69B;}
.ho-dest {border-top:5px solid #315D50;border-left:1px solid #A4ACA0;padding-left:.65rem;}
.ho-transition small {display:block;font-size:.83rem;color:#465148;}
.ho-transition strong {display:block;font-size:1rem;margin:.25rem 0;font-family:ui-monospace,Consolas,monospace;}
.ho-waypoint {font-size:.8rem;font-variant-numeric:tabular-nums;color:#315D50;margin:.1rem 0 .35rem;}
.ho-facts {gap:.45rem 1rem;}
.ho-fact {flex:1 1 8rem;min-width:0;}
.ho-matrix th,.ho-matrix td {padding:.38rem .2rem;}
.ho-record {border-bottom:1px solid #C9CDC3;padding:.55rem 0;overflow-wrap:anywhere;}
.ho-record strong {font-weight:600;}
.ho-record small {display:block;color:#465148;font-size:.82rem;line-height:1.45;}
.ho-matrix .number {font-variant-numeric:tabular-nums;text-align:right;}
@media(max-width:700px) {
 .block-container {padding-left:1rem;padding-right:1rem;padding-top:4.4rem;}
 .ho-transition {grid-template-columns:1fr;}
 .ho-dest {border-left:0;padding-left:0;}
 .ho-matrix {font-size:.72rem;}
 .ho-fact {flex:1 1 40%;}
}
</style>
""", unsafe_allow_html=True)

def _e(value):
    return escape(str(value), quote=True)

def page_header(code, title, context):
    st.markdown(f'<div class="ho-page"><div class="ho-kicker">{_e(code)}</div><div role="heading" aria-level="1" class="ho-title">{_e(title)}</div><div class="ho-note">{_e(context)}</div></div>', unsafe_allow_html=True)

def section(label):
    st.markdown(f'<div role="heading" aria-level="2" class="ho-section">{_e(label)}</div>', unsafe_allow_html=True)

def brief(text):
    st.markdown(f'<p class="ho-brief">{_e(text)}</p>', unsafe_allow_html=True)

def facts(pairs):
    parts = "".join(f'<div class="ho-fact"><small>{_e(k)}</small><span>{_e(v)}</span></div>' for k,v in pairs)
    st.markdown(f'<div class="ho-facts">{parts}</div>', unsafe_allow_html=True)

def exception(building, floor):
    st.markdown(f'<div class="ho-exception">{_e(building)} / Floor {_e(floor)}<small>RA coverage required</small></div>', unsafe_allow_html=True)

def table(rows, empty="No records match the selection.", order=None, height=None):
    if not rows:
        st.info(empty)
        return
    frame = pd.DataFrame(rows).copy()
    if order:
        first = [c for c in order if c in frame.columns]
        frame = frame[first + [c for c in frame.columns if c not in first]]
    config = {}
    for col in frame.columns:
        label = LABELS.get(col, col.replace("_", " ").capitalize())
        if col in ("semester_rate_usd", "max_semester_price_usd"):
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
            config[col] = st.column_config.NumberColumn(label, format="$%.2f")
        elif col == "covered":
            frame[col] = frame[col].map(lambda v: "Covered" if v else "Gap")
            config[col] = st.column_config.TextColumn(label)
        elif col == "status":
            frame[col] = frame[col].map(lambda v: str(v).capitalize())
            config[col] = st.column_config.TextColumn(label)
        else:
            if col in ("total_occupied_spaces","occupied_spaces"):
                config[col] = st.column_config.NumberColumn(label,format="localized")
            else:
                config[col] = label
    kwargs = {"height": height} if height else {}
    st.dataframe(frame, hide_index=True, use_container_width=True, column_config=config, **kwargs)

def chart(fig, key, height=280):
    fig.update_layout(
        template="plotly_white", paper_bgcolor=PAPER, plot_bgcolor=PAPER,
        font={"family":"Arial, sans-serif","size":12,"color":INK},
        margin={"l":12,"r":32,"t":18,"b":100}, height=height+75,
        legend={"orientation":"h","y":-0.32,"yanchor":"top","x":0,"xanchor":"left","font":{"size":11}},
        hoverlabel={"bgcolor":PAPER,"font_color":INK},
    )
    fig.update_xaxes(gridcolor=RULE, zerolinecolor=RULE, automargin=True)
    fig.update_yaxes(gridcolor=RULE, zerolinecolor=RULE, automargin=True)
    st.plotly_chart(fig, use_container_width=True, theme=None,
                    config={"displayModeBar":False}, key=key)

def inventory_chart(rows, key):
    names = [r["building_name"] for r in rows]
    fig = go.Figure()
    for label, field, color in [("Occupied","occupied_beds",NEUTRAL),("Available","available_beds",MOSS)]:
        vals = [r[field] for r in rows]
        fig.add_bar(y=names,x=vals,name=label,orientation="h",marker_color=color,
                    text=[str(v) if v else "" for v in vals],textposition="inside",
                    hovertemplate="%{y}: %{x} beds<extra>"+label+"</extra>")
    fig.update_layout(barmode="stack",bargap=.42)
    fig.update_yaxes(autorange="reversed",showgrid=False)
    fig.update_xaxes(title="Modeled beds",rangemode="tozero")
    chart(fig,key,225)

def vacancy_chart(rows, key):
    fig = go.Figure()
    for i, name in enumerate(sorted({r["building_name"] for r in rows})):
        subset = sorted([r for r in rows if r["building_name"] == name], key=lambda r:r["check_date"])
        fig.add_scatter(x=[r["check_date"] for r in subset],y=[r["available_beds"] for r in subset],
            mode="lines+markers",name=name,line={"color":[MOSS,"#657C68","#946A46","#5C6570"][i%4],"width":2,
            "dash":["solid","dash","dot","dashdot"][i%4]},marker={"size":7})
    fig.update_xaxes(tickmode="array",tickvals=sorted({r["check_date"] for r in rows}),tickformat="%d %b",title="Checkpoint date")
    fig.update_yaxes(title="Available beds",rangemode="tozero",dtick=2, range=[0,max(r["available_beds"] for r in rows)+2])
    chart(fig,key,300)

def floor_matrix(rows):
    if not rows:
        st.info("No modeled floors."); return
    buildings = sorted({r["building_name"] for r in rows})
    floors = sorted({int(r["floor_number"]) for r in rows},reverse=True)
    values = {(r["building_name"],int(r["floor_number"])):bool(r["covered"]) for r in rows}
    head = "<tr><th scope='col'>Floor</th>" + "".join(f"<th scope='col'>{_e(b)}</th>" for b in buildings) + "</tr>"
    body = []
    for f in floors:
        cells = [f"<th scope='row'>{f:02d}</th>"]
        for b in buildings:
            v = values.get((b,f))
            css, label = ("absent","Not modeled") if v is None else (("covered","Covered") if v else ("gap","No RA"))
            cells.append(f'<td class="{css}">{label}</td>')
        body.append("<tr>"+"".join(cells)+"</tr>")
    st.markdown('<table class="ho-matrix" aria-label="Schematic building floor coverage"><thead>'+head+
                "</thead><tbody>"+"".join(body)+"</tbody></table>",unsafe_allow_html=True)
    st.caption("Schematic floor coverage, not a physical floor plan. Not modeled means no floor record.")

def transfer_transition(origin, destination, move, end, origin_start=None):
    left = f"Starts {origin_start}; ends {move}" if origin_start else f"Ends {move}"
    st.markdown(f'<div class="ho-transition"><div class="ho-origin"><small>ORIGIN / previous assignment</small><strong>{_e(origin)}</strong><small>{_e(left)}</small></div><div class="ho-dest"><small>DESTINATION / new assignment</small><strong>{_e(destination)}</strong><small>Starts {_e(move)}; ends {_e(end)}</small></div></div><p class="ho-waypoint">Shared effective boundary: <span class="ho-mono">{_e(move)}</span> · End dates exclusive · Schematic, not to scale</p>',unsafe_allow_html=True)

def staffing_chart(rows, key, as_of=None, floors=None):
    if not rows: return
    frame = pd.DataFrame(rows).copy()
    frame["starts"] = pd.to_datetime(frame["start_date"])
    frame["ends"] = pd.to_datetime(frame["end_date"])
    frame["location"] = frame["building_name"]+" / F"+frame["floor_number"].map(lambda v:f"{int(v):02d}")
    frame["state"] = frame["status"].str.capitalize()
    fig = px.timeline(frame,x_start="starts",x_end="ends",y="location",color="state",
         color_discrete_map={"Active":MOSS,"Inactive":NEUTRAL,"Cancelled":OXIDE},
         hover_data=["display_name","staff_id","state"],labels={"state":"Coverage status"})
    if floors:
        locations = sorted({f'{r["building_name"]} / F{int(r["floor_number"]):02d}' for r in floors})
        fig.update_yaxes(categoryorder="array",categoryarray=locations)
        fig.add_scatter(x=[None]*len(locations),y=locations,mode="markers",showlegend=False,hoverinfo="skip")
        fig.update_yaxes(range=[len(locations)-.5,-.5])
    else:
        fig.update_yaxes(autorange="reversed")
    fig.update_yaxes(title=None,showgrid=False)
    if as_of:
        fig.add_shape(type="line",x0=str(as_of),x1=str(as_of),y0=0,y1=1,yref="paper",
                      line={"color":OXIDE,"width":1.5,"dash":"dot"})
    fig.update_xaxes(title="Assignment period (end exclusive)",tickformat="%d %b %y")
    chart(fig,key,min(650,max(260,35*frame["location"].nunique()+100)))

def demand_chart(rows, key):
    labels=[r["building_name"]+" / "+r["room_type_name"] for r in rows]
    fig=go.Figure()
    for label,field,color in [("Interested requests","interested_requests",NEUTRAL),("Distinct candidate beds","distinct_eligible_beds",MOSS)]:
        vals=[r[field] for r in rows]
        fig.add_bar(y=labels,x=vals,name=label,orientation="h",marker_color=color,text=vals,textposition="outside",textangle=0,cliponaxis=False)
    fig.update_layout(barmode="group",bargap=.25)
    fig.update_yaxes(autorange="reversed",showgrid=False)
    fig.update_xaxes(title="Count",range=[0,max(max(r["interested_requests"],r["distinct_eligible_beds"]) for r in rows)*1.2+1])
    chart(fig,key,min(720,max(260,44*len(rows)+85)))

def history_chart(rows, key, field="total_occupied_spaces"):
    if not rows: return
    names=[r["term_name"] for r in rows]
    fig=go.Figure(go.Scatter(x=names,y=[r[field] for r in rows],mode="lines+markers",
                            line={"color":MOSS,"width":2},marker={"size":8},
                            hovertemplate="%{x}: %{y:,} occupied spaces<extra></extra>"))
    fig.update_xaxes(type="category",categoryorder="array",categoryarray=names,tickvals=names,ticktext=[n.replace(" ","<br>",1) for n in names],tickangle=0,showgrid=False)
    fig.update_yaxes(title="Occupied spaces",rangemode="tozero",tickformat=",")
    chart(fig,key,290)


def fmt_date(value):
    return value.strftime("%d %b %Y") if hasattr(value,"strftime") else str(value)


def record(title, details):
    st.markdown('<div class="ho-record"><strong>'+_e(title)+'</strong>'+
        "".join("<small>"+_e(detail)+"</small>" for detail in details)+"</div>",unsafe_allow_html=True)


def vacancy_matrix(rows, checkpoints):
    names = sorted({r["building_name"] for r in rows})
    lookup = {(r["building_name"],r["checkpoint"]):r["available_beds"] for r in rows}
    head = "<tr><th scope='col'>Hall</th>"+"".join(f"<th scope='col'>{when:%d %b}<br>{_e('Ref.' if label=='Today' else label.replace(' days','d'))}</th>" for label,when in checkpoints)+"</tr>"
    body = []
    for name in names:
        body.append("<tr><th scope='row'>"+_e(name)+"</th>"+"".join("<td class='number'>"+_e(lookup.get((name,label),"n/a"))+"</td>" for label,_ in checkpoints)+"</tr>")
    st.markdown('<table class="ho-matrix" aria-label="Available beds by checkpoint"><thead>'+head+"</thead><tbody>"+"".join(body)+"</tbody></table>",unsafe_allow_html=True)
