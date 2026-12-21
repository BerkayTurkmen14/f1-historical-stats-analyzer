import urllib.parse
from datetime import date

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

import charts
import f1_api
import ml_predict
import openf1_api

st.set_page_config(page_title="F1 Historical Stats Analyzer", page_icon="🏎️", layout="wide")

CURRENT_YEAR = date.today().year
OPENF1_YEARS = list(range(CURRENT_YEAR, 2022, -1))

# --- Cached API calls ---
get_driver_world_titles = st.cache_data(ttl=3600)(f1_api.get_driver_world_titles)
get_session_classification = st.cache_data(ttl=3600)(openf1_api.get_session_classification)
get_driver_standings = st.cache_data(ttl=3600)(f1_api.get_driver_standings)
get_driver_stats_summary = st.cache_data(ttl=3600)(f1_api.get_driver_stats_summary)
get_driver_career_stats = st.cache_data(ttl=3600)(f1_api.get_driver_career_stats)

get_latest_session = st.cache_data(ttl=300)(openf1_api.get_latest_session)
get_latest_weather = st.cache_data(ttl=300)(openf1_api.get_latest_weather)
get_current_driver_standings = st.cache_data(ttl=300)(openf1_api.get_current_driver_standings)
get_current_team_standings = st.cache_data(ttl=300)(openf1_api.get_current_team_standings)

get_meetings = st.cache_data(ttl=3600)(openf1_api.get_meetings)
get_sessions_for_meeting = st.cache_data(ttl=3600)(openf1_api.get_sessions_for_meeting)
get_fastest_lap = st.cache_data(ttl=3600)(openf1_api.get_fastest_lap)
get_driver_fastest_lap = st.cache_data(ttl=3600)(openf1_api.get_driver_fastest_lap)
get_lap_trace = st.cache_data(ttl=3600)(openf1_api.get_lap_trace)
get_lap_telemetry = st.cache_data(ttl=3600)(openf1_api.get_lap_telemetry)
get_session_stints = st.cache_data(ttl=3600)(openf1_api.get_session_stints)
get_session_drivers = st.cache_data(ttl=3600)(openf1_api.get_session_drivers)
get_driver_meta_for_year = st.cache_data(ttl=3600)(openf1_api.get_driver_meta_for_year)


@st.cache_data(ttl=3600)
def get_season_positions(season: int) -> dict[str, list[tuple[int, int, str]]]:
    import json
    import urllib.request

    positions: dict[str, list[tuple[int, int, str]]] = {}
    offset = 0
    limit = 100
    while True:
        url = f"https://api.jolpi.ca/ergast/f1/{season}/results.json?limit={limit}&offset={offset}"
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))["MRData"]
        races = data["RaceTable"]["Races"]
        if not races:
            break
        for race in races:
            rnd = int(race["round"])
            r_name = race["raceName"]
            for res in race.get("Results", []):
                code = res.get("Driver", {}).get("code")
                pos = res.get("position")
                if code and pos and str(pos).isdigit():
                    positions.setdefault(code, []).append((rnd, int(pos), r_name))
        offset += limit
        if offset >= int(data.get("total", 0)):
            break
    return positions


@st.cache_data(ttl=3600)
def get_season_cumulative_points(season: int) -> dict[str, list[tuple[int, float, str]]]:
    import json
    import urllib.request

    raw_pts: dict[str, list[tuple[int, float, str]]] = {}
    offset = 0
    limit = 100
    while True:
        url = f"https://api.jolpi.ca/ergast/f1/{season}/results.json?limit={limit}&offset={offset}"
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))["MRData"]
        races = data["RaceTable"]["Races"]
        if not races:
            break
        for race in races:
            rnd = int(race["round"])
            r_name = race["raceName"]
            for res in race.get("Results", []):
                code = res.get("Driver", {}).get("code")
                pts = float(res.get("points", 0) or 0)
                if code:
                    raw_pts.setdefault(code, []).append((rnd, pts, r_name))
        offset += limit
        if offset >= int(data.get("total", 0)):
            break

    cumulative: dict[str, list[tuple[int, float, str]]] = {}
    for code, entries in raw_pts.items():
        entries.sort(key=lambda x: x[0])
        running = 0.0
        out = []
        for rnd, pts, r_name in entries:
            running += pts
            out.append((rnd, running, r_name))
        cumulative[code] = out
    return cumulative


@st.cache_data(ttl=3600)
def get_driver_laps(session_key: int, driver_number: int) -> dict[int, dict]:
    import json
    import urllib.request

    url = f"https://api.openf1.org/v1/laps?session_key={session_key}&driver_number={driver_number}"
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            laps = json.loads(resp.read().decode("utf-8"))
        return {
            int(l["lap_number"]): l
            for l in laps
            if l.get("lap_number") and l.get("lap_duration") and l.get("date_start")
        }
    except Exception:
        return {}


get_trained_model_and_form = st.cache_resource(ttl=6 * 3600)(ml_predict.get_trained_model_and_form)

CANCELLED_RACES = {
    (2026, "Saudi Arabian Grand Prix"): (
        "The 2026 Saudi Arabian Grand Prix (scheduled for April 17–19 in Jeddah) "
        "was cancelled due to the 2026 Middle East conflict (Iran war)."
    ),
    (2023, "Emilia Romagna Grand Prix"): (
        "The 2023 Emilia Romagna Grand Prix (Imola) was cancelled due to severe flooding in the region."
    ),
    (2023, "Chinese Grand Prix"): (
        "The 2023 Chinese Grand Prix (Shanghai) was cancelled due to COVID-19 restrictions."
    ),
}

THEMES = {
    "🏁 Race Day": {
        "bg": "#FFFFFF", "text": "#15151E", "card_bg": "#F5F5F7", "row_alt": "#ECECEF",
        "accent": "#E10600", "accent2": "#15151E", "muted": "#6b6b76", "border": "#E2E2E6",
    },
    "🌙 Midnight": {
        "bg": "#0E1117", "text": "#F0F0F5", "card_bg": "#1B1F27", "row_alt": "#12151C",
        "accent": "#00D2BE", "accent2": "#E10600", "muted": "#9a9aa5", "border": "#2A2E38",
    },
    "⚫ Carbon": {
        "bg": "#111214", "text": "#EAEAEA", "card_bg": "#1A1A1D", "row_alt": "#0E0E10",
        "accent": "#FF1E00", "accent2": "#C9C9C9", "muted": "#8a8a8f", "border": "#2C2C2F",
    },
}

