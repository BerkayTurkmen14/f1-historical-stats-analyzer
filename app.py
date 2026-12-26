import random
import re
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

import charts
import f1_api
import ml_predict
import openf1_api

st.set_page_config(
    page_title="F1 Historical Stats Analyzer",
    page_icon="🏎️",
    layout="wide",
    initial_sidebar_state="expanded",
)

CURRENT_YEAR = date.today().year
OPENF1_YEARS = list(range(CURRENT_YEAR, 2022, -1))

# --- Cached API calls ---
get_driver_world_titles = st.cache_data(ttl=3600)(f1_api.get_driver_world_titles)
get_driver_standings = st.cache_data(ttl=3600)(f1_api.get_driver_standings)
get_driver_stats_summary = st.cache_data(ttl=3600)(f1_api.get_driver_stats_summary)
get_driver_career_stats = st.cache_data(ttl=3600)(f1_api.get_driver_career_stats)
get_all_drivers = st.cache_data(ttl=24 * 3600)(f1_api.get_all_drivers)
get_driver_wiki_photo = st.cache_data(ttl=24 * 3600)(f1_api.get_driver_wiki_photo)
get_season_positions = st.cache_data(ttl=3600)(f1_api.get_season_positions)
get_season_cumulative_points = st.cache_data(ttl=3600)(f1_api.get_season_cumulative_points)

get_latest_session = st.cache_data(ttl=300)(openf1_api.get_latest_session)
get_latest_weather = st.cache_data(ttl=300)(openf1_api.get_latest_weather)
get_current_driver_standings = st.cache_data(ttl=300)(openf1_api.get_current_driver_standings)
get_current_team_standings = st.cache_data(ttl=300)(openf1_api.get_current_team_standings)

get_meetings = st.cache_data(ttl=3600)(openf1_api.get_meetings)
get_sessions_for_meeting = st.cache_data(ttl=3600)(openf1_api.get_sessions_for_meeting)
get_session_classification = st.cache_data(ttl=3600)(openf1_api.get_session_classification)
get_fastest_lap = st.cache_data(ttl=3600)(openf1_api.get_fastest_lap)
get_driver_fastest_lap = st.cache_data(ttl=3600)(openf1_api.get_driver_fastest_lap)
get_driver_laps = st.cache_data(ttl=3600)(openf1_api.get_driver_laps)
get_lap_trace = st.cache_data(ttl=3600)(openf1_api.get_lap_trace)
get_lap_telemetry = st.cache_data(ttl=3600)(openf1_api.get_lap_telemetry)
get_session_stints = st.cache_data(ttl=3600)(openf1_api.get_session_stints)
get_session_drivers = st.cache_data(ttl=3600)(openf1_api.get_session_drivers)
get_driver_meta_for_year = st.cache_data(ttl=3600)(openf1_api.get_driver_meta_for_year)

get_ml_bundle = st.cache_resource(ttl=6 * 3600)(ml_predict.get_ml_bundle)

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
        "bg": "#F8F9FB",
        "card_bg": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "row_alt": "#F1F3F7",
        "text": "#111318",
        "accent": "#E10600",
        "accent_soft": "rgba(225, 6, 0, 0.10)",
        "accent2": "#15151E",
        "muted": "#5E6573",
        "border": "#E1E5EE",
        "shadow": "0 4px 18px rgba(17, 19, 24, 0.05)",
        "is_dark": False,
    },
    "🌙 Midnight": {
        "bg": "#0B0F17",
        "card_bg": "#131926",
        "input_bg": "#161E2E",
        "row_alt": "#182032",
        "text": "#F1F5F9",
        "accent": "#00D2BE",
        "accent_soft": "rgba(0, 210, 190, 0.13)",
        "accent2": "#E10600",
        "muted": "#94A3B8",
        "border": "#243047",
        "shadow": "0 6px 24px rgba(0, 0, 0, 0.34)",
        "is_dark": True,
    },
    "⚫ Carbon": {
        "bg": "#0D0D0F",
        "card_bg": "#16161A",
        "input_bg": "#1B1B21",
        "row_alt": "#1D1D23",
        "text": "#F2F2F5",
        "accent": "#FF1E00",
        "accent_soft": "rgba(255, 30, 0, 0.14)",
        "accent2": "#C9C9C9",
        "muted": "#8F8F9A",
        "border": "#2B2B34",
        "shadow": "0 6px 24px rgba(0, 0, 0, 0.44)",
        "is_dark": True,
    },
}

FALLBACK_PALETTE = ["#E10600", "#3671C6", "#00D2BE", "#FF8000", "#A855F7", "#22C55E", "#F59E0B"]


def _build_meeting_options(meetings: list[dict], year: int) -> tuple[list[str], dict[str, dict], int]:
    """
    Deduplicates meeting labels (e.g. multiple Pre-Season Testing weeks) and
    returns (labels, label_to_meeting, default_index) safely clamped to labels.
    """
    m_map: dict[str, dict] = {}
    counts: dict[str, int] = {}
    for m in meetings:
        base = m.get("meeting_name") or f"Event {m.get('meeting_key', '')}"
        counts[base] = counts.get(base, 0) + 1
        label = base if counts[base] == 1 else f"{base} ({counts[base]})"
        m_map[label] = m

    labels = list(m_map.keys())
    if not labels:
        return [], {}, 0

    today_iso = date.today().isoformat()
    gp_indices = []
    for i, lbl in enumerate(labels):
        m = m_map[lbl]
        raw_name = m.get("meeting_name", "")
        if "testing" in raw_name.lower():
            continue
        if (year, raw_name) in CANCELLED_RACES:
            continue
        start_str = (m.get("date_start") or "")[:10]
        if start_str and start_str > today_iso:
            continue
        gp_indices.append(i)

    default_idx = gp_indices[-1] if gp_indices else (len(labels) - 1)
    default_idx = max(0, min(default_idx, len(labels) - 1))
    return labels, m_map, default_idx


def _assign_driver_styles(
    selected_codes: list[str], photo_meta: dict, summary: dict, theme: dict
) -> dict[str, dict]:
    """
    Resolves distinct colors and line dashes per driver so teammates sharing
    a team color remain clearly distinguishable in line and radar charts.
    """
    used_colors: set[str] = set()
    styles: dict[str, dict] = {}
    fallback_idx = 0

    for code in selected_codes:
        meta = photo_meta.get(code, {})
        team_hex = meta.get("team_colour")
        if team_hex:
            base_color = f"#{team_hex}".upper()
        else:
            team_name = summary.get(code, {}).get("team", "")
            base_color = charts.TEAM_COLORS.get(team_name, theme["accent"]).upper()

        if base_color not in used_colors:
            used_colors.add(base_color)
            styles[code] = {"color": base_color, "dash": "solid"}
        else:
            # Teammate collision: pick a high-contrast complementary color + dashed stroke
            alt_color = None
            for cand in FALLBACK_PALETTE:
                if cand.upper() not in used_colors:
                    alt_color = cand
                    break
            if not alt_color:
                alt_color = FALLBACK_PALETTE[fallback_idx % len(FALLBACK_PALETTE)]
                fallback_idx += 1
            used_colors.add(alt_color.upper())
            styles[code] = {"color": alt_color, "dash": "dash"}
    return styles


