"""OFFICIAL UI (Part E): Streamlit mission control for the delivery agent.

Run:  streamlit run app.py

Tabs: OEL (any Part B planner's route, played back), Rival Agent (run_game played back turn by turn with a live
SENSE/REASON/RIVAL/ACT log), Map Editor, Control Tower (project), Tower Editor (fleet / day settings for the Control Tower).
Every number comes from our Python code through src/ui_core.py (the same functions the optional HTML UI in ui/ uses).
"""
import base64
import bisect
import html
import re
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import plotly.graph_objects as go   # noqa: E402
import streamlit as st              # noqa: E402

import ui_core                      # noqa: E402
from ui_theme import THEMES         # noqa: E402

st.set_page_config(page_title="Delivery Mission Control", page_icon="🚚", layout="wide", initial_sidebar_state="expanded")

# Colours (CSS variables + Plotly), shared with the saved figures: src/ui_theme.py
GRID_H = 640                        # FIXED grid height in px: the grid never resizes or moves during playback
RIVAL_LABEL = {"none": "No rival", "smart": "Chaser (smart)"}
RIVAL_HELP = ("Our instance's rival type is a chaser. Smart chaser: lair near our route, patrol, memory of where it "
              "last saw us, cutting off our A* path, and anti-loop (no endless back-and-forth). "
              "No rival = only slip, fuel and replanning.")
MODES = {"alphabeta": "Alpha-Beta", "minimax": "Minimax", "plan_only": "Plan only"}
DIRS = {"N": "triangle-up", "S": "triangle-down", "E": "triangle-right", "W": "triangle-left"}
ICONS = {  # 24x24 vehicle glyphs; {c} = vehicle colour, {bg} = tile colour
    "truck": '<rect x="1" y="5" width="13" height="11" rx="1.5" fill="{c}"/><path d="M14.5 8.5h4l3.5 4V16h-7.5z" fill="{c}"/>'
             '<path d="M16 9.8h2.2l2 2.4H16z" fill="{bg}" opacity="0.55"/><circle cx="6" cy="17.5" r="2.4" fill="{bg}" '
             'stroke="{c}" stroke-width="1.6"/><circle cx="17.5" cy="17.5" r="2.4" fill="{bg}" stroke="{c}" stroke-width="1.6"/>',
    "car": '<path d="M2 16v-3.5l2.5-5.5h11l3.5 4.5 3 .8V16z" fill="{c}"/><path d="M6 8.5h4v3H4.8zM11.5 8.5h3.4l2.3 3h-5.7z" '
           'fill="{bg}" opacity="0.55"/><circle cx="6.5" cy="16.5" r="2.4" fill="{bg}" stroke="{c}" stroke-width="1.6"/>'
           '<circle cx="17" cy="16.5" r="2.4" fill="{bg}" stroke="{c}" stroke-width="1.6"/>'}


PARCEL_ICONS = {  # 24x24 parcel-class glyphs for the Control Tower map
    "standard": '<rect x="3" y="10" width="18" height="11" rx="1.5" fill="#e5484d"/><rect x="2" y="7" width="20" height="4" '
                'rx="1" fill="#f2555a"/><rect x="10.5" y="7" width="3" height="14" fill="#ffd54a"/><path d="M12 7C9 2 5 4 7.5 7z'
                'M12 7c3-5 7-3 4.5 0z" fill="#ffd54a" stroke="#c99a00" stroke-width=".6"/>',
    "fragile": '<path d="M6 2h12c0 6-2 10-6 10S6 8 6 2z" fill="#9ccdff" stroke="#3d8bd9" stroke-width="1"/>'
               '<path d="M11 12h2v7h-2z" fill="#3d8bd9"/><rect x="7" y="19" width="10" height="2.5" rx="1" fill="#3d8bd9"/>'
               '<path d="M8 5l3 2-1.5 2" fill="none" stroke="#fff" stroke-width="1"/>',
    "hazmat": '<path d="M12 2L23 21H1z" fill="#ffc31a" stroke="#1d1d1d" stroke-width="1.4" stroke-linejoin="round"/>'
              '<rect x="11" y="8" width="2" height="7" rx="1" fill="#1d1d1d"/><circle cx="12" cy="17.6" r="1.2" fill="#1d1d1d"/>',
    "cold_chain": '<g stroke="#7ce8bf" stroke-width="2" stroke-linecap="round"><path d="M12 2v20M3.3 7l17.4 10M3.3 17l17.4-10"/>'
                  '<path d="M9 4l3 2.5L15 4M9 20l3-2.5 3 2.5" fill="none"/></g>'}


def parcel_uri(cls):
    """A parcel-class glyph (gift box, wine glass, hazard sign, snowflake) as an SVG data URI for the fleet map."""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{PARCEL_ICONS[cls]}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


@st.cache_data(show_spinner=False)
def info():
    """Instance, group and defaults (instance.json + config.yaml), once per session."""
    return ui_core.instance_info()


INFO = info()
ss = st.session_state


def init_state():
    """Session defaults. The map edits start from the instance; the theme from the browser's theme."""
    if "init" in ss:
        return
    try:
        dark = st.context.theme.type == "dark"
    except AttributeError:
        dark = False
    ss.update(init=True, dark=dark, stops=[list(s) for s in INFO["stops"]], stations=[list(s) for s in INFO["stations"]],
              game=None, game_key=None, plan=None, plan_key=None, map_msg=None,
              last_sel=None, rival_choice="smart",
              **{f"r_{k}": v for k, v in ui_core.rival_preset("smart", INFO["game"]).items()})


init_state()