with st.sidebar:
    st.markdown("### 🏎️ F1 Analyzer")
    theme_name = st.radio(
        "Appearance",
        options=list(THEMES.keys()),
        index=0,
    )
    st.divider()
    st.markdown("**Data Sources**")
    st.caption("• [Jolpica-F1 API](https://api.jolpi.ca) (Historical & Standings)\n• [OpenF1 API](https://openf1.org) (Live Telemetry & Strategy)")
    st.divider()
    st.markdown("**About**")
    st.caption("Built with Python, Streamlit, Plotly & XGBoost.")
    st.divider()
    st.caption("© 2026 İbrahim Berkay Türkmen")

theme = THEMES[theme_name]


def _auto_animated_plotly(fig, *args, **kwargs):
    h = fig.layout.height or 420
    st.components.v1.html(
        charts.build_animated_plotly_html(fig, bg_color=theme["bg"], text_color=theme["text"]),
        height=h + 20,
    )


st.plotly_chart = _auto_animated_plotly

st.markdown(
    f"""
    <style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
        background-color: {theme['bg']} !important;
    }}
    .stApp, .stApp p, .stApp span, .stApp label, .stMarkdown,
    h1, h2, h3, h4, h5, h6,
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"], [data-testid="stMetricDelta"] {{
        color: {theme['text']} !important;
    }}
    button[data-baseweb="tab"] {{ color: {theme['muted']} !important; }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: {theme['accent']} !important;
        border-bottom-color: {theme['accent']} !important;
    }}
    .hero {{
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-left: 5px solid {theme['accent']};
        padding: 20px 26px;
        border-radius: 12px;
        margin-bottom: 22px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}
    .hero-title {{
        color: {theme['text']} !important;
        margin: 0;
        font-size: 1.75rem;
        font-weight: 800;
        letter-spacing: -0.5px;
    }}
    .hero-title span {{
        color: {theme['accent']};
    }}
    .hero-sub {{
        color: {theme['muted']} !important;
        margin: 4px 0 0 0;
        font-size: 0.9rem;
    }}
    .hero-badge {{
        background: rgba(225, 6, 0, 0.12);
        color: {theme['accent']} !important;
        border: 1px solid {theme['accent']};
        padding: 5px 12px;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 600;
        white-space: nowrap;
    }}
    .f1-table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; margin-bottom: 20px; }}
    .f1-table th {{ text-align: left; padding: 10px 12px; color: {theme['muted']}; border-bottom: 2px solid {theme['border']}; }}
    .f1-table td {{ padding: 8px 12px; color: {theme['text']}; border-bottom: 1px solid {theme['border']}; vertical-align: middle; }}
    .f1-table tr:nth-child(even) td {{ background-color: {theme['row_alt']}; }}
    .f1-table img.driver-thumb {{
        width: 40px;
        height: 40px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top;
        display: block;
    }}
    .f1-table .thumb-fallback {{
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background-color: {theme['card_bg']};
        border: 1px solid {theme['border']};
        color: {theme['text']};
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.85rem;
    }}
    .table-wrap {{
        width: 100%;
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
    }}
    @media (max-width: 768px) {{
        .hero {{
            flex-direction: column;
            align-items: flex-start;
            gap: 12px;
            padding: 16px 18px;
        }}
        .hero-title {{ font-size: 1.35rem; }}
        .driver-card {{ min-height: auto; }}
        .f1-table th, .f1-table td {{ padding: 6px 8px; font-size: 0.84rem; }}
    }}
    [data-testid="stSidebar"] {{
        background-color: {theme['card_bg']} !important;
        border-right: 1px solid {theme['border']} !important;
    }}
    [data-testid="stSidebar"] * {{
        color: {theme['text']} !important;
    }}
    .stButton > button,
    .stDownloadButton > button {{
        background-color: {theme['card_bg']} !important;
        color: {theme['text']} !important;
        border: 1px solid {theme['border']} !important;
    }}
    .stButton > button:hover,
    .stDownloadButton > button:hover {{
        border-color: {theme['accent']} !important;
        color: {theme['accent']} !important;
    }}
    </style>
    <div class="hero">
        <div>
            <div class="hero-title"><span>F1</span> Historical Stats Analyzer</div>
            <div class="hero-sub">Jolpica-F1 &amp; OpenF1 Live Data · Interactive Telemetry · XGBoost Race Predictor</div>
        </div>
        <div class="hero-badge">● LIVE TELEMETRY</div>
    </div>
    """,
    unsafe_allow_html=True,
)