def _colors_too_close(hex1: str, hex2: str, threshold: float = 95.0) -> bool:
    """Returns True if two #RRGGBB colors are visually too similar."""
    try:
        h1, h2 = hex1.lstrip("#"), hex2.lstrip("#")
        r1, g1, b1 = int(h1[0:2], 16), int(h1[2:4], 16), int(h1[4:6], 16)
        r2, g2, b2 = int(h2[0:2], 16), int(h2[2:4], 16), int(h2[4:6], 16)
        return ((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2) ** 0.5 < threshold
    except Exception:
        return hex1.upper() == hex2.upper()


def _format_pos_badge(pos: int) -> str:
    if pos == 1:
        return '<span class="pos-badge pos-1">1</span>'
    if pos == 2:
        return '<span class="pos-badge pos-2">2</span>'
    if pos == 3:
        return '<span class="pos-badge pos-3">3</span>'
    return f'<span class="pos-num">{pos}</span>'


def _format_delta_badge(pos: int | None, pos_start: int | None) -> str:
    if pos is None or pos_start is None:
        return '<span class="delta-flat">—</span>'
    diff = pos_start - pos
    if diff > 0:
        return f'<span class="delta-up">▲ {diff}</span>'
    if diff < 0:
        return f'<span class="delta-down">▼ {abs(diff)}</span>'
    return '<span class="delta-flat">—</span>'


def _format_error_badge(pred_pos: int, actual_pos: int) -> str:
    err = abs(pred_pos - actual_pos)
    if err == 0:
        return '<span class="delta-up">✓ Exact</span>'
    if err <= 2:
        return f'<span class="err-good">±{err}</span>'
    if err <= 4:
        return f'<span class="err-mid">±{err}</span>'
    return f'<span class="delta-down">±{err}</span>'


with st.sidebar:
    st.markdown(
        """
        <div class="sb-brand">
            <div class="sb-brand-mark">F1</div>
            <div>
                <div class="sb-brand-title">Stats Analyzer</div>
                <div class="sb-brand-sub">Telemetry &amp; Analytics</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    theme_name = st.radio(
        "Appearance",
        options=list(THEMES.keys()),
        index=0,
    )
    st.divider()
    st.markdown("**Data Sources**")
    st.markdown(
        """
        <ul class="sb-source-list">
            <li><a href="https://api.jolpi.ca" target="_blank">Jolpica-F1 API</a><span>Historical &amp; Standings</span></li>
            <li><a href="https://openf1.org" target="_blank">OpenF1 API</a><span>Telemetry &amp; Strategy</span></li>
            <li><a href="https://docs.fastf1.dev" target="_blank">FastF1</a><span>ML Race Data</span></li>
        </ul>
        """,
        unsafe_allow_html=True,
    )
    st.divider()
    st.markdown("**Stack**")
    st.caption("Python · Streamlit · Plotly · Three.js · XGBoost")
    st.divider()
    st.caption("© 2026 İbrahim Berkay Türkmen")

theme = THEMES[theme_name]


def _auto_animated_plotly(fig, *args, **kwargs):
    h = fig.layout.height or 420
    components.html(
        charts.build_animated_plotly_html(fig, bg_color=theme["bg"], text_color=theme["text"]),
        height=h + 16,
    )


st.plotly_chart = _auto_animated_plotly

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&family=Titillium+Web:wght@700;900&display=swap');

    :root {{
        --primary-color: {theme['accent']};
        --background-color: {theme['bg']};
        --secondary-background-color: {theme['input_bg']};
        --text-color: {theme['text']};
        color-scheme: {'dark' if theme['is_dark'] else 'light'};
    }}

    html, body, [class*="css"], .stApp {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }}

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
        background-color: {theme['bg']} !important;
    }}
    [data-testid="stHeader"] {{
        border-bottom: 1px solid {theme['border']} !important;
    }}
    .block-container {{
        padding-top: 4.1rem !important;
        padding-bottom: 2rem !important;
        max-width: 1320px;
    }}

    /* Typography */
    .stApp, .stApp p, .stApp span, .stApp label, .stMarkdown,
    h1, h2, h3, h4, h5, h6 {{
        color: {theme['text']} !important;
    }}
    .stCaption, [data-testid="stCaptionContainer"] p {{
        color: {theme['muted']} !important;
    }}

    /* Sidebar */
    [data-testid="stSidebar"] {{
        background-color: {theme['card_bg']} !important;
        border-right: 1px solid {theme['border']} !important;
    }}
    [data-testid="stSidebar"] * {{
        color: {theme['text']} !important;
    }}
    [data-testid="stSidebar"] hr {{
        margin: 0.9rem 0 !important;
        border-color: {theme['border']} !important;
    }}
    .sb-source-list {{
        list-style: none;
        padding: 0;
        margin: 6px 0 0 0;
        display: flex;
        flex-direction: column;
        gap: 9px;
    }}
    .sb-source-list li {{
        display: flex;
        flex-direction: column;
        padding-left: 10px;
        border-left: 2px solid {theme['border']};
        line-height: 1.25;
    }}
    .sb-source-list li a {{
        font-size: 0.84rem;
        font-weight: 600;
        color: {theme['text']} !important;
        text-decoration: none;
    }}
    .sb-source-list li a:hover {{
        color: {theme['accent']} !important;
        text-decoration: underline;
    }}
    .sb-source-list li span {{
        font-size: 0.74rem;
        color: {theme['muted']} !important;
        margin-top: 2px;
    }}
    .sb-brand {{
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 4px 0 14px 0;
        margin-bottom: 10px;
        border-bottom: 1px solid {theme['border']};
    }}
    .sb-brand-mark {{
        width: 40px;
        height: 40px;
        border-radius: 10px;
        background: {theme['accent']};
        color: #FFFFFF !important;
        font-family: 'Titillium Web', sans-serif;
        font-weight: 900;
        font-size: 1.2rem;
        display: flex;
        align-items: center;
        justify-content: center;
        letter-spacing: -0.5px;
        box-shadow: 0 4px 12px {theme['accent_soft']};
    }}
    .sb-brand-title {{
        font-family: 'Titillium Web', sans-serif;
        font-weight: 700;
        font-size: 1.05rem;
        line-height: 1.1;
    }}
    .sb-brand-sub {{
        font-size: 0.74rem;
        color: {theme['muted']} !important;
        margin-top: 2px;
    }}

    /* Hero Banner */
    .hero {{
        position: relative;
        overflow: hidden;
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-left: 5px solid {theme['accent']};
        padding: 22px 28px;
        border-radius: 16px;
        margin-bottom: 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 16px;
        box-shadow: {theme['shadow']};
    }}
    .hero::after {{
        content: "";
        position: absolute;
        top: -60px;
        right: -40px;
        width: 240px;
        height: 240px;
        background: radial-gradient(circle, {theme['accent_soft']} 0%, transparent 70%);
        pointer-events: none;
    }}
    .hero-title {{
        font-family: 'Titillium Web', 'Inter', sans-serif;
        color: {theme['text']} !important;
        margin: 0;
        font-size: 1.9rem;
        font-weight: 900;
        letter-spacing: -0.4px;
        line-height: 1.15;
    }}
    .hero-title span {{
        color: {theme['accent']} !important;
    }}
    .hero-sub {{
        color: {theme['muted']} !important;
        margin: 5px 0 0 0;
        font-size: 0.9rem;
    }}
    .hero-badge {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: {theme['accent_soft']};
        color: {theme['accent']} !important;
        border: 1px solid {theme['accent']};
        padding: 6px 14px;
        border-radius: 999px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.5px;
        white-space: nowrap;
        z-index: 1;
    }}
    .live-dot {{
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: {theme['accent']};
        box-shadow: 0 0 8px {theme['accent']};
        display: inline-block;
        animation: pulse-dot 1.8s infinite;
    }}
    @keyframes pulse-dot {{
        0%, 100% {{ opacity: 1; transform: scale(1); }}
        50% {{ opacity: 0.45; transform: scale(0.85); }}
    }}

    /* Tabs */
    [data-testid="stTabs"] [role="tablist"] {{
        gap: 4px;
        border-bottom: 1px solid {theme['border']} !important;
        padding-bottom: 2px;
    }}
    button[data-baseweb="tab"] {{
        background: transparent !important;
        color: {theme['muted']} !important;
        padding: 10px 14px !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        border-radius: 8px 8px 0 0 !important;
        transition: color 0.15s ease, background 0.15s ease;
    }}
    button[data-baseweb="tab"]:hover {{
        color: {theme['text']} !important;
        background: {theme['row_alt']} !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: {theme['accent']} !important;
        border-bottom: 2.5px solid {theme['accent']} !important;
        background: {theme['accent_soft']} !important;
    }}
    [data-testid="stTabs"] button[aria-label*="scroll"],
    [data-baseweb="tab-list"] + button,
    [data-baseweb="tabs"] button[kind="icon"] {{
        background: {theme['card_bg']} !important;
        color: {theme['text']} !important;
        border: 1px solid {theme['border']} !important;
    }}

    /* Inputs, Selectboxes, Multiselects, Number Inputs (BaseWeb + Streamlit 1.60 React Aria) */
    div[data-testid="stSelectbox"] [data-baseweb="select"] *,
    div[data-testid="stMultiSelect"] [data-baseweb="select"] * {{
        background-color: transparent !important;
        color: {theme['text']} !important;
        -webkit-text-fill-color: {theme['text']} !important;
    }}
    div[data-testid="stSelectbox"] [data-rac][role="group"],
    [data-rac][role="group"]:has(input[role="combobox"]),
    div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
    div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    [data-baseweb="select"] > div,
    [data-baseweb="input"] > div,
    [data-baseweb="base-input"],
    [data-testid="stNumberInputContainer"] {{
        background-color: {theme['input_bg']} !important;
        border: 1px solid {theme['border']} !important;
        border-radius: 10px !important;
        color: {theme['text']} !important;
    }}
    div[data-testid="stSelectbox"] input[role="combobox"],
    [data-rac][role="group"] input[role="combobox"],
    [data-rac][role="group"] button[aria-haspopup="listbox"],
    [data-baseweb="input"] input,
    [data-testid="stNumberInputContainer"] input {{
        background-color: transparent !important;
        color: {theme['text']} !important;
        -webkit-text-fill-color: {theme['text']} !important;
    }}
    [data-rac][role="group"] svg,
    [data-baseweb="select"] svg,
    [data-testid="stNumberInputContainer"] svg {{
        fill: {theme['muted']} !important;
        color: {theme['muted']} !important;
    }}
    [data-testid="stNumberInputStepDown"],
    [data-testid="stNumberInputStepUp"] {{
        background-color: {theme['row_alt']} !important;
        color: {theme['text']} !important;
        border-left: 1px solid {theme['border']} !important;
    }}
    [role="listbox"],
    [role="listbox"][data-rac],
    [data-rac][data-trigger="ComboBox"],
    [data-rac][data-trigger="Select"],
    [data-baseweb="popover"],
    [data-baseweb="popover"] > div,
    [data-baseweb="menu"],
    [data-testid="stSelectboxVirtualDropdown"] {{
        background-color: {theme['card_bg']} !important;
        border-color: {theme['border']} !important;
        color: {theme['text']} !important;
    }}
    [data-rac][data-trigger="ComboBox"],
    [data-rac][data-trigger="Select"],
    [data-baseweb="popover"] > div {{
        border: 1px solid {theme['border']} !important;
        border-radius: 10px !important;
        box-shadow: {theme['shadow']} !important;
    }}
    [role="option"],
    [role="option"][data-rac],
    [data-baseweb="popover"] li[role="option"] {{
        background-color: {theme['card_bg']} !important;
        color: {theme['text']} !important;
    }}
    [role="option"] *,
    [role="option"][data-rac] *,
    [data-baseweb="popover"] li[role="option"] * {{
        background-color: transparent !important;
        color: {theme['text']} !important;
        -webkit-text-fill-color: {theme['text']} !important;
    }}
    [role="option"]:hover,
    [role="option"][data-focused="true"],
    [role="option"][data-selected="true"],
    [role="option"][aria-selected="true"] {{
        background-color: {theme['row_alt']} !important;
    }}
    [role="option"]:hover *,
    [role="option"][data-focused="true"] *,
    [role="option"][data-selected="true"] *,
    [role="option"][aria-selected="true"] * {{
        color: {theme['accent']} !important;
        -webkit-text-fill-color: {theme['accent']} !important;
    }}
    div[data-testid="stMultiSelect"] [data-baseweb="tag"],
    [data-baseweb="tag"] {{
        background-color: {theme['accent_soft']} !important;
        border: 1px solid {theme['accent']} !important;
        border-radius: 999px !important;
        color: {theme['text']} !important;
    }}
    div[data-testid="stMultiSelect"] [data-baseweb="tag"] span,
    [data-baseweb="tag"] span {{
        color: {theme['text']} !important;
        -webkit-text-fill-color: {theme['text']} !important;
    }}
    [data-baseweb="tag"] svg {{
        fill: {theme['accent']} !important;
    }}

    /* Radio Buttons (Streamlit 1.60 React Aria exact circle selectors) */
    [data-testid="stRadioOption"] > div > div > div:first-child {{
        background-color: {theme['input_bg']} !important;
        border: 2px solid {theme['muted']} !important;
        box-shadow: none !important;
    }}
    [data-testid="stRadioOption"] > div > div > div:first-child > div {{
        background-color: transparent !important;
        border: none !important;
    }}
    [data-testid="stRadioOption"][data-selected="true"] > div > div > div:first-child {{
        border-color: {theme['accent']} !important;
        background-color: {theme['accent']} !important;
    }}
    [data-testid="stRadioOption"][data-selected="true"] > div > div > div:first-child > div {{
        background-color: #FFFFFF !important;
    }}

    /* Metric KPI Cards */
    [data-testid="stMetric"] {{
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: {theme['shadow']};
    }}
    [data-testid="stMetricLabel"] p {{
        color: {theme['muted']} !important;
        font-size: 0.8rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }}
    [data-testid="stMetricValue"] {{
        color: {theme['text']} !important;
        font-family: 'JetBrains Mono', 'Inter', monospace !important;
        font-weight: 700 !important;
        font-size: 1.55rem !important;
    }}
    [data-testid="stMetricDelta"] {{
        font-weight: 600 !important;
    }}

    /* Buttons */
    .stButton > button,
    .stDownloadButton > button {{
        background-color: {theme['card_bg']} !important;
        color: {theme['text']} !important;
        border: 1px solid {theme['border']} !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        padding: 0.45rem 1rem !important;
        transition: all 0.15s ease;
    }}
    .stButton > button:hover,
    .stDownloadButton > button:hover {{
        border-color: {theme['accent']} !important;
        color: {theme['accent']} !important;
        background-color: {theme['accent_soft']} !important;
    }}

    /* Alerts & Info Banners */
    [data-testid="stAlert"] {{
        background-color: {theme['card_bg']} !important;
        border: 1px solid {theme['border']} !important;
        border-radius: 12px !important;
    }}

    /* Driver Comparison Cards (Tab 1) */
    .driver-card {{
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-radius: 14px;
        padding: 20px 16px 16px 16px;
        text-align: center;
        box-shadow: {theme['shadow']};
        transition: transform 0.18s ease, box-shadow 0.18s ease;
        margin-bottom: 14px;
        height: 100%;
    }}
    .driver-card:hover {{
        transform: translateY(-2px);
    }}
    .driver-card img {{
        width: 92px;
        height: 92px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top;
        display: block;
        margin: 0 auto 12px auto;
        background: {theme['row_alt']};
    }}
    .driver-card .avatar-fallback {{
        width: 92px;
        height: 92px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 12px auto;
        font-family: 'Titillium Web', sans-serif;
        font-size: 2rem;
        font-weight: 900;
        color: #FFFFFF !important;
    }}
    .driver-card h4 {{
        margin: 0 0 4px 0 !important;
        font-size: 1.08rem !important;
        font-weight: 700 !important;
        line-height: 1.25 !important;
    }}
    .driver-team-pill {{
        display: inline-block;
        font-size: 0.76rem;
        font-weight: 600;
        color: {theme['muted']} !important;
        background: {theme['row_alt']};
        border: 1px solid {theme['border']};
        border-radius: 999px;
        padding: 2px 10px;
        margin-bottom: 14px;
    }}
    .driver-stats-grid {{
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 8px;
    }}
    .driver-stat-pill {{
        background: {theme['row_alt']};
        border: 1px solid {theme['border']};
        border-radius: 10px;
        padding: 8px 6px;
    }}
    .driver-stat-val {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.05rem;
        font-weight: 700;
        color: {theme['text']} !important;
        line-height: 1.2;
    }}
    .driver-stat-lbl {{
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 0.4px;
        color: {theme['muted']} !important;
        margin-top: 2px;
    }}

    /* Career Profile Card (Tab 2) */
    .career-hero {{
        display: flex;
        align-items: center;
        gap: 20px;
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-radius: 14px;
        padding: 18px 22px;
        box-shadow: {theme['shadow']};
        margin: 8px 0 18px 0;
    }}
    .career-hero img {{
        width: 104px;
        height: 104px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top;
        flex-shrink: 0;
        background: {theme['row_alt']};
    }}
    .career-avatar-fallback {{
        width: 104px;
        height: 104px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: 'Titillium Web', sans-serif;
        font-size: 2.3rem;
        font-weight: 900;
        color: #FFFFFF !important;
        flex-shrink: 0;
    }}
    .career-bio-name {{
        font-family: 'Titillium Web', sans-serif;
        font-size: 1.35rem;
        font-weight: 700;
        margin-bottom: 6px;
    }}
    .career-bio-text {{
        margin: 0;
        font-size: 0.94rem;
        line-height: 1.55;
        color: {theme['muted']} !important;
    }}
    .career-chips {{
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin: 0 0 10px 0;
    }}
    .career-chip {{
        font-size: 0.74rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 999px;
        background: {theme['row_alt']};
        border: 1px solid {theme['border']};
        color: {theme['text']} !important;
    }}
    .career-chip.era {{
        font-family: 'JetBrains Mono', monospace;
        color: {theme['accent']} !important;
        border-color: {theme['accent']};
        background: {theme['accent_soft']};
    }}
    .h2h-wrap {{
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-radius: 14px;
        padding: 20px 22px;
        box-shadow: {theme['shadow']};
        margin: 12px 0 20px 0;
    }}
    .h2h-header {{
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        align-items: center;
        gap: 14px;
        padding-bottom: 14px;
        margin-bottom: 14px;
        border-bottom: 1px solid {theme['border']};
    }}
    .h2h-drv {{
        display: flex;
        align-items: center;
        gap: 12px;
    }}
    .h2h-drv.right {{
        justify-content: flex-end;
        text-align: right;
    }}
    .h2h-avatar {{
        width: 56px;
        height: 56px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top;
        flex-shrink: 0;
        background: {theme['row_alt']};
    }}
    .h2h-avatar-fb {{
        width: 56px;
        height: 56px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: 'Titillium Web', sans-serif;
        font-size: 1.25rem;
        font-weight: 900;
        color: #FFFFFF !important;
        flex-shrink: 0;
    }}
    .h2h-name {{
        font-family: 'Titillium Web', sans-serif;
        font-size: 1.15rem;
        font-weight: 700;
        line-height: 1.15;
    }}
    .h2h-sub {{
        font-size: 0.78rem;
        color: {theme['muted']} !important;
        margin-top: 2px;
    }}
    .h2h-vs {{
        font-family: 'Titillium Web', sans-serif;
        font-weight: 900;
        font-size: 1rem;
        color: {theme['muted']} !important;
        background: {theme['row_alt']};
        border: 1px solid {theme['border']};
        border-radius: 999px;
        padding: 4px 12px;
    }}
    .h2h-row {{
        margin-bottom: 11px;
    }}
    .h2h-row:last-child {{
        margin-bottom: 0;
    }}
    .h2h-row-top {{
        display: grid;
        grid-template-columns: 1fr auto 1fr;
        align-items: center;
        font-size: 0.86rem;
        margin-bottom: 5px;
    }}
    .h2h-val-l {{
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        text-align: left;
    }}
    .h2h-val-r {{
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        text-align: right;
    }}
    .h2h-metric-lbl {{
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-weight: 700;
        color: {theme['muted']} !important;
        padding: 0 12px;
    }}
    .h2h-bar-track {{
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 6px;
        height: 8px;
    }}
    .h2h-bar-half {{
        background: {theme['row_alt']};
        border-radius: 999px;
        overflow: hidden;
        display: flex;
    }}
    .h2h-bar-half.left {{
        justify-content: flex-end;
    }}
    .h2h-bar-fill {{
        height: 100%;
        border-radius: 999px;
    }}

    /* Modern Data Tables */
    .table-wrap {{
        width: 100%;
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
        background: {theme['card_bg']};
        border: 1px solid {theme['border']};
        border-radius: 14px;
        box-shadow: {theme['shadow']};
        margin-bottom: 22px;
    }}
    .f1-table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
    }}
    .f1-table th {{
        text-align: left;
        padding: 12px 14px;
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.55px;
        color: {theme['muted']} !important;
        background: {theme['row_alt']};
        border-bottom: 1px solid {theme['border']};
    }}
    .f1-table td {{
        padding: 10px 14px;
        color: {theme['text']} !important;
        border-bottom: 1px solid {theme['border']};
        vertical-align: middle;
    }}
    .f1-table tbody tr:last-child td {{
        border-bottom: none;
    }}
    .f1-table tbody tr:hover td {{
        background-color: {theme['row_alt']};
    }}
    .f1-table img.driver-thumb {{
        width: 38px;
        height: 38px;
        border-radius: 50%;
        object-fit: cover;
        object-position: top;
        display: block;
        background: {theme['row_alt']};
    }}
    .f1-table .thumb-fallback {{
        width: 38px;
        height: 38px;
        border-radius: 50%;
        background-color: {theme['row_alt']};
        border: 1px solid {theme['border']};
        color: {theme['text']} !important;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.84rem;
    }}
    .team-cell {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
    }}
    .team-stripe {{
        width: 4px;
        height: 18px;
        border-radius: 999px;
        display: inline-block;
        flex-shrink: 0;
    }}
    .pos-badge {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 26px;
        height: 26px;
        border-radius: 8px;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
    }}
    .pos-1 {{ background: rgba(245, 158, 11, 0.22); color: #D97706 !important; border: 1px solid rgba(245, 158, 11, 0.5); }}
    .pos-2 {{ background: rgba(148, 163, 184, 0.22); color: {theme['text']} !important; border: 1px solid rgba(148, 163, 184, 0.5); }}
    .pos-3 {{ background: rgba(217, 119, 6, 0.20); color: #B45309 !important; border: 1px solid rgba(217, 119, 6, 0.45); }}
    .pos-num {{
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        padding-left: 6px;
    }}
    .pts-mono {{
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
    }}
    .delta-up {{
        color: #16A34A !important;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
    }}
    .delta-down {{
        color: #DC2626 !important;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
    }}
    .delta-flat {{
        color: {theme['muted']} !important;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.82rem;
    }}
    .err-good {{
        color: #0284C7 !important;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
    }}
    .err-mid {{
        color: #D97706 !important;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.82rem;
    }}

    @media (max-width: 768px) {{
        .hero {{
            flex-direction: column;
            align-items: flex-start;
            gap: 12px;
            padding: 16px 18px;
        }}
        .hero-title {{ font-size: 1.4rem; }}
        .career-hero {{ flex-direction: column; text-align: center; }}
        .f1-table th, .f1-table td {{ padding: 8px 10px; font-size: 0.84rem; }}
    }}
    </style>
    <div class="hero">
        <div>
            <div class="hero-title"><span>F1</span> Historical Stats Analyzer</div>
            <div class="hero-sub">Jolpica-F1 &amp; OpenF1 Data · Interactive 2D/3D Telemetry · Strategy Simulator · XGBoost Predictor</div>
        </div>
        <div class="hero-badge"><span class="live-dot"></span> TELEMETRY READY</div>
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
                    plain_name = re.sub(r"<[^>]+>", "", str(row.get("Driver", "?"))).strip()
                    plain_name = plain_name.replace("Driver ", "").lstrip("#").strip()
                    initial = plain_name[:2].upper() if plain_name.isdigit() else (plain_name[:1].upper() or "?")
                    cells.append(f'<td><div class="thumb-fallback">{initial}</div></td>')
            else:
                cells.append(f"<td>{row[col]}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    return f'<div class="table-wrap"><table class="f1-table"><thead><tr>{header}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>'


tab_compare, tab_career, tab_trackmap, tab_strategy, tab_current, tab_predict, tab_arcade = st.tabs([
    "⚔️ Compare",
    "🏆 Career",
    "🗺️ Track Replay",
    "📊 Telemetry & Strategy",
    "🔴 Standings",
    "🔮 Predictor",
    "🎮 Arcade",
])

# TAB 1: Head-to-head driver comparison (Interactive Plotly)
with tab_compare:
    ctrl_col1, ctrl_col2 = st.columns([1, 3])
    with ctrl_col1:
        season = st.number_input("Season", min_value=1950, max_value=CURRENT_YEAR, value=CURRENT_YEAR, step=1)
    try:
        standings = get_driver_standings(season)
        code_to_driver = {
            s["Driver"]["code"]: s["Driver"]
            for s in standings if "code" in s["Driver"]
        }
        code_to_label = {
            code: f"{drv['givenName']} {drv['familyName']} ({code})"
            for code, drv in code_to_driver.items()
        }
        with ctrl_col2:
            selected_labels = st.multiselect(
                "Pick 2 or more drivers to compare",
                options=list(code_to_label.values()),
                default=list(code_to_label.values())[:2] if len(code_to_label) >= 2 else [],
            )
        selected_codes = [code for code, label in code_to_label.items() if label in selected_labels]

        if len(selected_codes) < 2:
            st.info("Select at least 2 drivers above to see the head-to-head comparison.")
        else:
            summary = get_driver_stats_summary(season)
            photo_meta = get_driver_meta_for_year(season)
            current_photo_meta = photo_meta if season >= 2023 else get_driver_meta_for_year(CURRENT_YEAR)
            driver_styles = _assign_driver_styles(selected_codes, photo_meta, summary, theme)

            card_cols = st.columns(len(selected_codes))
            for col, code in zip(card_cols, selected_codes):
                info = summary.get(code, {})
                meta = photo_meta.get(code, {})
                drv_obj = code_to_driver.get(code, {})
                # Priority 1: Season's official OpenF1 race-suit studio headshot
                # Priority 2: Current official OpenF1 race-suit studio headshot (preserves active drivers in pre-2023 seasons!)
                # Priority 3: Official F1 studio / Hall of Fame racing portrait (and Wiki fallback for other historic drivers)
                photo_url = meta.get("headshot_url") or current_photo_meta.get(code, {}).get("headshot_url")
                if not photo_url and drv_obj.get("driverId"):
                    photo_url = get_driver_wiki_photo(
                        drv_obj["driverId"],
                        drv_obj.get("url"),
                        info.get("name", code),
                    )
                team_colour = f"#{meta['team_colour']}" if meta.get("team_colour") else driver_styles[code]["color"]
                team_label = meta.get("team_name") or info.get("team") or "Formula 1"
                avatar_html = (
                    f'<img src="{photo_url}" referrerpolicy="no-referrer" style="border: 3px solid {team_colour};" />'
                    if photo_url
                    else f'<div class="avatar-fallback" style="background-color:{team_colour};">{code[:2]}</div>'
                )
                with col:
                    st.markdown(
                        f"""
                        <div class="driver-card" style="border-top: 4px solid {team_colour};">
                            {avatar_html}
                            <h4>{info.get('name', code)}</h4>
                            <div class="driver-team-pill">{team_label}</div>
                            <div class="driver-stats-grid">
                                <div class="driver-stat-pill">
                                    <div class="driver-stat-val">{info.get('wins', 0)}</div>
                                    <div class="driver-stat-lbl">🏆 Wins</div>
                                </div>
                                <div class="driver-stat-pill">
                                    <div class="driver-stat-val">{info.get('podiums', 0)}</div>
                                    <div class="driver-stat-lbl">🥉 Podiums</div>
                                </div>
                                <div class="driver-stat-pill">
                                    <div class="driver-stat-val">{info.get('points', 0):.0f}</div>
                                    <div class="driver-stat-lbl">⭐ Points</div>
                                </div>
                                <div class="driver-stat-pill">
                                    <div class="driver-stat-val">{info.get('races', 0)}</div>
                                    <div class="driver-stat-lbl">🏁 Races</div>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            st.write("")
            c_title, c_pick = st.columns([3, 1.4])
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
                    sty = driver_styles[code]
                    fig_cum.add_trace(
                        go.Scatter(
                            x=[f"R{r}" for r, _, _ in entries],
                            y=[p for _, p, _ in entries],
                            text=[n for _, _, n in entries],
                            mode="lines+markers",
                            name=code,
                            line=dict(color=sty["color"], width=2.8, dash=sty["dash"]),
                            marker=dict(size=6),
                            hovertemplate="<b>%{text}</b> (%{x})<br>Points: <b>%{y:.0f}</b><extra>" + code + "</extra>",
                        )
                    )
                fig_cum.update_yaxes(title="Cumulative Points", gridcolor=theme["border"])
                fig_cum.update_xaxes(title="Round", gridcolor=theme["border"])
                fig_cum.update_layout(
                    height=440,
                    paper_bgcolor=theme["bg"],
                    plot_bgcolor=theme["card_bg"],
                    font=dict(color=theme["text"], family="Inter, sans-serif"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                    margin=dict(l=56, r=20, t=52, b=45),
                )
                st.plotly_chart(fig_cum, use_container_width=True)
            else:
                pos_data = get_season_positions(season)
                fig_pos = go.Figure()
                for code in selected_codes:
                    entries = sorted(pos_data.get(code, []), key=lambda x: x[0])
                    if not entries:
                        continue
                    sty = driver_styles[code]
                    fig_pos.add_trace(
                        go.Scatter(
                            x=[f"R{r}" for r, _, _ in entries],
                            y=[p for _, p, _ in entries],
                            text=[n for _, _, n in entries],
                            mode="lines+markers",
                            name=code,
                            line=dict(color=sty["color"], width=2.8, dash=sty["dash"]),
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
                    plot_bgcolor=theme["card_bg"],
                    font=dict(color=theme["text"], family="Inter, sans-serif"),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                    margin=dict(l=56, r=20, t=52, b=45),
                )
                st.plotly_chart(fig_pos, use_container_width=True)

            st.subheader("🕸️ Performance Radar")
            radar_stats = []
            for code in selected_codes:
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
                sty = driver_styles[code]

                radar_stats.append({
                    "name": code,
                    "color": sty["color"],
                    "dash": sty["dash"],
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
                    "Team": photo_meta.get(code, {}).get("team_name") or summary.get(code, {}).get("team", ""),
                    "Wins": summary.get(code, {}).get("wins", 0),
                    "Podiums": summary.get(code, {}).get("podiums", 0),
                    "Top5": summary.get(code, {}).get("top5", 0),
                    "DNFs": summary.get(code, {}).get("dnfs", 0),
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

# TAB 2: All-Time Driver Career Stats & Head-to-Head Career Comparison
with tab_career:
    st.caption("Explore any Formula 1 driver's career from 1950 to today, or compare two legends head-to-head.")
    try:
        ref_standings = get_driver_standings(CURRENT_YEAR)
        photo_meta_curr = get_driver_meta_for_year(CURRENT_YEAR)
        curr_code_by_id = {
            s["Driver"]["driverId"]: s["Driver"].get("code", "")
            for s in ref_standings
        }

        pool_col, _ = st.columns([2, 2])
        with pool_col:
            driver_pool_mode = st.radio(
                "Driver Pool",
                ["🌟 Current Grid & Legends", "🌍 All-Time Database (1950–Present)"],
                horizontal=True,
                key="career_driver_pool",
            )

        driver_map: dict[str, str] = {}
        wiki_url_by_id: dict[str, str] = {
            s["Driver"]["driverId"]: s["Driver"].get("url", "")
            for s in ref_standings
        }
        if driver_pool_mode == "🌟 Current Grid & Legends":
            for s in ref_standings:
                full = f"{s['Driver']['givenName']} {s['Driver']['familyName']}"
                driver_map[full] = s["Driver"]["driverId"]
            for leg_name, leg_id in f1_api.F1_LEGENDS.items():
                if leg_id not in driver_map.values():
                    driver_map[leg_name] = leg_id
        else:
            with st.spinner("Loading all-time F1 drivers directory (1950–present)..."):
                all_drvs = get_all_drivers()
            seen_labels: dict[str, int] = {}
            for d in all_drvs:
                base = f"{d.get('givenName', '')} {d.get('familyName', '')}".strip()
                dob = (d.get("dateOfBirth") or "")[:4]
                if base in seen_labels:
                    lbl = f"{base} ({dob})" if dob else f"{base} ({d['driverId']})"
                else:
                    lbl = base
                seen_labels[base] = seen_labels.get(base, 0) + 1
                driver_map[lbl] = d["driverId"]
                if d.get("url"):
                    wiki_url_by_id[d["driverId"]] = d["url"]

        def _resolve_career_visual(drv_name: str, drv_id: str, career_rows: list[dict], fallback_col: str):
            code = curr_code_by_id.get(drv_id, "")
            meta = photo_meta_curr.get(code, {})
            p_url = meta.get("headshot_url")
            if not p_url:
                p_url = get_driver_wiki_photo(drv_id, wiki_url_by_id.get(drv_id), drv_name)
            if meta.get("team_colour"):
                col = f"#{meta['team_colour']}"
            elif career_rows:
                # Pick the team the driver raced most seasons for (iconic color!)
                team_counts: dict[str, int] = {}
                for row in career_rows:
                    t = row.get("team", "")
                    if t:
                        team_counts[t] = team_counts.get(t, 0) + 1
                iconic_team = max(team_counts, key=team_counts.get) if team_counts else ""
                col = charts.TEAM_COLORS.get(iconic_team, fallback_col)
            else:
                col = fallback_col
            parts = drv_name.split()
            initials = (parts[0][:1] + parts[-1][:1]).upper() if len(parts) >= 2 else drv_name[:2].upper()
            return p_url, col, initials

        sub_profile, sub_h2h = st.tabs(["👤 Driver Profile", "⚔️ Compare Careers (All-Time H2H)"])

        # --- SUB-TAB 2A: Single Driver Profile ---
        with sub_profile:
            try:
                all_names = list(driver_map.keys())
                default_idx = all_names.index("Lewis Hamilton") if "Lewis Hamilton" in all_names else 0
                p_c1, p_c2 = st.columns([2.2, 1.4])
                with p_c1:
                    chosen_name = st.selectbox(
                        "Select Driver (type to search)",
                        options=all_names,
                        index=default_idx,
                        key="career_single_driver",
                    )
                with p_c2:
                    career_chart_mode = st.selectbox(
                        "Chart View",
                        ["📊 Points per Season", "🏆 Wins & Podiums per Season"],
                        key="career_chart_mode",
                    )

                driver_id = driver_map[chosen_name]
                career = get_driver_career_stats(driver_id)
                if not career:
                    st.info(f"No Grand Prix race records found for {chosen_name}.")
                else:
                    stats = f1_api.summarize_career(career, driver_id)
                    photo_url, team_colour, initials = _resolve_career_visual(
                        chosen_name, driver_id, career, theme["accent"]
                    )
                    bio_text = f1_api.get_driver_bio(driver_id, chosen_name, career)
                    avatar_block = (
                        f'<img src="{photo_url}" referrerpolicy="no-referrer" style="border: 3px solid {team_colour};" />'
                        if photo_url
                        else f'<div class="career-avatar-fallback" style="background-color:{team_colour};">{initials}</div>'
                    )
                    era_label = (
                        f"{stats['first_year']} – {stats['last_year']}"
                        if stats["first_year"] != stats["last_year"]
                        else str(stats["first_year"])
                    )
                    team_chips = "".join(
                        f'<span class="career-chip">{t}</span>' for t in stats["teams"][:6]
                    )
                    extra_teams = (
                        f'<span class="career-chip">+{len(stats["teams"]) - 6} more</span>'
                        if len(stats["teams"]) > 6
                        else ""
                    )

                    hero_html = (
                        f'<div class="career-hero" style="border-left: 4px solid {team_colour};">'
                        f'{avatar_block}'
                        f'<div>'
                        f'<div class="career-bio-name">{chosen_name}</div>'
                        f'<div class="career-chips"><span class="career-chip era">{era_label}</span>{team_chips}{extra_teams}</div>'
                        f'<p class="career-bio-text">{bio_text}</p>'
                        f'</div></div>'
                    )
                    st.markdown(hero_html, unsafe_allow_html=True)

                    k1, k2, k3 = st.columns(3)
                    k1.metric("World Titles", stats["world_titles"])
                    k2.metric("Career Wins", f"{stats['wins']} ({stats['win_rate']:.1f}%)")
                    k3.metric("Podiums", f"{stats['podiums']} ({stats['podium_rate']:.1f}%)")

                    k4, k5, k6 = st.columns(3)
                    k4.metric("Seasons", stats["seasons"])
                    k5.metric("GP Starts", stats["races"])
                    k6.metric("Career Points", f"{stats['points']:.0f}")

                    champ_years = f1_api.get_driver_championship_years(driver_id)
                    st.write("")
                    if career_chart_mode == "📊 Points per Season":
                        st.plotly_chart(
                            charts.build_career_plotly(chosen_name, career, theme, champ_years=champ_years),
                            use_container_width=True,
                            key="career_chart_pts",
                        )
                    else:
                        st.plotly_chart(
                            charts.build_career_wins_podiums_plotly(chosen_name, career, theme, champ_years=champ_years),
                            use_container_width=True,
                            key="career_chart_wins",
                        )

                    career_df = pd.DataFrame(career)
                    st.download_button(
                        label=f"📥 Download {chosen_name} Career Data (CSV)",
                        data=career_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"{driver_id}_career_stats.csv",
                        mime="text/csv",
                    )
            except Exception as e:
                st.error(f"Couldn't load driver profile right now (Jolpica API may be busy). Details: {e}")

        # --- SUB-TAB 2B: All-Time Head-to-Head Career Comparison ---
        with sub_h2h:
            try:
                all_names = list(driver_map.keys())
                d1_default = all_names.index("Lewis Hamilton") if "Lewis Hamilton" in all_names else 0
                d2_default = (
                    all_names.index("Michael Schumacher")
                    if "Michael Schumacher" in all_names
                    else (1 if len(all_names) > 1 else 0)
                )
                hc1, hc2 = st.columns(2)
                with hc1:
                    h2h_name1 = st.selectbox("Driver 1", options=all_names, index=d1_default, key="h2h_drv1")
                with hc2:
                    h2h_name2 = st.selectbox("Driver 2", options=all_names, index=d2_default, key="h2h_drv2")

                if h2h_name1 == h2h_name2:
                    st.info("Pick two different drivers above to compare their careers head-to-head.")
                else:
                    id1, id2 = driver_map[h2h_name1], driver_map[h2h_name2]
                    c_data1 = get_driver_career_stats(id1)
                    c_data2 = get_driver_career_stats(id2)
                    if not c_data1 or not c_data2:
                        st.info("Career records are missing for one of the selected drivers.")
                    else:
                        s1 = f1_api.summarize_career(c_data1, id1)
                        s2 = f1_api.summarize_career(c_data2, id2)
                        p1_url, col1, ini1 = _resolve_career_visual(h2h_name1, id1, c_data1, "#00D2BE")
                        p2_url, col2, ini2 = _resolve_career_visual(h2h_name2, id2, c_data2, "#E10600")
                        if _colors_too_close(col1, col2):
                            for cand in ["#00D2BE", "#3671C6", "#FF8000", "#A855F7"]:
                                if not _colors_too_close(col1, cand):
                                    col2 = cand
                                    break

                        h2h_metrics = [
                            ("World Titles", float(s1["world_titles"]), float(s2["world_titles"]), "int"),
                            ("Career Wins", float(s1["wins"]), float(s2["wins"]), "int"),
                            ("Podiums", float(s1["podiums"]), float(s2["podiums"]), "int"),
                            ("Win Rate", float(s1["win_rate"]), float(s2["win_rate"]), "pct"),
                            ("Podium Rate", float(s1["podium_rate"]), float(s2["podium_rate"]), "pct"),
                            ("GP Starts", float(s1["races"]), float(s2["races"]), "int"),
                            ("Career Points", float(s1["points"]), float(s2["points"]), "int"),
                        ]

                        tape_rows = []
                        for lbl, v1, v2, kind in h2h_metrics:
                            peak = max(v1, v2, 1e-6)
                            tape_rows.append(
                                {
                                    "label": lbl,
                                    "v1": v1,
                                    "v2": v2,
                                    "kind": kind,
                                    "w1": round(min(100.0, (v1 / peak) * 100.0), 2),
                                    "w2": round(min(100.0, (v2 / peak) * 100.0), 2),
                                    "c1_txt": col1 if v1 >= v2 else theme["muted"],
                                    "c2_txt": col2 if v2 >= v1 else theme["muted"],
                                    "op1": 1.0 if v1 >= v2 else 0.45,
                                    "op2": 1.0 if v2 >= v1 else 0.45,
                                }
                            )

                        d1_card = {
                            "name": h2h_name1,
                            "sub": f"{s1['first_year']}–{s1['last_year']} · {s1['seasons']} seasons",
                            "photo": p1_url,
                            "color": col1,
                            "initials": ini1,
                        }
                        d2_card = {
                            "name": h2h_name2,
                            "sub": f"{s2['first_year']}–{s2['last_year']} · {s2['seasons']} seasons",
                            "photo": p2_url,
                            "color": col2,
                            "initials": ini2,
                        }
                        components.html(
                            charts.build_h2h_tape_html(d1_card, d2_card, tape_rows, theme),
                            height=468,
                        )

                        tc1, tc2 = st.columns(2)
                        with tc1:
                            h2h_metric_label = st.selectbox(
                                "Cumulative Metric",
                                ["🏆 Cumulative Wins", "🥉 Cumulative Podiums", "⭐ Cumulative Points"],
                                key="h2h_metric",
                            )
                        with tc2:
                            h2h_align_label = st.selectbox(
                                "Timeline Alignment",
                                ["📈 By Career Season # (Debut = Season 1)", "📅 By Calendar Year"],
                                key="h2h_align",
                            )

                        metric_key = (
                            "wins" if "Wins" in h2h_metric_label
                            else ("podiums" if "Podiums" in h2h_metric_label else "points")
                        )
                        align_key = "career_year" if "Career Season" in h2h_align_label else "calendar_year"

                        st.plotly_chart(
                            charts.build_career_comparison_plotly(
                                h2h_name1, c_data1, col1,
                                h2h_name2, c_data2, col2,
                                theme,
                                metric=metric_key,
                                align=align_key,
                            ),
                            use_container_width=True,
                            key="h2h_career_chart",
                        )
            except Exception as e:
                st.error(f"Couldn't load career comparison right now (Jolpica API may be busy). Details: {e}")
    except Exception as e:
        st.error(f"Couldn't load career stats. Details: {e}")

# TAB 3: Track Map Replay
with tab_trackmap:
    try:
        c1, c2, c3 = st.columns([1, 2, 1.3])
        with c1:
            map_year = st.selectbox("Year", options=OPENF1_YEARS, key="map_year")
        meetings = get_meetings(map_year)
        if not meetings:
            st.info("No sessions found for this year yet.")
        else:
            m_names, m_map, default_gp_idx = _build_meeting_options(meetings, map_year)
            with c2:
                m_name = st.selectbox("Grand Prix", options=m_names, index=default_gp_idx, key="map_gp")
            raw_m_name = m_map[m_name].get("meeting_name", m_name)
            sessions = get_sessions_for_meeting(m_map[m_name]["meeting_key"])
            s_map = {s["session_name"]: s["session_key"] for s in sessions}
            s_names = list(s_map.keys())
            if not s_names:
                st.info("No sessions available for this event yet.")
            else:
                with c3:
                    s_name = st.selectbox(
                        "Session",
                        options=s_names,
                        index=s_names.index("Race") if "Race" in s_names else 0,
                        key="map_sess",
                    )
                session_key = s_map[s_name]

                if (map_year, raw_m_name) in CANCELLED_RACES:
                    st.warning(f"⚠️ **Race Cancelled:** {CANCELLED_RACES[(map_year, raw_m_name)]}")
                else:
                    fastest = get_fastest_lap(session_key)
                    if not fastest:
                        st.info("No lap data available yet for this session.")
                    else:
                        drivers = get_session_drivers(session_key)
                        d_info = drivers.get(fastest["driver_number"], {})
                        d_num1 = fastest["driver_number"]
                        minutes = int(fastest["lap_duration"] // 60)
                        seconds = fastest["lap_duration"] % 60

                        opt_c1, opt_c2, opt_c3, opt_c4 = st.columns([2.1, 1.2, 1.15, 0.95])
                        with opt_c1:
                            ghost_map = {
                                f"{d.get('name_acronym', k)} — {openf1_api._format_driver_name(d.get('full_name'), str(k))}": k
                                for k, d in drivers.items()
                                if k != d_num1
                            }
                            ghost_choice = st.selectbox(
                                "👻 Ghost Car (2nd Driver)",
                                options=["None"] + list(ghost_map.keys()),
                                key="map_ghost_driver",
                            )
                        with opt_c2:
                            speed_label = st.selectbox(
                                "⏩ Speed",
                                options=["1x (Real-time)", "2x", "4x", "8x"],
                                index=0,
                                key="map_speed_mult",
                            )
                            speed_mult = float(speed_label.split("x")[0])
                        with opt_c3:
                            st.write("")
                            show_heatmap = st.toggle("🔥 Heatmap", value=True, key="map_heatmap_toggle")
                        with opt_c4:
                            st.write("")
                            show_3d = st.toggle("🧊 3D View", value=True, key="map_3d_toggle")

                        d1_name = openf1_api._format_driver_name(d_info.get("full_name"), str(d_num1))
                        st.markdown(
                            f"##### 🏁 Fastest Lap: {d1_name} — "
                            f"{minutes}:{seconds:05.2f} (Lap {fastest['lap_number']})"
                        )

                        trace1 = get_lap_trace(session_key, d_num1, fastest["date_start"], fastest["lap_duration"])
                        tel1 = get_lap_telemetry(session_key, d_num1, fastest["date_start"], fastest["lap_duration"])

                        # Fallback: if OpenF1 lacks GPS location for this specific session, borrow circuit geometry from another session in the same weekend
                        fallback_session_label = None
                        if len(trace1) < 5:
                            preferred_order = ["Qualifying", "Sprint Qualifying", "Sprint", "Practice 3", "Practice 2", "Practice 1"]
                            alt_sessions = sorted(
                                [s for s in sessions if s["session_key"] != session_key],
                                key=lambda s: preferred_order.index(s["session_name"]) if s["session_name"] in preferred_order else 99,
                            )
                            for alt_s in alt_sessions:
                                try:
                                    alt_fast = get_fastest_lap(alt_s["session_key"])
                                    if not alt_fast:
                                        continue
                                    alt_trace = get_lap_trace(
                                        alt_s["session_key"],
                                        alt_fast["driver_number"],
                                        alt_fast["date_start"],
                                        alt_fast["lap_duration"],
                                    )
                                    if len(alt_trace) >= 5:
                                        trace1 = alt_trace
                                        fallback_session_label = alt_s["session_name"]
                                        break
                                except Exception:
                                    continue

                        if len(trace1) >= 5:
                            if fallback_session_label:
                                st.caption(
                                    f"ℹ️ OpenF1 GPS location stream was unavailable for {s_name}; "
                                    f"using {fallback_session_label} circuit geometry with {s_name} telemetry."
                                )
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
                            components.html(replay_html, height=590)
                        else:
                            st.info(
                                f"🗺️ OpenF1 does not have GPS track location data for **{map_year} {m_name} ({s_name})**. "
                                "Try selecting another session or Grand Prix."
                            )
    except Exception as e:
        st.error(f"Couldn't load track map. Details: {e}")

# TAB 4: Telemetry & Tire Strategy (OpenF1)
with tab_strategy:
    st.caption("Compare lap speed traces, track dominance mini-sectors, tire stints, and simulate pit strategies.")
    try:
        s1, s2, s3 = st.columns([1, 2, 1.3])
        with s1:
            st_year = st.selectbox("Year", options=OPENF1_YEARS, key="st_year")
        meetings = get_meetings(st_year)
        if meetings:
            m_names, m_map, default_st_gp_idx = _build_meeting_options(meetings, st_year)
            with s2:
                m_name = st.selectbox("Grand Prix", options=m_names, index=default_st_gp_idx, key="st_gp")
            raw_m_name = m_map[m_name].get("meeting_name", m_name)
            sessions = get_sessions_for_meeting(m_map[m_name]["meeting_key"])
            s_map = {s["session_name"]: s["session_key"] for s in sessions}
            s_names = list(s_map.keys())
            if not s_names:
                st.info("No sessions available for this event yet.")
            else:
                with s3:
                    s_name = st.selectbox(
                        "Session",
                        options=s_names,
                        index=s_names.index("Race") if "Race" in s_names else 0,
                        key="st_sess",
                    )
                session_key = s_map[s_name]
                if (st_year, raw_m_name) in CANCELLED_RACES:
                    st.warning(f"⚠️ **Race Cancelled:** {CANCELLED_RACES[(st_year, raw_m_name)]}")
                else:
                    drivers = get_session_drivers(session_key)
                    classification = get_session_classification(session_key)
                    ordered_nums = [n for n in classification if n in drivers] + [n for n in drivers if n not in classification]
                    label_to_num = {
                        f"{drivers[k].get('name_acronym', k)} — {openf1_api._format_driver_name(drivers[k].get('full_name'), str(k))}": k
                        for k in ordered_nums
                    }
                    picked = st.multiselect(
                        "Pick up to 2 drivers for telemetry comparison",
                        options=list(label_to_num.keys()),
                        default=list(label_to_num.keys())[:2],
                        max_selections=2,
                    )
                    if picked:
                        driver_laps_map = {lbl: get_driver_laps(session_key, label_to_num[lbl]) for lbl in picked}
                        common_laps = sorted(
                            set.intersection(*(set(m.keys()) for m in driver_laps_map.values()))
                        ) if all(driver_laps_map.values()) else []

                        lap_options = ["Fastest Lap"] + [f"Lap {n}" for n in common_laps]
                        chosen_lap_opt = st.selectbox("Select Lap to Compare", options=lap_options, key="st_lap_choice")

                        traces = []
                        first_lap_meta = None
                        used_trace_colors: set[str] = set()
                        for idx_p, lbl in enumerate(picked):
                            d_num = label_to_num[lbl]
                            if chosen_lap_opt == "Fastest Lap":
                                lap = get_driver_fastest_lap(session_key, d_num)
                            else:
                                lap_no = int(chosen_lap_opt.replace("Lap ", ""))
                                lap = driver_laps_map[lbl].get(lap_no)

                            if lap:
                                tel = get_lap_telemetry(session_key, d_num, lap["date_start"], lap["lap_duration"])
                                col_hex = drivers[d_num].get("team_colour")
                                color = f"#{col_hex}".upper() if col_hex else FALLBACK_PALETTE[idx_p]
                                if color in used_trace_colors:
                                    color = "#38BDF8" if color != "#38BDF8" else "#F59E0B"
                                used_trace_colors.add(color)
                                traces.append({
                                    "label": lbl.split(" — ")[0],
                                    "data": tel,
                                    "color": color,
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
                        st.plotly_chart(
                            charts.build_stints_plotly(stints, drivers, theme, ordered_driver_nums=classification),
                            use_container_width=True,
                        )
    except Exception as e:
        st.error(f"Couldn't load telemetry/strategy. Details: {e}")

    st.divider()
    st.subheader("🔧 Pit Stop & Strategy Simulator")
    st.caption("Simulate 1-stop or 2-stop tire strategies and compare total race time against a standard Medium → Hard baseline.")

    sim_c1, sim_c2, sim_c3 = st.columns(3)
    with sim_c1:
        sim_laps = st.slider("Total Race Laps", 40, 78, 57, key="sim_laps")
    with sim_c2:
        sim_base = st.slider("Base Lap Time (s)", 70.0, 110.0, 90.0, 0.5, key="sim_base")
    with sim_c3:
        sim_pit_loss = st.slider("Pit Stop Loss (s)", 18.0, 28.0, 22.0, 0.5, key="sim_pit_loss")

    stops = st.radio("Number of Pit Stops", ["1-Stop", "2-Stop"], horizontal=True, key="sim_stops")

    hard_color = "#64748B" if not theme["is_dark"] else "#D1D5DB"
    COMPOUNDS = {
        "SOFT":   {"offset": -0.60, "deg": 0.11, "cliff": 18, "color": "#E80020"},
        "MEDIUM": {"offset":  0.00, "deg": 0.06, "cliff": 30, "color": "#EAB308"},
        "HARD":   {"offset":  0.50, "deg": 0.03, "cliff": 45, "color": hard_color},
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
        delta="Faster" if delta_vs_base < 0 else "Slower",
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
                line=dict(color=COMPOUNDS[comp]["color"], width=2.6),
                marker=dict(size=5),
                hovertemplate="Lap %{x}: <b>%{y:.2f} s</b><extra>" + comp + "</extra>",
            )
        )

    fig_sim.update_layout(
        title=dict(text="Simulated Lap Time & Tire Degradation", x=0.01, xanchor="left", font=dict(color=theme["text"], size=16)),
        height=370,
        margin=dict(l=56, r=20, t=78, b=46),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["card_bg"],
        font=dict(color=theme["text"], family="Inter, sans-serif"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=theme["text"], size=12)),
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
            st.subheader(
                f"{session.get('session_name', '')} — {session.get('circuit_short_name', '')} ({session.get('year', '')})"
            )
        if weather:
            w1, w2, w3, w4 = st.columns(4)
            w1.metric("Air Temp", f"{weather['air_temperature']:.1f} °C")
            w2.metric("Track Temp", f"{weather['track_temperature']:.1f} °C")
            w3.metric("Humidity", f"{weather['humidity']:.0f}%")
            w4.metric("Rain", "Yes 🌧️" if weather["rainfall"] else "No ☀️")

        st.write("")
        st.markdown("#### Driver Standings")
        ds = get_current_driver_standings()
        if ds:
            rows = []
            for s in ds:
                t_col = f"#{s['team_colour']}" if s.get("team_colour") else charts.TEAM_COLORS.get(s["team"], theme["muted"])
                team_html = f'<span class="team-cell"><span class="team-stripe" style="background:{t_col};"></span>{s["team"]}</span>'
                rows.append({
                    "Pos": _format_pos_badge(s["position"]),
                    "Δ": _format_delta_badge(s["position"], s.get("position_start")),
                    "Photo": s["headshot_url"],
                    "Driver": f'<b>{s["name"]}</b>',
                    "Team": team_html,
                    "Points": f'<span class="pts-mono">{s["points"]:g}</span>',
                })
            st.markdown(render_html_table(rows, image_col="Photo"), unsafe_allow_html=True)

        st.markdown("#### Constructor Standings")
        ts = get_current_team_standings()
        if ts:
            t_rows = []
            for s in ts:
                t_col = f"#{s['team_colour']}" if s.get("team_colour") else charts.TEAM_COLORS.get(s["team"], theme["muted"])
                team_html = f'<span class="team-cell"><span class="team-stripe" style="background:{t_col};"></span><b>{s["team"]}</b></span>'
                t_rows.append({
                    "Pos": _format_pos_badge(s["position"]),
                    "Δ": _format_delta_badge(s["position"], s.get("position_start")),
                    "Team": team_html,
                    "Points": f'<span class="pts-mono">{s["points"]:g}</span>',
                })
            st.markdown(render_html_table(t_rows), unsafe_allow_html=True)
    except Exception as e:
        st.error(f"Couldn't load current standings. Details: {e}")

# TAB 6: Next Race Predictor & ML Backtest Lab
with tab_predict:
    st.caption(
        "7-feature XGBoost Learning-to-Rank model evaluated with honest out-of-sample walk-forward validation."
    )
    try:
        with st.spinner("Training 7-feature XGBoost ranker & running walk-forward validation..."):
            bundle = get_ml_bundle()

        model = bundle.get("model")
        df_train = bundle.get("df_train")
        latest_state = bundle.get("latest_state", {})
        cv = bundle.get("cv_metrics", {})
        importances = bundle.get("feature_importances", {})
        total_races = bundle.get("total_races", 0)

        if model is None:
            st.warning("Not enough completed race sessions found to train the ML model yet.")
        else:
            eval_n = cv.get("races_evaluated", 0)
            st.markdown(
                f"##### 📈 Walk-Forward Validation "
                f"<span style='font-size:0.82rem;font-weight:500;color:{theme['muted']};'>"
                f"(Last {eval_n} unseen races · {total_races} races in dataset · 7 pre-race features)</span>",
                unsafe_allow_html=True,
            )
            cv1, cv2, cv3, cv4 = st.columns(4)
            cv1.metric("Top-5 Overlap", f"{cv.get('top5_overlap', 0) * 100:.1f}%")
            cv2.metric("Podium Overlap", f"{cv.get('podium_overlap', 0) * 100:.1f}%")
            cv3.metric("Avg Error (MAE)", f"±{cv.get('mae', 0):.2f} pos")
            cv4.metric("Rank Correlation", f"{cv.get('spearman', 0):.2f}")

            st.write("")
            next_race, predicted, used_qualifying = ml_predict.predict_next_race_ml(model, latest_state)

            if next_race is not None:
                sub_next, sub_bt, sub_insights = st.tabs([
                    "🔮 Next Race Forecast",
                    "🧪 Past Race Backtest",
                    "📊 Model Insights",
                ])
            else:
                sub_bt, sub_insights, sub_next = st.tabs([
                    "🧪 Past Race Backtest",
                    "📊 Model Insights",
                    "🔮 Next Race Forecast",
                ])

            with sub_next:
                if next_race is None:
                    st.info(
                        "No upcoming race remains on the current season calendar. "
                        "Use the **🧪 Past Race Backtest** tab to test the model against any completed Grand Prix."
                    )
                elif predicted:
                    st.subheader(f"📅 Round {next_race['round']}: {next_race['name']} ({next_race['date']})")
                    st.success(
                        "✅ Using actual qualifying grid."
                        if used_qualifying
                        else "ℹ️ Qualifying pending — estimating starting order from recent 3-race form."
                    )
                    p_rows = []
                    for r in predicted:
                        t_col = charts.TEAM_COLORS.get(r["team_name"], theme["muted"])
                        team_html = (
                            f'<span class="team-cell">'
                            f'<span class="team-stripe" style="background:{t_col};"></span>{r["team_name"]}</span>'
                        )
                        p_rows.append(
                            {
                                "Pos": _format_pos_badge(r["predicted_position"]),
                                "Driver": f'<b>{r.get("driver_name") or r["driver_code"]}</b>',
                                "Team": team_html,
                                "Grid/Form": f'<span class="pts-mono">{r["grid_position"]:.1f}</span>',
                                "Recent Avg": f'<span class="pts-mono">{r["recent_form_avg"]:.1f}</span>',
                                "Team Pace": f'<span class="pts-mono">{r["team_form_avg"]:.1f}</span>',
                                "Score": f'<span class="pts-mono">{r["predicted_score"]:.2f}</span>',
                            }
                        )
                    st.markdown(render_html_table(p_rows), unsafe_allow_html=True)

            with sub_bt:
                bt_options = ml_predict.get_backtest_race_options(df_train)
                if not bt_options:
                    st.info("Not enough historical races to run a leak-free backtest yet.")
                else:
                    bt_map = {opt["label"]: opt for opt in bt_options}
                    chosen_bt_lbl = st.selectbox(
                        "Select a completed Grand Prix to backtest (model trains strictly on prior races only)",
                        options=list(bt_map.keys()),
                        index=0,
                        key="ml_backtest_race",
                    )
                    chosen_bt = bt_map[chosen_bt_lbl]
                    bt_rows, bt_metrics = ml_predict.run_race_backtest(df_train, chosen_bt["race_id"])

                    if bt_rows:
                        st.caption(
                            f"Trained strictly on **{bt_metrics['prior_races_trained']}** races completed before "
                            f"**{chosen_bt['year']} {chosen_bt['event_name']}** — zero future data leakage."
                        )
                        bm1, bm2, bm3, bm4 = st.columns(4)
                        bm1.metric("Top-5 Hits", f"{bt_metrics['top5_hits']} / 5")
                        bm2.metric("Podium Hits", f"{bt_metrics['podium_hits']} / 3")
                        bm3.metric("Race MAE", f"±{bt_metrics['mae']:.2f} pos")
                        bm4.metric("Spearman Corr.", f"{bt_metrics['spearman']:.2f}")

                        st.plotly_chart(
                            charts.build_backtest_scatter_plotly(
                                bt_rows, f"{chosen_bt['year']} {chosen_bt['event_name']}", theme
                            ),
                            use_container_width=True,
                            key="ml_backtest_scatter",
                        )

                        table_rows = []
                        for r in bt_rows:
                            t_col = r.get("team_color") or charts.TEAM_COLORS.get(r["team_name"], theme["muted"])
                            team_html = (
                                f'<span class="team-cell">'
                                f'<span class="team-stripe" style="background:{t_col};"></span>{r["team_name"]}</span>'
                            )
                            table_rows.append(
                                {
                                    "Pred": _format_pos_badge(int(r["predicted_position"])),
                                    "Actual": _format_pos_badge(int(r["finishing_position"])),
                                    "Error": _format_error_badge(int(r["predicted_position"]), int(r["finishing_position"])),
                                    "Driver": f'<b>{r["driver_name"]}</b>',
                                    "Team": team_html,
                                    "Grid": f'<span class="pts-mono">P{int(r["grid_position"])}</span>',
                                    "Recent Form": f'<span class="pts-mono">{r["recent_form_avg"]:.1f}</span>',
                                    "Score": f'<span class="pts-mono">{r["predicted_score"]:.2f}</span>',
                                }
                            )
                        st.markdown(render_html_table(table_rows), unsafe_allow_html=True)

            with sub_insights:
                st.plotly_chart(
                    charts.build_feature_importance_plotly(importances, theme),
                    use_container_width=True,
                    key="ml_feature_importance",
                )
                st.markdown("##### 🧠 How the Model Works")
                i1, i2 = st.columns(2)
                with i1:
                    st.info(
                        "**Learning-to-Rank (`rank:ndcg`)**\n\n"
                        "Instead of predicting raw points or lap times independently, the XGBoost ranker "
                        "groups all 20 drivers per Grand Prix and learns relative finishing order."
                    )
                with i2:
                    st.info(
                        "**Zero Lookahead Leakage**\n\n"
                        "Every rolling feature (driver form, constructor pace, circuit history, racecraft, "
                        "and DNF rate) is computed strictly from races completed *before* each target event."
                    )
    except Exception as e:
        st.error(f"Couldn't build prediction. Details: {e}")

# TAB 7: F1 Arcade (Lights Out + Guess the Circuit)
with tab_arcade:
    st.caption("Test your race start reflexes and Formula 1 circuit recognition!")
    game_lights, game_circuit = st.tabs(["🚦 Lights Out!", "🗺️ Guess the Circuit"])

    # --- GAME 1: Lights Out! (Client-side JS for true millisecond accuracy) ---
    with game_lights:
        st.markdown(
            "Click **START**, wait for all 5 red lights to go out, then click anywhere on the box (or press **Space**) as fast as you can!"
        )
        lights_html = f"""
        <div id="game-box" style="
            margin: 4px;
            background:{theme['card_bg']}; border:1px solid {theme['border']};
            border-radius:16px; padding:28px 20px 24px 20px; text-align:center;
            font-family: Inter, -apple-system, BlinkMacSystemFont, sans-serif;
            user-select:none; cursor:pointer; color:{theme['text']};
            box-shadow:{theme['shadow']};">
            <div style="display:inline-flex; gap:14px; padding:14px 20px; border-radius:14px;
                        background:#14151A; border:1px solid #2A2C35; margin-bottom:24px;">
                <div class="pod" style="display:flex;flex-direction:column;gap:8px;padding:6px;background:#0C0D10;border-radius:10px;">
                    <div style="width:32px;height:32px;border-radius:50%;background:#1D1F27;"></div>
                    <div class="light" style="width:32px;height:32px;border-radius:50%;background:#26262e;border:2px solid #111;transition:background 0.04s;"></div>
                </div>
                <div class="pod" style="display:flex;flex-direction:column;gap:8px;padding:6px;background:#0C0D10;border-radius:10px;">
                    <div style="width:32px;height:32px;border-radius:50%;background:#1D1F27;"></div>
                    <div class="light" style="width:32px;height:32px;border-radius:50%;background:#26262e;border:2px solid #111;transition:background 0.04s;"></div>
                </div>
                <div class="pod" style="display:flex;flex-direction:column;gap:8px;padding:6px;background:#0C0D10;border-radius:10px;">
                    <div style="width:32px;height:32px;border-radius:50%;background:#1D1F27;"></div>
                    <div class="light" style="width:32px;height:32px;border-radius:50%;background:#26262e;border:2px solid #111;transition:background 0.04s;"></div>
                </div>
                <div class="pod" style="display:flex;flex-direction:column;gap:8px;padding:6px;background:#0C0D10;border-radius:10px;">
                    <div style="width:32px;height:32px;border-radius:50%;background:#1D1F27;"></div>
                    <div class="light" style="width:32px;height:32px;border-radius:50%;background:#26262e;border:2px solid #111;transition:background 0.04s;"></div>
                </div>
                <div class="pod" style="display:flex;flex-direction:column;gap:8px;padding:6px;background:#0C0D10;border-radius:10px;">
                    <div style="width:32px;height:32px;border-radius:50%;background:#1D1F27;"></div>
                    <div class="light" style="width:32px;height:32px;border-radius:50%;background:#26262e;border:2px solid #111;transition:background 0.04s;"></div>
                </div>
            </div>
            <div id="status-text" style="font-size:1.45rem;font-weight:800;margin-bottom:6px;">Click START to begin</div>
            <div id="sub-text" style="font-size:0.92rem;color:{theme['muted']};margin-bottom:18px;">Average F1 driver reaction: ~0.200s (200 ms)</div>
            <button id="start-btn" style="
                background:{theme['accent']};color:white;border:none;border-radius:10px;
                padding:10px 28px;font-size:0.95rem;font-weight:700;cursor:pointer;letter-spacing:0.4px;">
                START
            </button>
            <div id="best-text" style="margin-top:14px;font-size:0.88rem;font-family:monospace;color:{theme['muted']};">Best: —</div>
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
        components.html(lights_html, height=365)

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
            try:
                meetings = [m for m in get_meetings(year) if "testing" not in m.get("meeting_name", "").lower()]
            except Exception:
                st.session_state.quiz_round = None
                return
            if not meetings or len(meetings) < 4:
                st.session_state.quiz_round = None
                return

            for _ in range(5):
                try:
                    target = random.choice(meetings)
                    sessions = get_sessions_for_meeting(target["meeting_key"])
                    race = next((s for s in sessions if s["session_name"] == "Race"), sessions[0] if sessions else None)
                    if not race:
                        continue
                    fastest = get_fastest_lap(race["session_key"])
                    if not fastest:
                        continue
                    trace = get_lap_trace(
                        race["session_key"], fastest["driver_number"], fastest["date_start"], fastest["lap_duration"]
                    )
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
                except Exception:
                    continue

            st.session_state.quiz_round = None

        q1, q2, q3, q4 = st.columns([1, 1, 1, 1.5])
        q1.metric("Score", st.session_state.quiz_score)
        q2.metric("Streak", f"{st.session_state.quiz_streak} 🔥")
        q3.metric("Best", f"{st.session_state.quiz_best} 🏆")

        if st.session_state.quiz_round is None:
            with q4:
                st.write("")
                if st.button("🚀 Start Game", key="start_circuit_btn", use_container_width=True):
                    with st.spinner("Loading circuit silhouette..."):
                        load_new_circuit()
                    st.rerun()
            st.info("Click **🚀 Start Game** above to start guessing F1 track silhouettes!")
        else:
            qr = st.session_state.quiz_round
            df_q = pd.DataFrame(qr["trace"])
            fig_q = go.Figure(
                go.Scatter(
                    x=df_q["x"],
                    y=df_q["y"],
                    mode="lines",
                    line=dict(color=theme["accent"], width=7),
                    hoverinfo="skip",
                )
            )
            fig_q.update_yaxes(scaleanchor="x", scaleratio=1, visible=False)
            fig_q.update_xaxes(visible=False)
            fig_q.update_layout(
                height=340,
                margin=dict(l=10, r=10, t=10, b=10),
                paper_bgcolor=theme["bg"],
                plot_bgcolor=theme["bg"],
                showlegend=False,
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
                padding:24px 0 10px 0;margin-top:36px;border-top:1px solid {theme['border']};">
        Built with <b>Python</b>, <b>Streamlit</b>, <b>Plotly</b>, <b>Three.js</b> &amp; <b>XGBoost</b> ·
        Live data powered by <b>Jolpica-F1</b> &amp; <b>OpenF1</b>
    </div>
    """,
    unsafe_allow_html=True,
)