# ---------------------------------------------------------------- theme (CSS variables; no fixed heights on the page)
def inject_css(T):
    """One CSS block per theme. Only colours, cards and the fixed-height log: the page itself scrolls normally."""
    vars_ = ";".join(f"--{k}:{v}" for k, v in T.items())
    st.markdown(f"""<style>
:root {{{vars_}}}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{ background: var(--bg); color: var(--text); }}
[data-testid="stSidebar"] > div:first-child {{ background: var(--panel); border-right: 1px solid var(--border); }}
.stApp p, .stApp label, .stApp li, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stApp summary,
[data-testid="stWidgetLabel"] * , [data-testid="stCaptionContainer"] {{ color: var(--text); }}
[data-testid="stCaptionContainer"] p {{ color: var(--muted); }}
.stApp input, .stApp textarea, [data-baseweb="select"] > div, [data-baseweb="input"] > div, [data-baseweb="textarea"] {{
  background: var(--panel-2) !important; color: var(--text) !important; border-color: var(--border) !important; }}
[data-baseweb="popover"] ul, [data-baseweb="popover"] li {{ background: var(--panel) !important; color: var(--text) !important; }}
[data-testid="stButtonGroup"] button {{ background: var(--panel-2); color: var(--muted); border-color: var(--border); font-weight: 600; }}
[data-testid="stButtonGroup"] button[kind$="Active"], [data-testid="stBaseButton-segmented_controlActive"] {{ background: var(--accent); color: var(--on-accent); border-color: var(--accent); }}
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid var(--border); }}
.stTabs [data-baseweb="tab"] p {{ color: var(--muted); font-weight: 600; }}
.stTabs [aria-selected="true"] p {{ color: var(--accent); }}
.stTabs [data-baseweb="tab-highlight"] {{ background: var(--accent); }}
.stButton button, .stDownloadButton button {{ background: var(--panel-2); color: var(--text); border: 1px solid var(--border); }}
.stButton button:hover {{ border-color: var(--accent); color: var(--accent); }}
.stButton button[kind="primary"] {{ background: var(--accent); color: var(--on-accent); border-color: var(--accent); }}
[data-testid="stExpander"] details {{ background: var(--panel); border-color: var(--border); }}
[data-testid="stAlert"] p {{ color: inherit; }}
.mc-head {{ display:flex; align-items:flex-end; gap:12px; flex-wrap:wrap; }}
.mc-title {{ font-weight:700; font-size:40px; line-height:1.15; color:var(--text); }}
.mc-sub {{ font-size:16px; color:var(--muted); }}
.mc-members {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px 16px; padding:10px 14px; margin-bottom:18px;
  border:1px solid var(--border); border-radius:8px; background:var(--panel); font:12px ui-monospace,Consolas,monospace;
  color:var(--muted); }}
.mc-members b {{ color:var(--text); }}
.mc-stats {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:16px; margin-bottom:16px; }}
.mc-stat {{ background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:16px 18px; min-width:0; }}
.mc-stat .l {{ font-size:14px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.mc-stat .v {{ font-size:32px; font-weight:600; line-height:1.15; color:var(--text); white-space:nowrap; overflow:hidden;
  text-overflow:ellipsis; }}
.mc-stat .v small {{ font-size:12px; color:var(--muted); }}
.v.good {{ color:var(--success) !important; }} .v.warn {{ color:var(--warning) !important; }} .v.bad {{ color:var(--danger) !important; }}
.mc-card {{ background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:16px 20px; margin-bottom:12px; }}
.mc-card h4 {{ margin:0 0 8px; font-size:12px; letter-spacing:.06em; text-transform:uppercase; color:var(--text);
  display:flex; justify-content:space-between; align-items:center; }}
.mc-log {{ height:340px; overflow-y:auto; display:flex; flex-direction:column-reverse; background:var(--panel-2);
  border:1px solid var(--border); border-radius:8px; padding:8px 10px; font:12px/1.5 ui-monospace,Consolas,monospace; }}
.mc-log p {{ margin:0 0 3px; color:var(--text); overflow-wrap:anywhere; }}
.mc-log .t {{ color:var(--muted); }}
.SENSE b {{ color:var(--warning); }} .REASON b {{ color:var(--accent); }} .RIVAL b {{ color:var(--danger); }} .ACT b {{ color:var(--success); }}
.badge {{ font:700 11px ui-monospace,Consolas,monospace; padding:2px 8px; border-radius:6px; }}
.badge.win, .badge.live {{ color:var(--success); border:1px solid var(--success); }}
.badge.draw {{ color:var(--warning); border:1px solid var(--warning); }} .badge.loss {{ color:var(--danger); border:1px solid var(--danger); }}
.mc-kv {{ display:grid; grid-template-columns:auto 1fr; gap:3px 12px; font-size:13px; }}
.mc-kv dt {{ color:var(--muted); }} .mc-kv dd {{ margin:0; text-align:right; font-family:ui-monospace,Consolas,monospace; color:var(--text); }}
.mc-legend {{ display:flex; flex-wrap:wrap; gap:4px 14px; font-size:12px; color:var(--muted); margin-top:4px; }}
.mc-legend i {{ display:inline-block; width:11px; height:11px; border-radius:3px; margin-right:5px; vertical-align:-1px; }}
.mc-stamp {{ font:12px ui-monospace,Consolas,monospace; color:var(--text); background:var(--panel-2); border:1px solid var(--border);
  border-radius:8px; padding:6px 9px; overflow-wrap:anywhere; }}
.mc-err {{ color:var(--danger); font-size:13px; }}
.mc-h {{ font-size:18px; font-weight:600; color:var(--text); margin:10px 0 6px; }}
.mc-h .mc-sub {{ text-transform:none; letter-spacing:0; font-weight:400; }}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- header (title, group, theme toggle)
h1, h2 = st.columns([4, 1.1], vertical_alignment="center")
with h2:
    st.toggle("🌙 Dark", key="dark", help="Switch the whole app (grid, charts, log) between light and dark.")
T = THEMES["dark" if ss.dark else "light"]
inject_css(T)
with h1:
    chips = "".join(f'<span>{html.escape(n)} · CMS {html.escape(c)}</span>' for n, c in INFO["members"])
    st.markdown(f'<div class="mc-members"><b>stamp()</b>{chips}</div><div class="mc-head"><div><div class="mc-title">'
                f'Mission Control</div><div class="mc-sub">instance {INFO["instance_id"]} · {INFO["n"]}×{INFO["n"]} grid · '
                f'rival type: chaser</div></div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- sidebar: controls
def apply_rival_preset():
    """Rival radio changed: load that preset into the detail widgets (they stay editable)."""
    for k, v in ui_core.rival_preset(ss.rival_choice, INFO["game"]).items():
        ss[f"r_{k}"] = v


sb = st.sidebar
sb.markdown("#### 01 · Planner & agent")
algo = sb.selectbox("Search strategy (Route Planning)", INFO["algos"])
mode = sb.radio("Our agent near the rival", list(MODES), format_func=MODES.get, horizontal=True)
sb.markdown("#### 02 · Live parameters")
slip = sb.slider("Slip probability", 0.0, 0.5, float(INFO["slip"]), 0.01)
cap = sb.number_input("Fuel capacity", 20, 400, int(INFO["capacity"]), 5)
depth = sb.number_input("Rival search depth (plies)", 1, 8, int(INFO["depth"]))
seed = sb.number_input("Game seed", 0, 999, 0)
sb.radio("Rival", list(RIVAL_LABEL), format_func=RIVAL_LABEL.get, key="rival_choice", on_change=apply_rival_preset,
         help=RIVAL_HELP)
sb.caption({"none": "Robot alone: slip, fuel, stations, one-way streets, replanning.",
            "smart": "Same chaser + lair near our route, patrol, memory, cut-off, anti-loop."}[ss.rival_choice])
with sb.expander("Rival details"):
    st.selectbox("Lair", ["random", "near_route"], key="r_lair_mode")
    st.checkbox("Patrol when out of sight", key="r_patrol")
    st.number_input("Memory (turns)", 0, 30, key="r_memory_turns")
    st.checkbox("Anti-loop (no back-and-forth)", key="r_anti_loop",
                help="Repetition penalty + detour after a 3-fold repetition for our agent; the chaser does not mirror.")
sb.markdown("#### 03 · Twists")
tw = {"fuel": sb.toggle("Fuel limit + charging stations", INFO["twists"]["fuel"]),
      "one_way": sb.toggle("One-way streets", INFO["twists"]["one_way"]),
      "heavy_cargo": sb.toggle("Heavy Cargo (burn = 1 + parcels)", INFO["twists"]["heavy_cargo"])}

body = {"slip": slip, "capacity": int(cap), "depth": int(depth), "seed": int(seed), "twists": tw, "mode": mode, "algo": algo,
        "stops": ss.stops, "stations": ss.stations, **{k: ss[f"r_{k}"] for k in ui_core.RIVAL_KEYS}}


# ---------------------------------------------------------------- map editing (used by the "Map Editor" view)
EDIT_ACTIONS = {"stop": "Add delivery stop", "station": "Add charging station", "remove": "Remove stop / station"}


def apply_edit(action, cell):
    """Add a stop, add a station, or remove whatever is on `cell`. The edit is applied only if the WHOLE map stays valid
    (ui_core.validate_map: inside the grid, not an obstacle/the start, no duplicates, not both, reachable both ways,
    fuel-feasible); otherwise it is rejected with the reason. Why validate the whole map: one edit can break feasibility."""
    cell = [int(cell[0]), int(cell[1])]
    stops, stations = [list(x) for x in ss.stops], [list(x) for x in ss.stations]
    if action == "remove":
        if cell in stops:
            stops.remove(cell)
            what = f"removed stop {cell}"
        elif cell in stations:
            stations.remove(cell)
            what = f"removed station {cell}"
        else:
            ss.map_msg = ("err", f"{cell} is neither a stop nor a station.")
            return
    else:
        (stops if action == "stop" else stations).append(cell)
        what = f"added {action} {cell}"
    res = ui_core.validate_map({**body, "stops": stops, "stations": stations})
    if res["errors"]:
        ss.map_msg = ("err", "Rejected: " + "; ".join(res["errors"]) + (f" — {res['min_capacity']}" if res["min_capacity"] else ""))
    else:
        ss.stops, ss.stations = stops, stations
        ss.map_msg = ("ok", what[0].upper() + what[1:] + ".")


def take_click():
    """A click on the Map Editor grid applies the chosen action to that cell. The chart key changes after every click so
    the next click (even on the same cell) is a fresh selection."""
    sel = ss.get(f"edit_grid_{ss.get('edit_n', 0)}")
    pts = sel.selection.points if sel and getattr(sel, "selection", None) else []
    if pts:
        apply_edit(ss.get("edit_action", "stop"), (round(pts[0]["y"]), round(pts[0]["x"])))
        ss.edit_n = ss.get("edit_n", 0) + 1


take_click()
body["stops"], body["stations"] = ss.stops, ss.stations      # an edit made just now is used by every view below
sb.caption(INFO["stamp"])


# ---------------------------------------------------------------- computations (only when their inputs change)
plan_key = json.dumps({k: body[k] for k in ("capacity", "twists", "algo", "stops", "stations")}, sort_keys=True)
if ss.plan_key != plan_key:
    with st.spinner(f"Running {algo} …"):
        ss.plan, ss.plan_key = ui_core.run_plan(body), plan_key
game_key = json.dumps({k: v for k, v in body.items() if k != "algo"}, sort_keys=True)
if ss.game_key != game_key:
    with st.spinner("Playing one game (run_game) …"):
        ss.game, ss.game_key = ui_core.run_game_trace(body), game_key


# ---------------------------------------------------------------- drawing helpers
def icon_uri(kind, color):
    """A vehicle glyph on a rounded tile, as an SVG data URI (Plotly layout images, the player canvas, legends)."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect x="0.6" y="0.6" width="22.8" height="22.8" '
           f'rx="4" fill="{T["bg"]}" stroke="{color}" stroke-width="1.2"/><g transform="translate(2.4 2.4) scale(.8)">'
           + ICONS[kind].format(c=color, bg=T["bg"]) + "</g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def icon_img(kind, color, cell, size=0.92):
    """A Plotly layout image centred on a grid cell."""
    return dict(source=icon_uri(kind, color), xref="x", yref="y", x=cell[1], y=cell[0], sizex=size, sizey=size,
                xanchor="center", yanchor="middle", layer="above")


def icon_tag(kind, color):
    return f'<img src="{icon_uri(kind, color)}" alt="" style="width:16px;height:16px;vertical-align:-3px;margin-right:5px">'


def grid_fig(sc, clickable=False):
    """The map as a Plotly figure with a FIXED height. Layers: terrain, obstacle marks, one-way arrows, stations,
    travelled trail, dashed plan, stops/depot, slip markers, rival island/patrol/trail, rival, agent, and an invisible
    per-cell layer that carries the hover text (and receives clicks for the map editor)."""
    n, grid = INFO["n"], INFO["grid"]
    cols = [T["t-obstacle"], T["t-road"], T["t-grass"], T["t-mud"], T["t-ford"]]
    scale = [x for i, c in enumerate(cols) for x in ([i / 5, c], [(i + 1) / 5, c])]
    fig = go.Figure(go.Heatmap(z=[[v + 1 for v in row] for row in grid], colorscale=scale, zmin=-0.5, zmax=4.5,
                               showscale=False, xgap=2, ygap=2, hoverinfo="skip"))
    if tw["one_way"]:
        ow = INFO["one_way"]
        fig.add_scatter(x=[o[1] for o in ow], y=[o[0] for o in ow], mode="markers", hoverinfo="skip",
                        marker=dict(symbol=[DIRS[o[2]] for o in ow], size=9, color=T["arrow"]))
    if tw["fuel"] and ss.stations:
        fig.add_scatter(x=[s[1] for s in ss.stations], y=[s[0] for s in ss.stations], mode="text", text=["⚡"] * len(ss.stations),
                        textfont=dict(size=18, color=T["station"]), hoverinfo="skip")
    def line(cells, color, width, dash=None):
        if len(cells) > 1:
            fig.add_scatter(x=[c[1] for c in cells], y=[c[0] for c in cells], mode="lines", hoverinfo="skip",
                            line=dict(color=color, width=width, dash=dash))
    line(sc.get("trail", []), T["trail"], 6)
    line(sc.get("plan", []), T["path"], 2.5, "dash")
    if sc.get("island"):
        isl = sc["island"]
        fig.add_scatter(x=[c[1] for c in isl], y=[c[0] for c in isl], mode="markers", hoverinfo="skip",
                        marker=dict(symbol="square-open", size=GRID_H / n * 0.8, line=dict(color=T["island"], width=1.5)))
    if sc.get("patrol"):
        fig.add_scatter(x=[c[1] for c in sc["patrol"]], y=[c[0] for c in sc["patrol"]], mode="markers", hoverinfo="skip",
                        marker=dict(symbol="circle-open", size=20, line=dict(color=T["island"], width=2.5)))
    st0 = INFO["start"]
    fig.add_scatter(x=[st0[1]], y=[st0[0]], mode="markers+text", text=["D"], hoverinfo="skip",
                    textfont=dict(color=T["accent"], size=12), marker=dict(symbol="square-open", size=24,
                                                                         line=dict(color=T["accent"], width=2.5)))
    done = set(sc.get("done", []))
    fig.add_scatter(x=[s[1] for s in ss.stops], y=[s[0] for s in ss.stops], mode="markers+text", hoverinfo="skip",
                    text=["✓" if i in done else f"S{i + 1}" for i in range(len(ss.stops))],
                    textfont=dict(color=T["on-stop"], size=11, family="Arial Black"),
                    marker=dict(symbol="square", size=24, color=[T["stop-done"] if i in done else T["stop"] for i in range(len(ss.stops))]))
    if sc.get("slips"):
        fig.add_scatter(x=[s[1] + 0.3 for s in sc["slips"]], y=[s[0] - 0.3 for s in sc["slips"]], mode="markers+text",
                        text=["!"] * len(sc["slips"]), textfont=dict(color=T["panel"], size=9), hoverinfo="skip",
                        marker=dict(symbol="circle", size=11, color=T["warning"]))
    rt = sc.get("rtrail", [])
    if rt:
        fig.add_scatter(x=[c[1] for c in rt], y=[c[0] for c in rt], mode="markers", hoverinfo="skip",
                        marker=dict(size=7, color=T["rival"], opacity=[0.25 + 0.6 * i / len(rt) for i in range(len(rt))]))
    fig.update_layout(images=([icon_img("car", T["rival"], sc["rival"])] if sc.get("rival") else [])
                      + ([icon_img("truck", T["agent"], sc["agent"])] if sc.get("agent") else []))
    names = INFO["terrain"]
    stops = {tuple(s): i for i, s in enumerate(ss.stops)}
    stations = {tuple(s) for s in ss.stations}
    ow = {(o[0], o[1]): o[2] for o in INFO["one_way"]}
    hover = []
    for r in range(n):
        for c in range(n):
            v = grid[r][c]
            t = f"({r}, {c}) · " + ("Obstacle" if v < 0 else f"{names[v].title()} · cost {INFO['terrain_cost'][names[v]]}")
            t += f" · stop S{stops[(r, c)] + 1}" if (r, c) in stops else ""
            t += " · depot" if (r, c) == tuple(st0) else ""
            t += " · charging station" if tw["fuel"] and (r, c) in stations else ""
            t += f" · one-way {ow[(r, c)]}" if tw["one_way"] and (r, c) in ow else ""
            hover.append(t)
    fig.add_scatter(x=[c for r in range(n) for c in range(n)], y=[r for r in range(n) for c in range(n)], mode="markers",
                    customdata=hover, hovertemplate="%{customdata}<extra></extra>",
                    marker=dict(symbol="square", size=GRID_H / n * 0.9, color="rgba(0,0,0,0)"))
    ax = dict(range=[-0.5, n - 0.5], visible=False, fixedrange=True)
    fig.update_layout(height=GRID_H, margin=dict(l=4, r=4, t=4, b=4), showlegend=False, paper_bgcolor=T["panel"],
                      plot_bgcolor=T["grid-line"], xaxis=ax, yaxis={**ax, "range": [n - 0.5, -0.5], "scaleanchor": "x", "constraintoward": "top"},
                      hoverlabel=dict(bgcolor=T["panel"], font=dict(color=T["text"], family="Consolas")),
                      dragmode=False, uirevision="grid", clickmode="event+select" if clickable else "none")
    return fig


def legend():
    items = [("Depot", f"border:2px solid {T['accent']}"), ("Delivery stop", f"background:{T['stop']}"),
             ("Delivered", f"background:{T['stop-done']}"), ("⚡ Charging station", f"background:{T['station']}"),
             ("Road", f"background:{T['t-road']}"), ("Grass", f"background:{T['t-grass']}"), ("Mud", f"background:{T['t-mud']}"),
             ("Ford", f"background:{T['t-ford']}"), ("Obstacle", f"background:{T['t-obstacle']}"),
             ("Planned path (dashed)", f"border-top:2px dashed {T['path']};height:0;border-radius:0"),
             ("Rival trail", f"background:{T['rival']};opacity:.5;border-radius:50%"),
             ("Slip", f"background:{T['warning']};border-radius:50%"), ("One-way ▲", f"background:{T['arrow']}")]
    st.markdown('<div class="mc-legend">' + f'<span>{icon_tag("truck", T["agent"])}Agent</span>'
                f'<span>{icon_tag("car", T["rival"])}Rival</span>'
                + "".join(f'<span><i style="{s}"></i>{l}</span>' for l, s in items) + "</div>", unsafe_allow_html=True)


def stats(cards):
    """Four stat cards: [(label, value_html, css_class)]."""
    st.markdown('<div class="mc-stats">' + "".join(f'<div class="mc-stat"><div class="l">{l}</div><div class="v {c}">{v}</div></div>'
                                                    for l, v, c in cards) + "</div>", unsafe_allow_html=True)


def fuel_cls(f, cap_):
    return "bad" if f / cap_ < 0.2 else "warn" if f / cap_ < 0.45 else "good"


def kv(rows):
    st.markdown('<dl class="mc-kv">' + "".join(f"<dt>{html.escape(str(k))}</dt><dd>{html.escape(str(v))}</dd>" for k, v in rows)
                + "</dl>", unsafe_allow_html=True)


def chart_layout(fig, h, **kw):
    fig.update_layout(height=h, margin=dict(l=40, r=10, t=10, b=30), paper_bgcolor=T["panel"], plot_bgcolor=T["panel"],
                      font=dict(color=T["text"]), showlegend=kw.pop("showlegend", False), **kw)
    fig.update_xaxes(gridcolor=T["border"], zerolinecolor=T["border"])
    fig.update_yaxes(gridcolor=T["border"], zerolinecolor=T["border"])
    return fig


PLAYER = (Path(__file__).resolve().parent / "assets" / "player.html").read_text(encoding="utf-8")
PLAYER_H = {"fleet": 770, "game": 630, "route": 630}   # FIXED iframe heights: playback never changes the page layout


def player(mode, frames, events, extra, log_title, plan_all=None, slip_cells=(), fleet=None, start=None, world=None):
    """Embed the smooth playback player (assets/player.html). Python passes the whole precomputed trace; the browser
    animates it with requestAnimationFrame (cells glide between turns), so there is no server round trip per turn.
    Grid, stats and log live inside one fixed-height frame, so nothing else on the page moves.
    fleet (Control Tower): overlays + per-vehicle colours; the map then shows the fleet instead of our single robot.
    world: the Control Tower's own world, so its map shows ITS stations and one-way streets (not the Map Editor's)."""
    icons = {"agent": icon_uri("truck", T["agent"]), "rival": icon_uri("car", T["rival"])}
    if fleet:
        icons.update({f"v{vid}": icon_uri("truck", col) for vid, col in fleet["colors"].items()})
        icons.update({f"p_{cls}": parcel_uri(cls) for cls in PARCEL_ICONS})
    data = {"mode": mode, "T": T, "n": INFO["n"], "grid": INFO["grid"], "terrain": INFO["terrain"],
            "terrain_cost": INFO["terrain_cost"], "start": start or INFO["start"], "stops": [] if fleet else ss.stops,
            "stations": [list(c) for c in world.stations] if world else ss.stations,
            "one_way": [[r, c, d] for (r, c), d in world.one_way.items()] if world else INFO["one_way"],
            "twists": {"fuel": bool(world.stations), "one_way": bool(world.one_way), "heavy_cargo": False} if world else tw, "capacity": int(cap), "frames": frames, "events": events,
            "slip_cells": list(slip_cells), "plan_all": plan_all, "extra": extra, "log_title": log_title, "grid_px": 600 if fleet else 500,
            "icons": icons, "fleet": fleet}
    page = (PLAYER.replace("__VARS__", ";".join(f"--{k}:{v}" for k, v in T.items()))
            .replace("__DATA__", json.dumps(data, default=list).replace("<", "\\u003c")))   # no "<" can end the script
    st.iframe(page, height=PLAYER_H[mode])


# ---------------------------------------------------------------- pages (top navigation bar)
def page_oel():
    """OEL (Part C): one run_game, played back smoothly with the live SENSE/REASON/RIVAL/ACT log."""
    g = ss.game
    if not g or g.get("error"):
        st.error(g["error"] if g else "No game yet.")
        return
    player("game", g["frames"], g["events"], {"badge": g["outcome"].upper()}, "Live simulation & replan log",
           slip_cells=g["slip_cells"])
    st.caption(f"{RIVAL_LABEL[g['rival_type']]} · agent: {MODES[mode]} · outcome {g['outcome'].upper()}"
               + (f" ({g['reason']})" if g["reason"] else "") + f" · cost {g['cost']:.0f} · captures {g['captures']} · "
               f"game-search turns {g['game_turns']} · back-and-forth max {g['back_and_forth']} · seed {int(seed)}")


def page_route():
    """Part B: the chosen planner's route, played back step by step, plus the fuel chart and planner metrics."""
    p = ss.plan
    if p["message"]:
        st.markdown(f'<p class="mc-err">{html.escape(p["message"])}</p>', unsafe_allow_html=True)
    frames, events = ui_core.path_frames(body, p["path"])
    events = [(-1, "REASON", f"{algo}: {p['status']}, cost {p['cost']}, {p['moves']} moves, {p['expanded']:,} nodes expanded, "
                             f"{p['runtime_ms']} ms, peak {p['peak_kb']:,} KB")] + events
    player("route", frames, events, {"total": p["cost"], "expanded": p["expanded"], "badge": "DONE"}, "Route log",
           plan_all=[x["a"] for x in p["path"]])
    left, right = st.columns([2, 1], gap="medium")
    with left:
        if tw["fuel"]:
            fz = go.Figure(go.Scatter(y=[x["fuel"] for x in p["path"]], mode="lines", line=dict(color=T["accent"], width=2),
                                      fill="tozeroy", fillcolor=T["accent-soft"]))
            st.markdown('<div class="mc-h">Fuel along the route</div>', unsafe_allow_html=True)
            st.plotly_chart(chart_layout(fz, 220, xaxis_title="move", yaxis_range=[0, int(cap) * 1.05]),
                            width="stretch", config={"displayModeBar": False})
    with right:
        st.markdown('<div class="mc-h">Planner metrics</div>', unsafe_allow_html=True)
        kv([("Planner", algo), ("Status", p["status"]), ("Path cost", p["cost"]), ("Moves", p["moves"]),
            ("Nodes expanded", f"{p['expanded']:,}"), ("Runtime", f"{p['runtime_ms']} ms"), ("Peak memory", f"{p['peak_kb']:,} KB")])
        st.caption("Runtime includes tracemalloc overhead (same for every planner).")


def page_map_editor():
    """Edit delivery stops and charging stations by clicking the grid (validated, see apply_edit)."""
    left, right = st.columns([2.2, 1], gap="medium")
    with right:
        st.markdown('<div class="mc-h">Edit stops &amp; charging stations</div>', unsafe_allow_html=True)
        st.radio("What a click on the grid does", list(EDIT_ACTIONS), format_func=EDIT_ACTIONS.get, key="edit_action")
        st.caption("Click a cell on the grid. Every edit is checked (inside the grid, not an obstacle or the start, "
                   "no duplicates, not both stop and station, reachable both ways, fuel-feasible) and rejected with "
                   "the reason if it would break the map.")
        if ss.map_msg:
            (st.success if ss.map_msg[0] == "ok" else st.error)(ss.map_msg[1])
        with st.expander("Or type the cell"):
            c1, c2 = st.columns(2)
            r_ = c1.number_input("Row", 0, INFO["n"] - 1, key="edit_r")
            c_ = c2.number_input("Col", 0, INFO["n"] - 1, key="edit_c")
            if st.button("Apply to this cell", width="stretch"):
                apply_edit(ss.edit_action, (r_, c_))
                st.rerun()
        st.markdown(f'<div class="mc-h">Delivery stops ({len(ss.stops)})</div>', unsafe_allow_html=True)
        for k, cell in enumerate(ss.stops):
            a, b = st.columns([3, 1], vertical_alignment="center")
            a.markdown(f"**S{k + 1}** · ({cell[0]}, {cell[1]})")
            if b.button("✕", key=f"rm_stop_{k}", help=f"Remove stop S{k + 1}", width="stretch"):
                apply_edit("remove", cell)
                st.rerun()
        st.markdown(f'<div class="mc-h">Charging stations ({len(ss.stations)})</div>', unsafe_allow_html=True)
        for k, cell in enumerate(ss.stations):
            a, b = st.columns([3, 1], vertical_alignment="center")
            a.markdown(f"⚡ ({cell[0]}, {cell[1]})")
            if b.button("✕", key=f"rm_station_{k}", help=f"Remove station ({cell[0]}, {cell[1]})", width="stretch"):
                apply_edit("remove", cell)
                st.rerun()
        if st.button("Reset to instance", width="stretch"):
            ss.stops, ss.stations = [list(x) for x in INFO["stops"]], [list(x) for x in INFO["stations"]]
            ss.map_msg = ("ok", "Map reset to the instance.")
            st.rerun()
        yml = ui_core.overrides_yaml(ss.stops, ss.stations)
        st.download_button("Export as config overrides", yml, "overrides.yaml", "text/yaml", width="stretch")
        with st.expander("Show the overrides block"):
            st.code(yml, language="yaml")
        p = ss.plan
        st.caption(f"Current map: A* cost {p['cost']}, {p['moves']} moves" if p["status"] == "ok" else (p["message"] or ""))
    with left:
        st.plotly_chart(grid_fig({"plan": [x["a"] for x in ss.plan["path"]], "agent": INFO["start"]}, clickable=True),
                        key=f"edit_grid_{ss.get('edit_n', 0)}", width="stretch", on_select="rerun",
                        selection_mode=("points",), config={"displayModeBar": False})
        legend()


# ---------------------------------------------------------------- PROJECT: Control Tower page
@st.cache_resource(show_spinner="Learning the risk network and loading the fleet …", max_entries=4)
def tower_env(ext_key="{}"):
    """One Env per Tower Editor setting (ext_key = the edited project values as JSON)."""
    import ui_tower
    return ui_tower.make_env(json.loads(ext_key))


@st.cache_resource(show_spinner="Applying the sidebar (slip, fuel, depth, twists) to the fleet …", max_entries=8)
def tower_wenv(ext_key="{}", world_key="{}"):
    """The Control Tower Env on the sidebar's world: slip, fuel capacity, rival depth and twists."""
    import ui_tower
    return ui_tower.with_world(tower_env(ext_key), ui_core.params_from(json.loads(world_key)))


@st.cache_data(show_spinner="Simulating the fleet day …", max_entries=12)
def tower_day(day, config, disruptions, ext_key="{}", world_key="{}"):
    import ui_tower
    return ui_tower.run_day(tower_wenv(ext_key, world_key), day, config, disruptions)


def ext_key():
    return json.dumps(ss.get("tower_ext", {}), sort_keys=True)


def world_key():
    """The sidebar values the Control Tower uses (stops / stations edits are OEL-only: the fleet has its own parcels)."""
    return json.dumps({"slip": slip, "capacity": int(cap), "depth": int(depth), "twists": tw}, sort_keys=True)


def page_tower():
    """Project Task 4: the fleet day (CSP schedule, risk-aware routes, slip, rival, delays, disruptions) + dispatcher."""
    import ui_tower
    env = tower_wenv(ext_key(), world_key())
    s = env.s
    on = [k.replace("_", " ") for k, v in tw.items() if v]
    st.caption(f"From the sidebar: slip {slip:.2f} · fuel capacity {int(cap)} · rival depth {int(depth)} · twists: "
               + (", ".join(on) if on else "all off"))
    if ss.get("tower_ext"):
        st.info("Using the Tower Editor's settings: " + ", ".join(f"{k} = {v}" for k, v in ss.tower_ext.items()))
    c1, c2, c3, c4, c5 = st.columns([1, 1.3, 1.2, 1.6, 1.4], vertical_alignment="bottom")
    day = c1.number_input("Day", 0, 99, 0)
    config = c2.segmented_control("Configuration", ["C0", "C1", "C2"], default="C2",
                                  help="C0 = OEL planner + greedy assignment; C1 = + CSP schedule; C2 = + risk-aware costs")
    disr = c3.toggle("Disruptions", True, help=", ".join(f"slot {d['slot']}: {d['type']} ({d['target']})" for d in s["disruptions"]))
    slot = c4.slider("Slot", 0, s["horizon_slots"] - 1, 0)
    show_risk = c5.toggle("Risk overlay", True, help="P(delay) per cell from the learned Bayesian network for this slot")
    res = tower_day(int(day), config or "C2", disr, ext_key(), world_key())
    risk_ = ui_tower.risk_grid(env, slot, res["weather"], res["event_on"])
    stats([("On time", f"{res['on_time']}<small>/{res['parcels']}</small>", "good" if res["on_time_rate"] >= 0.8 else "warn"),
           ("Route cost", f"{res['route_cost']:.0f}", ""), ("Interceptions", res["interceptions"], "bad" if res["interceptions"] else "good"),
           ("Delayed trips", res["delayed_trips"], ""), ("Stranded trips", res["stranded_trips"], "bad" if res["stranded_trips"] else ""),
           ("Weather / event", f"{res['weather']} / {'on' if res['event_on'] else 'off'}", "")])
    # The slot's run, played in the same smooth canvas player as the OEL tab (vehicles glide between cells).
    col = {v["id"]: ui_tower.VEHICLE_COLORS[(v["id"] - 1) % len(ui_tower.VEHICLE_COLORS)] for v in s["vehicles"]}
    frames = [{"turn": f["turn"], "c": f["rival"], "v": [list(v) for v in f["vehicles"]]}
              for f in ui_tower.slot_frames(res, slot)] or [{"turn": 0, "c": res["lair"], "v": []}]
    hist = res["history"]
    live = max((h for h in hist if h["slot"] <= slot), key=lambda h: h["slot"])     # schedule in force this slot
    out_ids = {t["vid"] for t in trips_of(res, slot)}
    trips = trips_of(res, slot)
    by_id = {p["id"]: p for p in res["parcel_list"]}
    ps = [by_id[pid] for t in trips for pid in t["parcels"] if pid in by_id]
    closed_from = min((d["slot"] for d in s["disruptions"] if d["type"] == "road_closure"), default=None)
    turns = [f["turn"] for f in frames]
    events = [(bisect.bisect_left(turns, turn) - 1, tag, txt, turn) for sl, turn, tag, txt in res["events"] if sl == slot]
    fleet = {"risk": risk_ if show_risk else None, "labels": ui_tower.segment_labels(env), "colors": col,
             "blocked": res["blocked"] if res["blocked"] and closed_from is not None and slot >= closed_from else [],
             "trails": [[col[t["vid"]], t["trail"]] for t in trips],
             "parcels": [{"id": p["id"], "cell": p["cell"], "cls": p["cls"], "ok": bool(p.get("on_time")),
                          "tip": f"{p['id']} · {p['cls']} · window {p['window']} · " + ("on time" if p.get("on_time") else
                                 "delivered late" if "delivered" in p else "not delivered")} for p in ps],
             "legend": [[f"v{v['id']}", f"V{v['id']} ({'/'.join(sorted(v['caps']))})"] for v in s["vehicles"]],
             "cap": s["vehicle_capacity"],
             "idle": [[v["id"], "Charging · depot bay" if live["recharge"].get(v["id"]) == slot else "In depot"]
                      for v in s["vehicles"] if v["id"] not in out_ids]}
    player("fleet", frames, events, {"badge": "DONE"}, f"Event log · slot {slot}", fleet=fleet, start=s["depot"], world=env.w)
    tower_css()
    left, right = st.columns([1.3, 1], gap="medium")
    with left:
        st.markdown(disruption_cards(s, hist, slot, disr), unsafe_allow_html=True)
    with right:
        seg = [(name, env.rm.segment_risk(name, slot, res["weather"], res["event_on"])) for name in ui_tower.risk.SEGMENTS]
        st.markdown('<div class="tw-card"><div class="tw-head"><h3>Segment risk</h3><span class="tw-muted">slot '
                    f'{slot}{" · rush hour" if slot in env.tw.rush_slots else ""}</span></div><table class="tw-t">'
                    '<tr><th>Segment</th><th style="text-align:right">P(delay)</th></tr>' + "".join(
                        f'<tr><td>{i}: {name}</td><td style="text-align:right;color:{T["danger"] if p >= 0.4 else T["text"]}">'
                        f'{p:.3f}{" ⚠" if p >= 0.4 else ""}</td></tr>' for i, (name, p) in enumerate(seg)) + "</table></div>",
                    unsafe_allow_html=True)
    schedule_section(env, res, hist)
    dispatcher_section(env)


# ---------------------------------------------------------------- Control Tower sections (built like the design sample)
CHIP = {"dark": {"standard": ("#2e3547", "#e6e8ee"), "fragile": ("#17304d", "#9ccdff"), "cold_chain": ("#123b2e", "#7ce8bf"),
                 "hazmat": ("#3d2a14", "#ffc27a")},
        "light": {"standard": ("#e8ebf0", "#31333f"), "fragile": ("#dcebff", "#1c4f8a"), "cold_chain": ("#ddf5ea", "#16794f"),
                  "hazmat": ("#ffebd6", "#8a4b00")}}


def trips_of(res, slot):
    return [t for t in res["trips"] if t["slot"] == slot]


def read_csv(name):
    """A results/project CSV (its first line is the group comment)."""
    import csv
    lines = (Path(__file__).resolve().parent / "results" / "project" / name).read_text(encoding="utf-8").splitlines()
    return list(csv.DictReader(lines[1:]))


def tower_css():
    st.markdown("""<style>
.tw-card { background:var(--panel); border:1px solid var(--border); border-radius:12px; padding:18px 20px; margin-bottom:16px; }
.tw-head { display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
.tw-head h3 { margin:0; padding:0; font-size:18px; font-weight:600; color:var(--text); }
.tw-muted { font-size:13px; color:var(--muted); }
.tw-t { width:100%; border-collapse:collapse; font-size:14px; }
.tw-t th { text-align:left; font-size:12px; font-weight:600; letter-spacing:.04em; text-transform:uppercase; color:var(--muted);
  padding:8px 10px; border-bottom:1px solid var(--border); border-top:none; border-left:none; border-right:none; background:none; }
.tw-t td { padding:9px 10px; border:none; border-bottom:1px solid var(--border); color:var(--text); vertical-align:top; }
.tw-t tr:last-child td { border-bottom:none; }
.tw-mono { font-family:ui-monospace,Consolas,monospace; font-size:13px; }
.tw-dis { display:flex; flex-direction:column; gap:10px; }
.tw-dis div { padding:10px 12px; border-radius:8px; background:var(--panel-2); display:flex; flex-direction:column; gap:2px; font-size:14px; }
.tw-dis div.done { background:color-mix(in srgb, var(--warning) 14%, var(--panel)); }
.tw-dis div.done b { color:var(--warning); }
.tw-dis span { color:var(--muted); }
.tw-sched { overflow-x:auto; }
.tw-row { display:grid; gap:6px; margin-bottom:6px; min-width:880px; }
.tw-veh { display:flex; flex-direction:column; justify-content:center; gap:2px; padding:8px 10px; border-radius:8px; background:var(--panel-2); }
.tw-veh span { font-size:12px; color:var(--muted); }
.tw-cell { min-height:58px; padding:6px; border-radius:8px; background:var(--bg); display:flex; flex-direction:column; gap:4px; }
.tw-chip { padding:3px 6px; border-radius:5px; font:600 11px ui-monospace,Consolas,monospace; }
.tw-slot { font:12px ui-monospace,Consolas,monospace; color:var(--muted); }
.tw-bay { padding:8px; border-radius:8px; background:var(--bg); font:12px ui-monospace,Consolas,monospace; color:var(--muted); }
.tw-bay.full { background:color-mix(in srgb, var(--warning) 14%, var(--panel)); color:var(--warning); }
.tw-legend { display:flex; flex-wrap:wrap; gap:8px 14px; font-size:13px; color:var(--muted); }
.tw-legend i { display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px; vertical-align:-1px; }
.tw-user { margin:0 0 14px auto; max-width:78%; width:fit-content; padding:10px 14px; border-radius:12px 12px 4px 12px;
  background:var(--border); color:var(--text); font-size:15px; }
.tw-call { max-width:92%; margin-bottom:10px; padding:12px 14px; border-radius:10px; background:var(--bg);
  border:1px solid color-mix(in srgb, var(--success) 45%, var(--border)); display:flex; flex-direction:column; gap:6px; }
.tw-call.bad { border-color:color-mix(in srgb, var(--danger) 55%, var(--border)); }
.tw-call .top { display:flex; justify-content:space-between; gap:12px; flex-wrap:wrap; font-size:13px; }
.tw-call code { font:12px ui-monospace,Consolas,monospace; color:var(--muted); white-space:pre-wrap; background:none; padding:0; }
.tw-call .res { font-size:13px; color:var(--text); overflow-wrap:anywhere; }
.tw-reply { max-width:92%; margin:0 0 18px; font-size:15px; color:var(--text); }
.tw-tool { padding:10px 12px; border-radius:8px; background:var(--panel-2); margin-bottom:8px; font:12px ui-monospace,Consolas,monospace;
  color:var(--muted); }
.tw-tool b { display:block; font-size:13px; color:var(--text); }
.tw-big { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:10px; }
.tw-big span { display:block; font-size:13px; color:var(--muted); }
.tw-big b { font-size:24px; color:var(--text); }
</style>""", unsafe_allow_html=True)


def disruption_cards(s, hist, slot, on):
    """The instance's disruptions: done (with what the reschedule moved) once the shown slot reaches them, else pending."""
    by_slot = {h["slot"]: (hist[k - 1], h) for k, h in enumerate(hist) if k}
    items = []
    for d in sorted(s["disruptions"], key=lambda d: d["slot"]):
        title = f"Slot {d['slot']} · {d['type'].replace('_', ' ')} ({d['target']})"
        if not on:
            items.append(f'<div><b>{html.escape(title)}</b><span>off (Disruptions toggle)</span></div>')
        elif d["slot"] > slot:
            items.append(f'<div><b>{html.escape(title)}</b><span>Pending</span></div>')
        else:
            before, after = by_slot.get(d["slot"], (None, None))
            moved = sum(before["assignment"].get(p) != a for p, a in after["assignment"].items()) if after else 0
            what = f"{after['method']} re-run · {moved} parcels moved" if after else "handled in the running schedule"
            items.append(f'<div class="done"><b>{html.escape(title)}</b><span>{html.escape(what)}</span></div>')
    return ('<div class="tw-card"><div class="tw-head"><h3>Disruptions</h3><span class="tw-muted">from your instance</span></div>'
            f'<div class="tw-dis">{"".join(items)}</div></div>')


def schedule_section(env, res, hist):
    """Fleet schedule: vehicles x time slots with parcel chips by class, depot bays, solver comparison."""
    import ui_tower
    s = env.s
    H = s["horizon_slots"]
    st.markdown('<h2 style="margin:28px 0 4px">Fleet schedule</h2><div class="tw-muted" style="margin-bottom:12px">'
                'CSP: each parcel → (vehicle, time slot)</div>', unsafe_allow_html=True)
    v = st.select_slider("Schedule version", options=list(range(len(hist))), value=len(hist) - 1,
                         format_func=lambda k: f"from slot {hist[k]['slot']}: {hist[k]['reason']}")
    h = hist[v]
    stats([("Parcels assigned", f"{len(h['assignment'])}<small> / {res['parcels']}</small>", ""),
           ("Solver", html.escape(h["method"]), ""), ("Schedule from", f"slot {h['slot']}", ""),
           ("Reschedules today", len(hist) - 1, "")])
    by_id = {p["id"]: p for p in res["parcel_list"]}
    chips = CHIP["dark" if ss.dark else "light"]
    cols = f"grid-template-columns:130px repeat({H}, minmax(0, 1fr))"
    rows = [f'<div class="tw-row" style="{cols}"><span></span>' + "".join(
        f'<span class="tw-slot">Slot {t}{" · rush" if t in env.tw.rush_slots else ""}</span>' for t in range(H)) + "</div>"]
    for veh in s["vehicles"]:
        vid = veh["id"]
        cells = []
        for t in range(H):
            if h["recharge"].get(vid) == t:
                cells.append('<div class="tw-cell"><span class="tw-chip" style="background:var(--panel-2);color:var(--muted)">'
                             '⚡ charging</span></div>')
                continue
            ids = sorted(pid for pid, vt in h["assignment"].items() if tuple(vt) == (vid, t) and pid in by_id)
            cells.append('<div class="tw-cell">' + "".join(
                '<span class="tw-chip" style="background:{};color:{}">{}</span>'.format(
                    *chips.get(by_id[pid]["cls"], chips["standard"]), pid) for pid in ids) + "</div>")
        color = ui_tower.VEHICLE_COLORS[(vid - 1) % len(ui_tower.VEHICLE_COLORS)]
        rows.append(f'<div class="tw-row" style="{cols}"><div class="tw-veh"><b style="color:{color}">V{vid}</b>'
                    f'<span>cap {s["vehicle_capacity"]} · {"/".join(sorted(veh["caps"]))}</span></div>{"".join(cells)}</div>')
    bays = [list(h["recharge"].values()).count(t) for t in range(H)]
    rows.append(f'<div class="tw-row" style="{cols}"><div class="tw-veh"><span>Depot bays</span></div>' + "".join(
        f'<div class="tw-bay{" full" if b >= s["charging_bays"] else ""}">{b} / {s["charging_bays"]}</div>' for b in bays) + "</div>")
    legend = "".join(f'<span><i style="background:{bg}"></i>{c.replace("_", "-").title()}</span>'
                     for c, (bg, _) in chips.items() if c in s["classes"])
    st.markdown(f'<div class="tw-card"><div class="tw-head"><h3>Schedule · vehicles × time slots</h3>'
                f'<div class="tw-legend">{legend}</div></div><div class="tw-sched">{"".join(rows)}</div></div>',
                unsafe_allow_html=True)
    ok = T["success"]
    body = "".join(
        f'<tr><td>{html.escape(r["Method"])}</td><td>{html.escape(r["Instance"])}</td>'
        f'<td class="tw-mono" style="text-align:right">{int(r["Assignments tried"]):,}</td>'
        f'<td class="tw-mono" style="text-align:right">{r["Runtime (s)"]} s</td>'
        f'<td style="color:{ok if r["Solved"] == "yes" else T["danger"]}">{html.escape(r["Status"])}</td></tr>'
        for r in read_csv("csp_methods.csv"))
    st.markdown('<div class="tw-card"><div class="tw-head"><h3>Solver comparison</h3><span class="tw-muted">'
                'results/project/csp_methods.csv</span></div><table class="tw-t"><tr><th>Method</th><th>Instance</th>'
                '<th style="text-align:right">Assignments</th><th style="text-align:right">Run time</th><th>Status</th></tr>'
                f'{body}</table></div>', unsafe_allow_html=True)


def call_card(c):
    """One dispatcher tool call: name, valid / blocked, arguments, and the result (or the validation errors)."""
    blocked = bool(c["errors"])
    res = c["result"] or {}
    status = res.get("status", "")
    head = ("✕ blocked before execution", T["danger"]) if blocked else (
        (f"✓ arguments valid · {status}", T["success"]) if status not in ("error",) else ("✕ error", T["danger"]))
    if blocked or status == "error":
        detail = " · ".join(map(str, c["errors"] or res.get("errors", [])))
    else:
        detail = " · ".join(f"{k} {v}" for k, v in res.items() if k != "status" and not isinstance(v, (list, dict)))[:400]
    return (f'<div class="tw-call{" bad" if blocked or status == "error" else ""}"><div class="top"><b class="tw-mono">'
            f'{html.escape(c["tool"])}</b><b style="color:{head[1]}">{html.escape(head[0])}</b></div>'
            f'<code>{html.escape(json.dumps(c["args"]))}</code>'
            f'<span class="res">→ {html.escape(detail or "done")}</span></div>')


def dispatcher_section(env):
    """Dispatcher: chat (request → validated tool calls → results), tools, test-suite summary and failure log."""
    import ui_tower
    from llm_agent import fleet_tool_specs
    st.markdown('<h2 style="margin:28px 0 4px">Dispatcher</h2><div class="tw-muted" style="margin-bottom:12px">'
                'plain-language requests → validated tool calls</div>', unsafe_allow_html=True)
    reqs = json.loads((Path(__file__).resolve().parent / "data" / "project_requests.json").read_text(encoding="utf-8"))
    chat = ss.setdefault("tower_chat", [])
    left, right = st.columns([1.8, 1], gap="medium")
    with left:
        with st.container(border=True):
            if not chat:
                st.markdown('<div class="tw-muted">Ask the dispatcher below, or pick an example request.</div>',
                            unsafe_allow_html=True)
            for turn in chat:
                parts = [f'<div class="tw-user">{html.escape(turn["text"])}</div>']
                out = turn["out"]
                if out.get("error"):
                    parts.append(f'<div class="tw-call bad"><span class="res">{html.escape(out["error"])}</span></div>')
                else:
                    parts += [call_card(c) for c in out["calls"]] or ['<div class="tw-reply tw-muted">No tool call.</div>']
                    said = " ".join(stp["content"] for stp in out["trace"] if stp["content"]).strip()
                    if said:
                        parts.append(f'<p class="tw-reply">{html.escape(said[:600])}</p>')
                st.markdown("".join(parts), unsafe_allow_html=True)
            with st.form("tower_ask", clear_on_submit=True, border=False):
                c1, c2 = st.columns([6, 1], vertical_alignment="bottom")
                text = c1.text_input("Message", placeholder="Ask the dispatcher, e.g. Is the east corridor risky now?",
                                     label_visibility="collapsed")
                send = c2.form_submit_button("➜", type="primary", width="stretch")
            e1, e2, e3 = st.columns([3, 1.6, 1], vertical_alignment="bottom")
            pick = e1.selectbox("Example request", ["—"] + [r["text"] for r in reqs], key="tower_pick")
            offline = e2.checkbox("Cached replies only (no Ollama)", True, key="tower_offline")
            if e3.button("Clear", width="stretch"):
                ss.tower_chat = []
                st.rerun()
        ask = text.strip() if send else ""
        if send and not ask and pick != "—":
            ask = pick
        if send and not ask:
            st.warning("Type a request first (or pick an example).")
        elif ask:
            with st.spinner("Dispatcher … (a new Ollama reply takes ~10-60 s on CPU)"):
                ss.tower_chat = [{"text": ask, "out": ui_tower.dispatch(env, INFO["llm"], ask, offline)}]   # new request replaces the old
            st.rerun()
    with right:
        tools = "".join(f'<div class="tw-tool"><b>{t.name}</b>{html.escape(", ".join(t.args))}</div>' for t in fleet_tool_specs())
        st.markdown(f'<div class="tw-card"><div class="tw-head"><h3>Tools</h3></div>{tools}'
                    f'<div class="tw-muted">LLM · <span class="tw-mono">{html.escape(INFO["llm_model"])}</span></div></div>',
                    unsafe_allow_html=True)
        sm = read_csv("dispatcher_summary.csv")[0]
        st.markdown(f'<div class="tw-card"><div class="tw-head"><h3>Test suite · {sm["Requests"]} requests</h3></div>'
                    f'<div class="tw-big"><div><span>Success</span><b style="color:{T["success"]}">'
                    f'{html.escape(sm["Success [95% CI]"].split(" =")[0])}</b></div>'
                    f'<div><span>Invented value</span><b style="color:{T["danger"]}">{sm["with an invented value"]}</b></div>'
                    f'<div><span>Wrong tool</span><b>{sm["Requests with a wrong tool"]}</b></div></div>'
                    f'<div class="tw-muted" style="margin-top:10px">{html.escape(sm["Success [95% CI]"])} · '
                    f'{sm["LLM seconds/request"]} s per request</div></div>', unsafe_allow_html=True)
    errs = {}
    for e in read_csv("dispatcher_errors.csv"):
        errs.setdefault(e["#"], []).append(e["Error type"].replace("_", " "))
    tools_in = lambda x: ", ".join(dict.fromkeys(re.findall(r"(\w+)\(", x or ""))) or "—"
    rows = read_csv("dispatcher_requests.csv")
    body = "".join(
        f'<tr><td>{r["#"]}</td><td>{html.escape(r["Request"])}</td><td class="tw-mono">{tools_in(r["Correct tool calls (truth)"])}</td>'
        f'<td class="tw-mono">{tools_in(r["LLM retry"] if r["LLM retry"] not in ("", "-") else r["LLM first reply"])}</td>'
        f'<td style="color:{T["success"] if r["Verdict"] == "OK" else T["danger"]}">{html.escape(r["Verdict"])}'
        f'{" · " + html.escape(", ".join(dict.fromkeys(errs[r["#"]]))) if r["#"] in errs else ""}</td></tr>' for r in rows)
    with st.container(border=False):
        st.markdown('<div class="tw-card"><div class="tw-head"><h3>Dispatcher failure log</h3><span class="tw-muted">'
                    'results/project/dispatcher_requests.csv</span></div><div style="overflow-x:auto"><table class="tw-t" '
                    'style="min-width:760px"><tr><th>#</th><th>Request</th><th>Expected</th><th>Chosen</th><th>Check</th></tr>'
                    f'{body}</table></div></div>', unsafe_allow_html=True)
        st.download_button("Download CSV", (Path(__file__).resolve().parent / "results" / "project" /
                                            "dispatcher_requests.csv").read_bytes(), "dispatcher_requests.csv", "text/csv")


# ---------------------------------------------------------------- PROJECT: Tower Editor page
DISRUPTION_TARGET = {"rush_parcel": ("new parcels", 1, 30), "road_closure": ("segment 0-3", 0, 3),
                     "rival_swarm": ("extra rival moves", 1, 10), "vehicle_breakdown": ("vehicle id", 1, 7)}


def check_tower_ext(e):
    """Every reason the edited fleet / day settings cannot run (empty list = OK)."""
    errs, n, H = [], e["fleet_size"], e["horizon_slots"]
    caps = e["vehicle_capabilities"][:n]
    errs += [f"V{i + 1} carries nothing: give it at least one class" for i, c in enumerate(caps) if not c]
    errs += [f"no vehicle can carry {cls} parcels" for cls in ["standard"] + e["special_parcel_classes"]
             if not any(cls in c for c in caps)]
    if e["charging_bays"] > n:
        errs.append(f"{e['charging_bays']} charging bays for {n} vehicles")
    if e["time_window_width_slots"] > H:
        errs.append(f"time window ({e['time_window_width_slots']} slots) longer than the day ({H} slots)")
    for k, d in enumerate(e["disruptions"], 1):
        what, lo, hi = DISRUPTION_TARGET[d["type"]]
        hi = n if d["type"] == "vehicle_breakdown" else hi
        if not 0 <= d["slot"] < H:
            errs.append(f"disruption {k}: slot {d['slot']} outside 0-{H - 1}")
        if not lo <= d["target"] <= hi:
            errs.append(f"disruption {k} ({d['type']}): target {d['target']} must be {what} in {lo}-{hi}")
    return errs


def page_tower_editor():
    """Change the Control Tower's fleet and day: vehicles, what each can carry, capacity, parcels, bays, slots,
    risk weight and the disruptions. Validated, then applied to the Control Tower page (and its dispatcher)."""
    import fleet
    base = fleet.settings()                                       # instance.json + config.yaml
    cur = {**{k: base[k] for k in ("fleet_size", "vehicle_capacity", "parcels_per_day", "charging_bays", "horizon_slots",
                                   "time_window_width_slots", "risk_lambda", "special_parcel_classes")},
           "vehicle_capabilities": [list(c) for c in base["vehicle_capabilities"]],
           "disruptions": [dict(d) for d in base["disruptions"]], **ss.get("tower_ext", {})}
    classes = ["standard"] + list(base["special_parcel_classes"])
    st.markdown('<h2 style="margin:0 0 4px">Tower Editor</h2><div class="tw-muted" style="margin-bottom:14px">Change the fleet '
                'and the day, press Apply, then open Control Tower. Every value is checked first.</div>', unsafe_allow_html=True)
    tower_css()
    left, right = st.columns([1.25, 1], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### Fleet")
            c1, c2 = st.columns(2)
            n = c1.number_input("Vehicles", 1, len(ui_vehicle_colors()), int(cur["fleet_size"]))
            cap_ = c2.number_input("Parcels per vehicle (capacity)", 1, 12, int(cur["vehicle_capacity"]))
            st.caption("What each vehicle may carry (the CSP only puts a parcel on a vehicle that has its class).")
            caps = []
            for i in range(n):
                old = cur["vehicle_capabilities"][i] if i < len(cur["vehicle_capabilities"]) else ["standard"]
                a, b = st.columns([1, 6], vertical_alignment="center")
                a.markdown(f'<b style="color:{ui_vehicle_colors()[i]}">V{i + 1}</b>', unsafe_allow_html=True)
                caps.append(b.multiselect(f"V{i + 1} carries", classes, [c for c in old if c in classes],
                                          key=f"te_caps_{i}", label_visibility="collapsed"))
    with right:
        with st.container(border=True):
            st.markdown("#### Day")
            c1, c2 = st.columns(2)
            ppd = c1.number_input("Parcels per day", 5, 150, int(cur["parcels_per_day"]))
            bays = c2.number_input("Charging bays", 1, 7, int(cur["charging_bays"]))
            H = c1.number_input("Time slots per day", 7, 12, int(cur["horizon_slots"]),
                                help="At least 7: rush hour is in slots 1, 2, 5 and 6 (config.yaml project.rush_slots).")
            win = c2.number_input("Time window (slots)", 1, 12, int(cur["time_window_width_slots"]))
            lam = st.slider("Risk weight λ (C2: cost × (1 + λ·P(delay)))", 0.0, 5.0, float(cur["risk_lambda"]), 0.01)
        with st.container(border=True):
            st.markdown("#### Disruptions")
            st.caption("Target: rush_parcel = new parcels · road_closure = segment 0-3 (north, east, south, west) · "
                       "rival_swarm = extra rival moves · vehicle_breakdown = vehicle id.")
            dis = st.data_editor(cur["disruptions"], num_rows="dynamic", width="stretch", key="te_dis", column_config={
                "slot": st.column_config.NumberColumn("Slot", min_value=0, max_value=11, step=1, required=True),
                "type": st.column_config.SelectboxColumn("Type", options=list(DISRUPTION_TARGET), required=True),
                "target": st.column_config.NumberColumn("Target", min_value=0, max_value=30, step=1, required=True)})
    caps_full = caps + [c for c in cur["vehicle_capabilities"][n:]]       # keep the rest for a later larger fleet
    new = {"fleet_size": int(n), "vehicle_capacity": int(cap_), "vehicle_capabilities": caps_full, "parcels_per_day": int(ppd),
           "charging_bays": int(bays), "horizon_slots": int(H), "time_window_width_slots": int(win), "risk_lambda": round(lam, 2),
           "disruptions": [{"slot": int(d["slot"]), "type": d["type"], "target": int(d["target"])}
                           for d in dis if d.get("type") and d.get("slot") is not None and d.get("target") is not None]}
    errs = check_tower_ext({**new, "special_parcel_classes": base["special_parcel_classes"]})
    changed = {k: v for k, v in new.items() if v != (base[k] if k != "vehicle_capabilities" else
                                                    [list(c) for c in base["vehicle_capabilities"]])}
    if n * cap_ * H < ppd:
        st.warning(f"{n} vehicles × {cap_} parcels × {H} slots = {n * cap_ * H} trips' room for {ppd} parcels: "
                   "some parcels cannot be scheduled.")
    for e in errs:
        st.error(e)
    a, b, c = st.columns([1, 1, 2], vertical_alignment="center")
    if a.button("Apply to Control Tower", type="primary", width="stretch", disabled=bool(errs)):
        ss.tower_ext, ss.tower_chat = changed, []
        st.success("Applied. Open Control Tower: the fleet, schedule, map and dispatcher now use these settings "
                   "(the first load relearns the risk network, a few seconds).")
    if b.button("Reset to instance", width="stretch"):
        ss.tower_ext, ss.tower_chat = {}, []
        for k in [k for k in ss if str(k).startswith("te_")]:
            del ss[k]
        st.rerun()
    c.caption("Applied now: " + (", ".join(ss.tower_ext) if ss.get("tower_ext") else "instance values"))
    import yaml
    with st.expander("These changes as config.yaml project_overrides (to make them permanent)"):
        st.code(yaml.safe_dump({"project_overrides": changed}, sort_keys=False, default_flow_style=None), language="yaml")


def ui_vehicle_colors():
    import ui_tower
    return ui_tower.VEHICLE_COLORS


# A real navigation bar at the top of the page (Streamlit multipage navigation); only the open page runs.
nav = st.navigation([st.Page(page_route, title="OEL", icon=":material/route:", default=True),
                     st.Page(page_oel, title="Rival Agent", icon=":material/swords:", url_path="rival"),
                     st.Page(page_map_editor, title="Map Editor", icon=":material/edit_location_alt:", url_path="map"),
                     st.Page(page_tower, title="Control Tower", icon=":material/local_shipping:", url_path="tower"),
                     st.Page(page_tower_editor, title="Tower Editor", icon=":material/tune:", url_path="tower-editor")],
                    position="top")
nav.run()

st.markdown(f'<div class="mc-card"><h4>Verification stamp <span style="color:var(--success)">✓</span></h4>'
            f'<div class="mc-stamp">{html.escape(INFO["stamp"])}</div></div>', unsafe_allow_html=True)