def render_html_table(rows: list[dict], image_col: str | None = None) -> str:
    if not rows:
        return ""
    columns = list(rows[0].keys())
    header = "".join(f"<th>{col}</th>" for col in columns)
    body_rows = []
    for row in rows:
        cells = []
        for col in columns:
            if col == image_col:
                url = row[col]
                if url:
                    cells.append(f'<td><img class="driver-thumb" src="{url}" /></td>')
                else:
                    initial = str(row.get("Driver", "?"))[:1]
                    cells.append(f'<td><div class="thumb-fallback">{initial}</div></td>')
            else:
                cells.append(f"<td>{row[col]}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    return f'<div class="table-wrap"><table class="f1-table"><thead><tr>{header}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>'


tab_compare, tab_career, tab_trackmap, tab_strategy, tab_current, tab_predict, tab_arcade = st.tabs([
    "⚔️ Compare Drivers",
    "🏆 Career Stats",
    "🗺️ Track Map Replay",
    "📊 Telemetry & Strategy",
    "🔴 Current Standings",
    "🔮 Next Race Predictor",
    "🎮 F1 Arcade",
])

# TAB 1: Head-to-head driver comparison (Interactive Plotly)
with tab_compare:
    season = st.number_input("Season", min_value=1950, max_value=CURRENT_YEAR, value=CURRENT_YEAR, step=1)
    try:
        standings = get_driver_standings(season)
        code_to_label = {
            s["Driver"]["code"]: f"{s['Driver']['givenName']} {s['Driver']['familyName']} ({s['Driver']['code']})"
            for s in standings if "code" in s["Driver"]
        }
        selected_labels = st.multiselect(
            "Pick 2 or more drivers to compare",
            options=list(code_to_label.values()),
            default=list(code_to_label.values())[:2] if len(code_to_label) >= 2 else [],
        )
        selected_codes = [code for code, label in code_to_label.items() if label in selected_labels]

        if len(selected_codes) < 2:
            st.info("Select at least 2 drivers above to see the comparison.")
        else:
            summary = get_driver_stats_summary(season)
            photo_meta = get_driver_meta_for_year(season)
            card_cols = st.columns(len(selected_codes))
            for col, code in zip(card_cols, selected_codes):
                info = summary.get(code, {})
                meta = photo_meta.get(code, {})
                photo_url = meta.get("headshot_url")
                team_colour = f"#{meta['team_colour']}" if meta.get("team_colour") else theme["accent"]
                avatar_html = (
                    f'<img src="{photo_url}" />' if photo_url
                    else f'<div class="avatar-fallback" style="background-color:{team_colour};">{code[:1]}</div>'
                )
                with col:
                    st.markdown(
                        f"""<div class="driver-card" style="border-top: 5px solid {team_colour};">
                        {avatar_html}
                        <h4>{info.get('name', code)}</h4>
                        <div style="color:{theme['muted']};font-size:0.85rem;margin-bottom:8px;">{meta.get('team_name', '')}</div>
                        <div>🏆 {info.get('wins', 0)} wins · 🥉 {info.get('podiums', 0)} podiums</div>
                        <div>⭐ {info.get('points', 0):.0f} pts · 🏁 {info.get('races', 0)} races</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )

            c_title, c_pick = st.columns([3, 1.5])
            with c_title:
                st.subheader(f"{season} Season Comparison")
            with c_pick:
                chart_mode = st.selectbox(
                    "Chart Type",
                    ["📈 Cumulative Points", "🏁 Race Positions"],
                    label_visibility="collapsed",
                    key="compare_chart_mode",
                )

            if chart_mode == "📈 Cumulative Points":
                cum_data = get_season_cumulative_points(season)
                fig_cum = go.Figure()
                for code in selected_codes:
                    entries = cum_data.get(code, [])
                    if not entries:
                        continue
                    meta = photo_meta.get(code, {})
                    color = f"#{meta['team_colour']}" if meta.get("team_colour") else None
                    fig_cum.add_trace(
                        go.Scatter(
                            x=[f"R{r}" for r, _, _ in entries],
                            y=[p for _, p, _ in entries],
                            text=[n for _, _, n in entries],
                            mode="lines+markers",
                            name=code,
                            line=dict(color=color, width=2.5),
                            marker=dict(size=6),
                            hovertemplate="<b>%{text}</b> (%{x})<br>Points: <b>%{y:.0f}</b><extra>" + code + "</extra>",
                        )
                    )
                fig_cum.update_yaxes(title="Cumulative Points", gridcolor=theme["border"])
                fig_cum.update_xaxes(title="Round", gridcolor=theme["border"])
                fig_cum.update_layout(
                    height=440,
                    paper_bgcolor=theme["bg"],
                    plot_bgcolor=theme["bg"],
                    font=dict(color=theme["text"]),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    margin=dict(l=60, r=20, t=35, b=45),
                )
                st.plotly_chart(fig_cum, use_container_width=True)
            else:
                pos_data = get_season_positions(season)
                fig_pos = go.Figure()
                for code in selected_codes:
                    entries = sorted(pos_data.get(code, []), key=lambda x: x[0])
                    if not entries:
                        continue
                    meta = photo_meta.get(code, {})
                    color = f"#{meta['team_colour']}" if meta.get("team_colour") else None
                    fig_pos.add_trace(
                        go.Scatter(
                            x=[f"R{r}" for r, _, _ in entries],
                            y=[p for _, p, _ in entries],
                            text=[n for _, _, n in entries],
                            mode="lines+markers",
                            name=code,
                            line=dict(color=color, width=2.5),
                            marker=dict(size=7),
                            hovertemplate="<b>%{text}</b> (%{x})<br>Position: <b>P%{y}</b><extra>" + code + "</extra>",
                        )
                    )
                fig_pos.update_yaxes(
                    autorange="reversed",
                    dtick=2,
                    title="Finishing Position",
                    gridcolor=theme["border"],
                )
                fig_pos.update_xaxes(title="Round", gridcolor=theme["border"])
                fig_pos.update_layout(
                    height=440,
                    paper_bgcolor=theme["bg"],
                    plot_bgcolor=theme["bg"],
                    font=dict(color=theme["text"]),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    margin=dict(l=60, r=20, t=35, b=45),
                )
                st.plotly_chart(fig_pos, use_container_width=True)

            st.subheader("🕸️ Performance Radar")
            radar_stats = []
            palette = [theme["accent"], "#3671C6", "#00D2BE", "#FF8000", "#E80020"]
            for i, code in enumerate(selected_codes):
                s = summary.get(code, {})
                total = s.get("races", 0)
                if total == 0:
                    continue
                wins = s.get("wins", 0)
                podiums = s.get("podiums", 0)
                total_pts = float(s.get("points", 0) or 0)
                dnfs = s.get("dnfs", 0)
                finished = max(total - dnfs, 0)
                top5 = s.get("top5", podiums)

                radar_stats.append({
                    "name": code,
                    "color": palette[i % len(palette)],
                    "win_pct": (wins / total) * 100,
                    "podium_pct": (podiums / total) * 100,
                    "points_per_race": total_pts / total,
                    "finish_pct": (finished / total) * 100,
                    "top5_pct": (top5 / total) * 100,
                })

            if radar_stats:
                fig_radar = charts.make_driver_radar_chart(radar_stats, theme)
                st.plotly_chart(fig_radar, use_container_width=True)
            else:
                st.info("Select at least two drivers with race results in this season to view the radar chart.")

            export_df = pd.DataFrame([
                {
                    "Driver": code,
                    "Name": summary.get(code, {}).get("name", code),
                    "Team": photo_meta.get(code, {}).get("team_name", ""),
                    "Wins": summary.get(code, {}).get("wins", 0),
                    "Podiums": summary.get(code, {}).get("podiums", 0),
                    "Points": summary.get(code, {}).get("points", 0),
                    "Races": summary.get(code, {}).get("races", 0),
                }
                for code in selected_codes
            ])
            st.download_button(
                label="📥 Download Comparison Data (CSV)",
                data=export_df.to_csv(index=False).encode("utf-8"),
                file_name=f"f1_compare_{season}.csv",
                mime="text/csv",
            )
    except Exception as e:
        st.error(f"Couldn't load data for {season}. Details: {e}")

# TAB 2: All-Time Driver Career Stats
with tab_career:
    st.caption("Explore season-by-season career performance for any driver.")
    try:
        ref_standings = get_driver_standings(CURRENT_YEAR)
        driver_map = {
            f"{s['Driver']['givenName']} {s['Driver']['familyName']}": s["Driver"]["driverId"]
            for s in ref_standings
        }
        chosen_name = st.selectbox("Select Driver", options=list(driver_map.keys()))
        driver_id = driver_map[chosen_name]
        career = get_driver_career_stats(driver_id)
        if not career:
            st.info("No career records found.")
        else:
            selected_driver_obj = next(
                (s["Driver"] for s in ref_standings if s["Driver"]["driverId"] == driver_id),
                {},
            )
            driver_code = selected_driver_obj.get("code", "")
            photo_meta = get_driver_meta_for_year(CURRENT_YEAR)
            meta = photo_meta.get(driver_code, {})
            photo_url = meta.get("headshot_url")
            team_colour = f"#{meta['team_colour']}" if meta.get("team_colour") else theme["accent"]

            bio_text = f1_api.get_driver_bio(driver_id, chosen_name, career)

            pic_col, bio_col = st.columns([1, 5])
            with pic_col:
                if photo_url:
                    st.markdown(
                        f'<img src="{photo_url}" style="width:110px;height:110px;border-radius:50%;'
                        f'object-fit:cover;object-position:top;border:3px solid {team_colour};" />',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div style="width:110px;height:110px;border-radius:50%;background-color:{team_colour};'
                        f'display:flex;align-items:center;justify-content:center;font-size:2.2rem;color:white;">'
                        f'{chosen_name[:1]}</div>',
                        unsafe_allow_html=True,
                    )
            with bio_col:
                st.markdown(
                    f'<div style="display:flex;align-items:center;min-height:110px;">'
                    f'<p style="margin:0;font-size:1rem;line-height:1.55;color:{theme["text"]};">{bio_text}</p>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            st.write("")

            total_wins = sum(r["wins"] for r in career)
            total_pts = sum(r["points"] for r in career)
            championships = get_driver_world_titles(driver_id)
            champ_years = f1_api.get_driver_championship_years(driver_id)

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Seasons", len(career))
            c2.metric("World Titles", championships)
            c3.metric("Career Wins", total_wins)
            c4.metric("Career Points", f"{total_pts:.0f}")

            st.plotly_chart(
                charts.build_career_plotly(chosen_name, career, theme, champ_years=champ_years),
                use_container_width=True,
                key="career_chart",
            )

            career_df = pd.DataFrame(career)
            st.download_button(
                label=f"📥 Download {chosen_name} Career Data (CSV)",
                data=career_df.to_csv(index=False).encode("utf-8"),
                file_name=f"{driver_id}_career_stats.csv",
                mime="text/csv",
            )
    except Exception as e:
        st.error(f"Couldn't load career stats. Details: {e}")

# TAB 3: Track Map Replay
with tab_trackmap:
    try:
        c1, c2, c3 = st.columns(3)
        with c1:
            map_year = st.selectbox("Year", options=OPENF1_YEARS, key="map_year")
        meetings = get_meetings(map_year)
        if not meetings:
            st.info("No sessions found for this year yet.")
        else:
            m_map = {m["meeting_name"]: m for m in meetings}
            with c2:
                m_name = st.selectbox("Grand Prix", options=list(m_map.keys()), key="map_gp")
            sessions = get_sessions_for_meeting(m_map[m_name]["meeting_key"])
            s_map = {s["session_name"]: s["session_key"] for s in sessions}
            s_names = list(s_map.keys())
            with c3:
                s_name = st.selectbox(
                    "Session",
                    options=s_names,
                    index=s_names.index("Race") if "Race" in s_names else 0,
                    key="map_sess",
                )
            session_key = s_map[s_name]

            if (map_year, m_name) in CANCELLED_RACES:
                st.warning(f"⚠️ **Race Cancelled:** {CANCELLED_RACES[(map_year, m_name)]}")
            else:
                fastest = get_fastest_lap(session_key)
                if not fastest:
                    st.info("No lap data available yet.")
                else:
                    drivers = get_session_drivers(session_key)
                    d_info = drivers.get(fastest["driver_number"], {})
                    d_num1 = fastest["driver_number"]
                    minutes = int(fastest["lap_duration"] // 60)
                    seconds = fastest["lap_duration"] % 60

                    opt_c1, opt_c2, opt_c3, opt_c4 = st.columns([2, 1, 1, 1])
                    with opt_c1:
                        ghost_map = {
                            f"{d.get('name_acronym', k)} — {d.get('full_name', k)}": k
                            for k, d in drivers.items()
                            if k != d_num1
                        }
                        ghost_choice = st.selectbox(
                            "👻 Ghost Car (2nd Driver to Race)",
                            options=["None"] + list(ghost_map.keys()),
                            key="map_ghost_driver",
                        )
                    with opt_c2:
                        speed_label = st.selectbox(
                            "⏩ Playback Speed",
                            options=["1x (Real-time)", "2x", "4x", "8x"],
                            index=0,
                            key="map_speed_mult",
                        )
                        speed_mult = float(speed_label.split("x")[0])
                    with opt_c3:
                        st.write("")
                        show_heatmap = st.toggle("🔥 Speed Heatmap", value=True, key="map_heatmap_toggle")
                    with opt_c4:
                        st.write("")
                        show_3d = st.toggle("🧊 3D View", value=True, key="map_3d_toggle")

                    st.markdown(
                        f"##### 🏁 Fastest Lap: {d_info.get('full_name', d_num1)} — "
                        f"{minutes}:{seconds:05.2f} (Lap {fastest['lap_number']})"
                    )

                    trace1 = get_lap_trace(session_key, d_num1, fastest["date_start"], fastest["lap_duration"])
                    tel1 = get_lap_telemetry(session_key, d_num1, fastest["date_start"], fastest["lap_duration"])

                    if len(trace1) >= 5:
                        col1 = d_info.get("team_colour")
                        d1_payload = {
                            "label": d_info.get("name_acronym", str(d_num1)),
                            "color": f"#{col1}" if col1 else theme["accent"],
                            "duration": fastest["lap_duration"],
                            "trace": trace1,
                            "telemetry": tel1,
                        }

                        d2_payload = None
                        if ghost_choice != "None":
                            d_num2 = ghost_map[ghost_choice]
                            lap2 = get_driver_fastest_lap(session_key, d_num2)
                            if lap2:
                                try:
                                    trace2 = get_lap_trace(session_key, d_num2, lap2["date_start"], lap2["lap_duration"])
                                except Exception:
                                    trace2 = []
                                tel2 = get_lap_telemetry(session_key, d_num2, lap2["date_start"], lap2["lap_duration"])
                                col2 = drivers.get(d_num2, {}).get("team_colour")
                                d2_payload = {
                                    "label": drivers.get(d_num2, {}).get("name_acronym", str(d_num2)),
                                    "color": f"#{col2}" if col2 else "#00D2BE",
                                    "duration": lap2["lap_duration"],
                                    "trace": trace2 if len(trace2) >= 5 else trace1,
                                    "telemetry": tel2,
                                }

                        if show_3d:
                            replay_html = charts.build_track_replay_3d_html(
                                d1_payload, theme, d2=d2_payload, show_heatmap=show_heatmap, speed_mult=speed_mult
                            )
                        else:
                            replay_html = charts.build_track_replay_html(
                                d1_payload, theme, d2=d2_payload, show_heatmap=show_heatmap, speed_mult=speed_mult
                            )
                        st.components.v1.html(replay_html, height=695)
    except Exception as e:
        st.error(f"Couldn't load track map. Details: {e}")

# TAB 4: Telemetry & Tire Strategy (OpenF1)
with tab_strategy:
    st.caption("Compare fastest lap speed traces and view tire strategies (OpenF1).")
    try:
        s1, s2, s3 = st.columns(3)
        with s1:
            st_year = st.selectbox("Year", options=OPENF1_YEARS, key="st_year")
        meetings = get_meetings(st_year)
        if meetings:
            m_map = {m["meeting_name"]: m for m in meetings}
            with s2:
                m_name = st.selectbox("Grand Prix", options=list(m_map.keys()), key="st_gp")
            sessions = get_sessions_for_meeting(m_map[m_name]["meeting_key"])
            s_map = {s["session_name"]: s["session_key"] for s in sessions}
            s_names = list(s_map.keys())
            with s3:
                s_name = st.selectbox("Session", options=s_names, index=s_names.index("Race") if "Race" in s_names else 0, key="st_sess")
            session_key = s_map[s_name]
            if (st_year, m_name) in CANCELLED_RACES:
                st.warning(f"⚠️ **Race Cancelled:** {CANCELLED_RACES[(st_year, m_name)]}")
            drivers = get_session_drivers(session_key)
            label_to_num = {f"{d.get('name_acronym', k)} — {d.get('full_name', k)}": k for k, d in drivers.items()}
            picked = st.multiselect("Pick up to 2 drivers for speed trace", options=list(label_to_num.keys()), default=list(label_to_num.keys())[:2], max_selections=2)
            if picked:
                driver_laps_map = {lbl: get_driver_laps(session_key, label_to_num[lbl]) for lbl in picked}
                common_laps = sorted(
                    set.intersection(*(set(m.keys()) for m in driver_laps_map.values()))
                ) if all(driver_laps_map.values()) else []

                lap_options = ["Fastest Lap"] + [f"Lap {n}" for n in common_laps]
                chosen_lap_opt = st.selectbox("Select Lap to Compare", options=lap_options, key="st_lap_choice")

                traces = []
                first_lap_meta = None
                for lbl in picked:
                    d_num = label_to_num[lbl]
                    if chosen_lap_opt == "Fastest Lap":
                        lap = get_driver_fastest_lap(session_key, d_num)
                    else:
                        lap_no = int(chosen_lap_opt.replace("Lap ", ""))
                        lap = driver_laps_map[lbl].get(lap_no)

                    if lap:
                        tel = get_lap_telemetry(session_key, d_num, lap["date_start"], lap["lap_duration"])
                        col_hex = drivers[d_num].get("team_colour")
                        traces.append({
                            "label": lbl.split(" — ")[0],
                            "data": tel,
                            "color": f"#{col_hex}" if col_hex else None,
                            "lap_duration": lap.get("lap_duration"),
                            "lap_number": lap.get("lap_number"),
                        })
                        if first_lap_meta is None:
                            first_lap_meta = (d_num, lap)

                if traces:
                    st.plotly_chart(charts.build_telemetry_plotly(traces, theme), use_container_width=True)
                    if len(traces) == 2:
                        st.plotly_chart(charts.build_speed_delta_plotly(traces, theme), use_container_width=True)
                        if first_lap_meta:
                            d0, l0 = first_lap_meta
                            try:
                                trace_xy = get_lap_trace(session_key, d0, l0["date_start"], l0["lap_duration"])
                            except Exception:
                                trace_xy = []

                            if not trace_xy:
                                try:
                                    fastest_any = get_fastest_lap(session_key)
                                    if fastest_any:
                                        trace_xy = get_lap_trace(
                                            session_key,
                                            fastest_any["driver_number"],
                                            fastest_any["date_start"],
                                            fastest_any["lap_duration"],
                                        )
                                except Exception:
                                    trace_xy = []

                            if trace_xy:
                                st.plotly_chart(
                                    charts.build_track_dominance_plotly(trace_xy, traces, theme),
                                    use_container_width=True,
                                    key="track_dominance_chart",
                                )
                            else:
                                st.info("🗺️ Track GPS location data is not available for this session/lap on OpenF1.")
            stints = get_session_stints(session_key)
            if stints:
                classification = get_session_classification(session_key)
                st.plotly_chart(
                    charts.build_stints_plotly(stints, drivers, theme, ordered_driver_nums=classification),
                    use_container_width=True,
                )
    except Exception as e:
        st.error(f"Couldn't load telemetry/strategy. Details: {e}")

    st.divider()
    st.subheader("🔧 Pit Stop & Strategy Simulator")
    st.caption("Simulate 1-stop or 2-stop tire strategies and compare total race time against a standard baseline.")

    sim_c1, sim_c2, sim_c3 = st.columns(3)
    with sim_c1:
        sim_laps = st.slider("Total Race Laps", 40, 78, 57, key="sim_laps")
    with sim_c2:
        sim_base = st.slider("Base Lap Time (s)", 70.0, 110.0, 90.0, 0.5, key="sim_base")
    with sim_c3:
        sim_pit_loss = st.slider("Pit Stop Loss (s)", 18.0, 28.0, 22.0, 0.5, key="sim_pit_loss")

    stops = st.radio("Number of Pit Stops", ["1-Stop", "2-Stop"], horizontal=True, key="sim_stops")

    COMPOUNDS = {
        "SOFT":   {"offset": -0.60, "deg": 0.11, "cliff": 18, "color": "#E80020"},
        "MEDIUM": {"offset":  0.00, "deg": 0.06, "cliff": 30, "color": "#FFC906"},
        "HARD":   {"offset":  0.50, "deg": 0.03, "cliff": 45, "color": "#CCCCCC"},
    }
    comp_names = list(COMPOUNDS.keys())

    if stops == "1-Stop":
        sc1, sc2, sc3 = st.columns(3)
        c1_comp = sc1.selectbox("Stint 1 Tire", comp_names, index=0, key="sim_1s_c1")
        pit1 = sc2.slider("Pit Lap", 8, sim_laps - 8, sim_laps // 2, key="sim_1s_p1")
        c2_comp = sc3.selectbox("Stint 2 Tire", comp_names, index=2, key="sim_1s_c2")
        plan = [(c1_comp, 1, pit1), (c2_comp, pit1 + 1, sim_laps)]
    else:
        sc1, sc2, sc3 = st.columns(3)
        c1_comp = sc1.selectbox("Stint 1 Tire", comp_names, index=0, key="sim_2s_c1")
        c2_comp = sc2.selectbox("Stint 2 Tire", comp_names, index=1, key="sim_2s_c2")
        c3_comp = sc3.selectbox("Stint 3 Tire", comp_names, index=2, key="sim_2s_c3")
        p_col1, p_col2 = st.columns(2)
        pit1 = p_col1.slider("Pit 1 Lap", 8, sim_laps - 18, sim_laps // 3, key="sim_2s_p1")
        pit2 = p_col2.slider("Pit 2 Lap", pit1 + 8, sim_laps - 6, (2 * sim_laps) // 3, key="sim_2s_p2")
        plan = [(c1_comp, 1, pit1), (c2_comp, pit1 + 1, pit2), (c3_comp, pit2 + 1, sim_laps)]

    def simulate_race(stint_plan):
        lap_times, lap_nums, lap_comps = [], [], []
        total_time = 0.0
        for idx, (comp, start_l, end_l) in enumerate(stint_plan):
            cfg = COMPOUNDS[comp]
            for lap in range(start_l, end_l + 1):
                age = lap - start_l
                fuel_gain = -0.03 * lap
                cliff_pen = 0.25 * max(0, age - cfg["cliff"]) ** 1.3
                t = sim_base + cfg["offset"] + (cfg["deg"] * age) + cliff_pen + fuel_gain
                if idx > 0 and lap == start_l:
                    t += sim_pit_loss
                total_time += t
                lap_times.append(t)
                lap_nums.append(lap)
                lap_comps.append(comp)
        return total_time, lap_nums, lap_times, lap_comps

    total_sec, laps_x, times_y, comps_y = simulate_race(plan)

    base_pit = sim_laps // 2
    base_sec, _, _, _ = simulate_race([("MEDIUM", 1, base_pit), ("HARD", base_pit + 1, sim_laps)])
    delta_vs_base = total_sec - base_sec

    def fmt_race_time(sec: float) -> str:
        hrs = int(sec // 3600)
        mins = int((sec % 3600) // 60)
        rem = sec % 60
        return f"{hrs}:{mins:02d}:{rem:05.2f}"

    m1, m2, m3 = st.columns(3)
    m1.metric("Estimated Race Time", fmt_race_time(total_sec))
    m2.metric("Avg Lap Time", f"{total_sec / sim_laps:.2f} s")
    m3.metric(
        "vs Standard 1-Stop (M→H)",
        f"{delta_vs_base:+.2f} s",
        delta=f"{'Faster' if delta_vs_base < 0 else 'Slower'}",
        delta_color="inverse",
    )

    fig_sim = go.Figure()
    for comp, start_l, end_l in plan:
        xs = [l for l, c in zip(laps_x, comps_y) if start_l <= l <= end_l and c == comp]
        ys = [t for l, t, c in zip(laps_x, times_y, comps_y) if start_l <= l <= end_l and c == comp]
        fig_sim.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines+markers",
                name=f"{comp} (L{start_l}–L{end_l})",
                line=dict(color=COMPOUNDS[comp]["color"], width=2.5),
                marker=dict(size=5),
                hovertemplate="Lap %{x}: <b>%{y:.2f} s</b><extra>" + comp + "</extra>",
            )
        )

    fig_sim.update_layout(
        title=dict(text="Simulated Lap Time & Tire Degradation", font=dict(color=theme["text"], size=16)),
        height=340,
        margin=dict(l=55, r=20, t=45, b=40),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["bg"],
        font=dict(color=theme["text"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(color=theme["text"])),
    )
    fig_sim.update_xaxes(title="Lap", title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]), gridcolor=theme["border"])
    fig_sim.update_yaxes(title="Lap Time (s)", title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]), gridcolor=theme["border"])
    st.plotly_chart(fig_sim, use_container_width=True, key="pit_sim_chart")

# TAB 5: Current Standings
with tab_current:
    try:
        session = get_latest_session()
        weather = get_latest_weather()
        if session:
            st.subheader(f"{session.get('session_name', '')} — {session.get('circuit_short_name', '')} ({session.get('year', '')})")
        if weather:
            w1, w2, w3, w4 = st.columns(4)
            w1.metric("Air Temp", f"{weather['air_temperature']:.1f} °C")
            w2.metric("Track Temp", f"{weather['track_temperature']:.1f} °C")
            w3.metric("Humidity", f"{weather['humidity']:.0f}%")
            w4.metric("Rain", "Yes 🌧️" if weather["rainfall"] else "No ☀️")
        st.markdown("#### Driver Standings")
        ds = get_current_driver_standings()
        if ds:
            rows = [{"Pos": s["position"], "Photo": s["headshot_url"], "Driver": s["name"], "Team": s["team"], "Points": s["points"]} for s in ds]
            st.markdown(render_html_table(rows, image_col="Photo"), unsafe_allow_html=True)
        st.markdown("#### Constructor Standings")
        ts = get_current_team_standings()
        if ts:
            t_rows = [{"Pos": s["position"], "Team": s["team"], "Points": s["points"]} for s in ts]
            st.markdown(render_html_table(t_rows), unsafe_allow_html=True)
    except Exception as e:
        st.error(f"Couldn't load current standings. Details: {e}")

# TAB 6: Next Race Predictor
with tab_predict:
    st.caption("XGBoost Learning-to-Rank model using grid position, recent 3-race form, and season average finish.")
    try:
        with st.spinner("Training multi-feature XGBoost model..."):
            model, driver_form, top5_acc = get_trained_model_and_form()
        if model is not None:
            st.metric("Historical Top-5 Overlap Score", f"{top5_acc * 100:.1f}%")
        next_race, predicted, used_qualifying = ml_predict.predict_next_race_ml(model, driver_form)
        if next_race is None:
            st.info("No upcoming race found on the calendar — the season may be over.")
        elif predicted:
            st.subheader(f"📅 Round {next_race['round']}: {next_race['name']} ({next_race['date']})")
            st.success("✅ Using actual qualifying grid." if used_qualifying else "ℹ️ Using historical average form (qualifying pending).")
            p_rows = [
                {
                    "Pos": r["predicted_position"],
                    "Driver": r.get("driver_name") or r["driver_code"],
                    "Team": r["team_name"],
                    "Grid/Form": f"{r['grid_position']:.1f}",
                    "Recent 3-Race Avg": f"{r['recent_form_avg']:.1f}",
                    "Score": f"{r['predicted_score']:.2f}",
                } for r in predicted
            ]
            st.markdown(render_html_table(p_rows), unsafe_allow_html=True)
    except Exception as e:
        st.error(f"Couldn't build prediction. Details: {e}")

# TAB 7: F1 Arcade (Lights Out + Guess the Circuit)
with tab_arcade:
    import streamlit.components.v1 as components
    import random

    st.caption("Test your race start reflexes and circuit knowledge!")
    game_lights, game_circuit = st.tabs(["🚦 Lights Out!", "🗺️ Guess the Circuit"])

    # --- GAME 1: Lights Out! (Client-side JS for true millisecond accuracy) ---
    with game_lights:
        st.markdown("Click **START**, wait for all 5 red lights to go out, then click anywhere on the box (or press **Space**) as fast as you can!")
        lights_html = f"""
        <div id="game-box" style="
            background:{theme['card_bg']}; border:1px solid {theme['border']};
            border-radius:16px; padding:32px 20px; text-align:center;
            font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            user-select:none; cursor:pointer; color:{theme['text']};">
            <div id="lights-row" style="display:flex; justify-content:center; gap:18px; margin-bottom:26px;">
                <div class="light" style="width:44px;height:44px;border-radius:50%;background:#26262e;border:3px solid #111;transition:background 0.05s;"></div>
                <div class="light" style="width:44px;height:44px;border-radius:50%;background:#26262e;border:3px solid #111;transition:background 0.05s;"></div>
                <div class="light" style="width:44px;height:44px;border-radius:50%;background:#26262e;border:3px solid #111;transition:background 0.05s;"></div>
                <div class="light" style="width:44px;height:44px;border-radius:50%;background:#26262e;border:3px solid #111;transition:background 0.05s;"></div>
                <div class="light" style="width:44px;height:44px;border-radius:50%;background:#26262e;border:3px solid #111;transition:background 0.05s;"></div>
            </div>
            <div id="status-text" style="font-size:1.5rem;font-weight:700;margin-bottom:8px;">Click START to begin</div>
            <div id="sub-text" style="font-size:0.95rem;color:{theme['muted']};margin-bottom:18px;">Average F1 driver reaction: ~0.200s (200 ms)</div>
            <button id="start-btn" style="
                background:{theme['accent']};color:white;border:none;border-radius:8px;
                padding:10px 26px;font-size:1rem;font-weight:700;cursor:pointer;">
                START
            </button>
            <div id="best-text" style="margin-top:16px;font-size:0.9rem;color:{theme['muted']};">Best: —</div>
        </div>
        <script>
            const lights = document.querySelectorAll('.light');
            const statusEl = document.getElementById('status-text');
            const subEl = document.getElementById('sub-text');
            const bestEl = document.getElementById('best-text');
            const startBtn = document.getElementById('start-btn');
            const box = document.getElementById('game-box');

            let state = 'idle';
            let timers = [];
            let goTime = 0;
            let bestMs = null;

            function clearTimers() {{ timers.forEach(t => clearTimeout(t)); timers = []; }}
            function setLights(count, color='#ff1e00') {{
                lights.forEach((l, i) => {{
                    l.style.background = i < count ? color : '#26262e';
                    l.style.boxShadow = i < count ? `0 0 18px ${{color}}` : 'none';
                }});
            }}

            function startSequence(e) {{
                if (e) e.stopPropagation();
                clearTimers();
                setLights(0);
                state = 'sequence';
                statusEl.textContent = 'Get ready...';
                subEl.textContent = 'Do NOT jump the start!';
                startBtn.style.visibility = 'hidden';

                for (let i = 1; i <= 5; i++) {{
                    timers.push(setTimeout(() => setLights(i), i * 850));
                }}
                const randomDelay = 5 * 850 + 800 + Math.random() * 2400;
                timers.push(setTimeout(() => {{
                    setLights(0);
                    state = 'go';
                    goTime = performance.now();
                    statusEl.textContent = 'LIGHTS OUT AND AWAY WE GO!';
                    subEl.textContent = 'CLICK OR PRESS SPACE!';
                }}, randomDelay));
            }}

            function handleReact() {{
                if (state === 'sequence') {{
                    clearTimers();
                    setLights(0);
                    state = 'done';
                    statusEl.textContent = '🚨 JUMP START!';
                    subEl.textContent = '5-second penalty. Try again!';
                    startBtn.textContent = 'TRY AGAIN';
                    startBtn.style.visibility = 'visible';
                }} else if (state === 'go') {{
                    const ms = Math.round(performance.now() - goTime);
                    state = 'done';
                    if (bestMs === null || ms < bestMs) bestMs = ms;
                    let verdict = ms < 190 ? '🏆 World Champion reflexes!' :
                                  ms < 250 ? '⚡ Solid F1 grid start!' :
                                  ms < 350 ? '🏎️ Decent getaway.' : '🐢 Lost a few places off the line.';
                    statusEl.textContent = `${{(ms / 1000).toFixed(3)}}s (${{ms}} ms)`;
                    subEl.textContent = verdict;
                    bestEl.textContent = `Best: ${{(bestMs / 1000).toFixed(3)}}s (${{bestMs}} ms)`;
                    startBtn.textContent = 'PLAY AGAIN';
                    startBtn.style.visibility = 'visible';
                }}
            }}

            startBtn.addEventListener('click', startSequence);
            box.addEventListener('click', () => {{
                if (state === 'sequence' || state === 'go') handleReact();
            }});
            window.addEventListener('keydown', (e) => {{
                if (e.code === 'Space') {{
                    e.preventDefault();
                    if (state === 'sequence' || state === 'go') handleReact();
                    else startSequence();
                }}
            }});
        </script>
        """
        components.html(lights_html, height=280)

    # --- GAME 2: Guess the Circuit (OpenF1 Silhouette Quiz) ---
    with game_circuit:
        if "quiz_best" not in st.session_state:
            st.session_state.quiz_best = 0
        if "quiz_score" not in st.session_state:
            st.session_state.quiz_score = 0
        if "quiz_streak" not in st.session_state:
            st.session_state.quiz_streak = 0
        if "quiz_round" not in st.session_state:
            st.session_state.quiz_round = None
        if "quiz_answered" not in st.session_state:
            st.session_state.quiz_answered = False
        if "quiz_is_correct" not in st.session_state:
            st.session_state.quiz_is_correct = None

        def load_new_circuit():
            st.session_state.quiz_answered = False
            st.session_state.quiz_is_correct = None
            year = 2025
            meetings = get_meetings(year)
            if not meetings or len(meetings) < 4:
                st.session_state.quiz_round = None
                return

            for _ in range(5):
                target = random.choice(meetings)
                sessions = get_sessions_for_meeting(target["meeting_key"])
                race = next((s for s in sessions if s["session_name"] == "Race"), sessions[0] if sessions else None)
                if not race:
                    continue
                fastest = get_fastest_lap(race["session_key"])
                if not fastest:
                    continue
                trace = get_lap_trace(race["session_key"], fastest["driver_number"], fastest["date_start"], fastest["lap_duration"])
                if len(trace) < 10:
                    continue
                distractors = random.sample(
                    [m["meeting_name"] for m in meetings if m["meeting_name"] != target["meeting_name"]], 3
                )
                options = distractors + [target["meeting_name"]]
                random.shuffle(options)
                st.session_state.quiz_round = {
                    "answer": target["meeting_name"],
                    "options": options,
                    "trace": trace,
                    "year": year,
                }
                return

            st.session_state.quiz_round = None

        q1, q2, q3, q4 = st.columns([1, 1, 1, 1.5])
        q1.metric("Score", st.session_state.quiz_score)
        q2.metric("Streak", f"{st.session_state.quiz_streak} 🔥")
        q3.metric("Best", f"{st.session_state.quiz_best} 🏆")

        if st.session_state.quiz_round is None:
            with q4:
                if st.button("🚀 Start Game", key="start_circuit_btn"):
                    with st.spinner("Loading circuit silhouette..."):
                        load_new_circuit()
                    st.rerun()
            st.info("Click **🚀 Start Game** above to start guessing F1 track silhouettes!")
        else:
            qr = st.session_state.quiz_round
            df_q = pd.DataFrame(qr["trace"])
            fig_q = go.Figure(
                go.Scatter(
                    x=df_q["x"], y=df_q["y"], mode="lines",
                    line=dict(color=theme["accent"], width=7), hoverinfo="skip"
                )
            )
            fig_q.update_yaxes(scaleanchor="x", scaleratio=1, visible=False)
            fig_q.update_xaxes(visible=False)
            fig_q.update_layout(
                height=340, margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor=theme["bg"], plot_bgcolor=theme["bg"], showlegend=False
            )
            st.plotly_chart(fig_q, use_container_width=True, key="quiz_circuit_plot")

            choice = st.radio(
                "Which Grand Prix circuit is this?",
                qr["options"],
                disabled=st.session_state.quiz_answered,
                key="quiz_choice",
            )

            if not st.session_state.quiz_answered:
                if st.button("✅ Submit Guess", key="quiz_submit"):
                    st.session_state.quiz_answered = True
                    if choice == qr["answer"]:
                        st.session_state.quiz_is_correct = True
                        st.session_state.quiz_score += 1
                        st.session_state.quiz_streak += 1
                        if st.session_state.quiz_score > st.session_state.quiz_best:
                            st.session_state.quiz_best = st.session_state.quiz_score
                    else:
                        st.session_state.quiz_is_correct = False
                        st.session_state.quiz_streak = 0
                    st.rerun()
            else:
                res_col, btn_col = st.columns([3, 1])
                if st.session_state.quiz_is_correct:
                    res_col.success(f"Correct! It's the **{qr['answer']}** ({qr['year']}).")
                    if btn_col.button("➡️ Next", key="quiz_next_btn", use_container_width=True):
                        with st.spinner("Loading next circuit..."):
                            load_new_circuit()
                        st.rerun()
                else:
                    res_col.error(f"Wrong! The correct answer was **{qr['answer']}** ({qr['year']}).")
                    if btn_col.button("🔄 Restart", key="quiz_restart_btn", use_container_width=True):
                        st.session_state.quiz_score = 0
                        st.session_state.quiz_streak = 0
                        with st.spinner("Restarting game..."):
                            load_new_circuit()
                        st.rerun()

st.markdown(
    f"""
    <div style="text-align:center;color:{theme['muted']};font-size:0.82rem;
                padding:28px 0 12px 0;margin-top:40px;border-top:1px solid {theme['border']};">
        Built with <b>Python</b>, <b>Streamlit</b>, <b>Plotly</b> &amp; <b>XGBoost</b> ·
        Live data powered by <b>Jolpica-F1</b> &amp; <b>OpenF1</b>
    </div>
    """,
    unsafe_allow_html=True,
)