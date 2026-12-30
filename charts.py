"""
charts.py
---------
Chart-building functions shared by the CLI (main.py, matplotlib)
and the web app (app.py, interactive Plotly).
"""

import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import f1_api


# --- CLI (matplotlib) ---
def build_driver_standings_fig(season: int, top: int = 8) -> plt.Figure:
    standings = f1_api.get_driver_standings(season)[:top]
    names = [f"{s['Driver']['givenName'][0]}. {s['Driver']['familyName']}" for s in standings]
    points = [float(s["points"]) for s in standings]
    colors = plt.cm.viridis_r([i / max(len(names), 1) for i in range(len(names))])
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.barh(names, points, color=colors)
    ax.invert_yaxis()
    ax.set_xlabel("Points")
    ax.set_title(f"{season} Driver Standings (Top {top})")
    ax.bar_label(bars, fmt="%.0f", padding=3)
    fig.tight_layout()
    return fig


def build_points_progression_fig(season: int, top: int = 8) -> plt.Figure:
    race_labels, progression = f1_api.get_driver_points_progression(season)
    final_points = {code: values[-1] for code, values in progression.items()}
    top_drivers = sorted(final_points, key=final_points.get, reverse=True)[:top]
    return _build_progression_fig(
        race_labels, progression, top_drivers, f"{season} Points Progression (Top {top} Drivers)"
    )


def build_comparison_fig(season: int, driver_codes: list[str]) -> plt.Figure:
    race_labels, progression = f1_api.get_driver_points_progression(season)
    valid_codes = [c for c in driver_codes if c in progression]
    title = f"{season} Comparison: " + " vs ".join(valid_codes) if valid_codes else f"{season} Comparison"
    return _build_progression_fig(race_labels, progression, valid_codes, title)


def _build_progression_fig(race_labels, progression, codes, title) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(10, 6))
    x = range(1, len(race_labels) + 1)
    for code in codes:
        ax.plot(x, progression[code], marker="o", markersize=3, linewidth=2, label=code)
    ax.set_xlabel("Race (Round)")
    ax.set_ylabel("Cumulative Points")
    ax.set_title(title)
    ax.legend(loc="upper left", ncol=2)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def build_constructor_standings_fig(season: int) -> plt.Figure:
    standings = f1_api.get_constructor_standings(season)
    names = [s["Constructor"]["name"] for s in standings]
    points = [float(s["points"]) for s in standings]
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(points, labels=names, autopct="%1.1f%%", startangle=90, pctdistance=0.8)
    ax.set_title(f"{season} Constructor Points Share")
    fig.tight_layout()
    return fig


# --- Shared Plotly Theme Helper ---
def _apply_plotly_theme(fig: go.Figure, theme: dict, title: str) -> None:
    is_light = theme["bg"].upper() in ("#FFFFFF", "#FFF", "#F8F9FB")
    fig.update_layout(
        template="plotly_white" if is_light else "plotly_dark",
        title=dict(text=title, x=0.01, xanchor="left", font=dict(color=theme["text"], size=16)),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["card_bg"],
        font=dict(color=theme["text"], family="Inter, -apple-system, BlinkMacSystemFont, sans-serif"),
        legend=dict(font=dict(color=theme["text"])),
        margin=dict(l=48, r=24, t=68, b=36),
    )
    fig.update_xaxes(
        gridcolor=theme["border"],
        tickfont=dict(color=theme["text"]),
        title_font=dict(color=theme["text"]),
        zerolinecolor=theme["border"],
    )
    fig.update_yaxes(
        gridcolor=theme["border"],
        tickfont=dict(color=theme["text"]),
        title_font=dict(color=theme["text"]),
        zerolinecolor=theme["border"],
    )


# --- Web App (Interactive Plotly) ---
def build_comparison_plotly(season: int, driver_codes: list[str], theme: dict, photo_meta: dict) -> go.Figure:
    race_labels, progression = f1_api.get_driver_points_progression(season)
    fig = go.Figure()
    for code in driver_codes:
        if code not in progression:
            continue
        meta = photo_meta.get(code, {})
        color = f"#{meta['team_colour']}" if meta.get("team_colour") else None
        fig.add_trace(
            go.Scatter(
                x=race_labels,
                y=progression[code],
                mode="lines+markers",
                name=code,
                line=dict(width=3, color=color),
                hovertemplate="<b>%{fullData.name}</b><br>%{x}: %{y:.0f} pts<extra></extra>",
            )
        )
    _apply_plotly_theme(fig, theme, f"{season} Points Progression")
    fig.update_layout(
        xaxis_title="Round",
        yaxis_title="Cumulative Points",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(color=theme["text"])),
    )
    return fig


TEAM_COLORS = {
    "Mercedes": "#00D2BE",
    "Ferrari": "#DC0000",
    "Red Bull": "#3671C6",
    "Red Bull Racing": "#3671C6",
    "McLaren": "#FF8000",
    "Aston Martin": "#006F62",
    "Alpine F1 Team": "#0090FF",
    "Alpine": "#0090FF",
    "Renault": "#F5D000",
    "Williams": "#005AFF",
    "Racing Bulls": "#6692FF",
    "RB F1 Team": "#6692FF",
    "AlphaTauri": "#2B4562",
    "Toro Rosso": "#469BFF",
    "Haas F1 Team": "#B6BABD",
    "Sauber": "#52E252",
    "Kick Sauber": "#52E252",
    "Audi": "#E10600",
    "Cadillac": "#C5A059",
    "Alfa Romeo": "#900000",
    "Force India": "#F596C8",
    "Racing Point": "#F596C8",
    "Lotus F1": "#FFB800",
    "Team Lotus": "#FFB800",
    "Lotus": "#1A6B4A",
    "Lotus-Ford": "#1A6B4A",
    "Lotus-Climax": "#1A6B4A",
    "Lotus-Honda": "#FACC15",
    "Brawn": "#B8FF00",
    "Benetton": "#00A8E8",
    "Tyrrell": "#1E40AF",
    "Brabham": "#0F4C81",
    "Jordan": "#EAB308",
    "BAR": "#94A3B8",
    "Honda": "#E2E8F0",
    "BMW Sauber": "#1D4ED8",
    "Toyota": "#EF4444",
    "Matra": "#2563EB",
    "Maserati": "#B91C1C",
    "Cooper": "#15803D",
    "BRM": "#065F46",
    "Ligier": "#0284C7",
    "March": "#EA580C",
    "Stewart": "#64748B",
    "Jaguar": "#16A34A",
    "Toleman": "#3B82F6",
    "Minardi": "#334155",
    "Arrows": "#F97316",
    "Prost": "#1D4ED8",
}


def build_career_plotly(
    driver_name: str,
    career: list[dict],
    theme: dict,
    champ_years: set[int] | None = None,
) -> go.Figure:
    df = pd.DataFrame(career)
    champ_years = champ_years or set()

    bar_colors = [TEAM_COLORS.get(t, theme["accent"]) for t in df["team"]]
    max_pts = float(df["points"].max()) if not df.empty else 10.0
    seasons_int = [int(s) for s in df["season"]]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=seasons_int,
            y=df["points"],
            name="Points",
            marker=dict(color=bar_colors, line=dict(color=theme["bg"], width=0.5)),
            hovertemplate=(
                "<b>Season %{x}</b><br>"
                "Team: %{customdata[0]}<br>"
                "Points: <b>%{y:.0f}</b><br>"
                "Wins: <b>%{customdata[1]}</b> · Podiums: <b>%{customdata[2]}</b>"
                "<extra></extra>"
            ),
            customdata=df[["team", "wins", "podiums"]].values,
        )
    )
    for _, row in df.iterrows():
        yr = int(row["season"])
        if yr in champ_years:
            fig.add_annotation(
                x=yr,
                y=float(row["points"]),
                text="★",
                showarrow=False,
                yshift=16,
                font=dict(size=18, color="#F59E0B"),
            )
    _apply_plotly_theme(fig, theme, f"{driver_name} — Points per Season")
    fig.update_layout(
        xaxis_title="Season",
        yaxis_title="Championship Points",
        yaxis=dict(range=[0, max(max_pts * 1.24, 15)]),
        height=430,
    )
    fig.update_xaxes(
        type="linear",
        dtick=1,
        tickmode="linear",
        tickangle=-45 if len(seasons_int) > 10 else 0,
        range=[min(seasons_int) - 0.6, max(seasons_int) + 0.6],
    )
    return fig


def build_career_wins_podiums_plotly(
    driver_name: str,
    career: list[dict],
    theme: dict,
    champ_years: set[int] | None = None,
) -> go.Figure:
    """Season-by-season Wins & Podiums chart — ideal for cross-era F1 legends."""
    df = pd.DataFrame(career)
    champ_years = champ_years or set()
    seasons_int = [int(s) for s in df["season"]]
    max_val = max(int(df["podiums"].max()), int(df["wins"].max()), 3) if not df.empty else 5

    is_light = theme["bg"].upper() in ("#FFFFFF", "#FFF", "#F8F9FB")
    pod_color = "rgba(100, 116, 139, 0.35)" if is_light else "rgba(148, 163, 184, 0.32)"
    win_colors = [TEAM_COLORS.get(t, theme["accent"]) for t in df["team"]]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=seasons_int,
            y=df["podiums"],
            name="Podiums",
            marker=dict(color=pod_color, line=dict(color=theme["border"], width=0.8)),
            hovertemplate=(
                "<b>Season %{x}</b> (%{customdata[0]})<br>"
                "Podiums: <b>%{y}</b> · Races: %{customdata[1]}<extra></extra>"
            ),
            customdata=df[["team", "races"]].values,
        )
    )
    fig.add_trace(
        go.Bar(
            x=seasons_int,
            y=df["wins"],
            name="Wins",
            marker=dict(color=win_colors, line=dict(color=theme["bg"], width=0.5)),
            hovertemplate=(
                "<b>Season %{x}</b> (%{customdata[0]})<br>"
                "Wins: <b>%{y}</b> · Points: %{customdata[1]:.0f}<extra></extra>"
            ),
            customdata=df[["team", "points"]].values,
        )
    )

    for _, row in df.iterrows():
        yr = int(row["season"])
        if yr in champ_years:
            top_y = max(float(row["podiums"]), float(row["wins"]))
            fig.add_annotation(
                x=yr,
                y=top_y,
                text="★",
                showarrow=False,
                yshift=16,
                font=dict(size=18, color="#F59E0B"),
            )

    _apply_plotly_theme(fig, theme, f"{driver_name} — Wins & Podiums per Season")
    fig.update_layout(
        barmode="overlay",
        xaxis_title="Season",
        yaxis_title="Count",
        yaxis=dict(range=[0, max(max_val * 1.28, 4)]),
        height=430,
        margin=dict(l=48, r=24, t=78, b=42),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    fig.update_xaxes(
        type="linear",
        dtick=1,
        tickmode="linear",
        tickangle=-45 if len(seasons_int) > 10 else 0,
        range=[min(seasons_int) - 0.6, max(seasons_int) + 0.6],
    )
    return fig


def build_career_comparison_plotly(
    d1_name: str,
    d1_career: list[dict],
    d1_color: str,
    d2_name: str,
    d2_career: list[dict],
    d2_color: str,
    theme: dict,
    metric: str = "wins",
    align: str = "career_year",
) -> go.Figure:
    """
    Compares two drivers' cumulative career arcs (Wins, Podiums, or Points),
    aligned either by Career Season # (1..N) or Calendar Year (1950..2026).
    """
    metric_meta = {
        "wins": ("Cumulative Wins", "Wins"),
        "podiums": ("Cumulative Podiums", "Podiums"),
        "points": ("Cumulative Points", "Points"),
    }
    y_title, unit_lbl = metric_meta.get(metric, ("Cumulative Wins", "Wins"))

    def _series(career: list[dict]):
        xs, ys, years, teams = [], [], [], []
        running = 0.0
        for idx, r in enumerate(career, start=1):
            running += float(r.get(metric, 0) or 0)
            xs.append(idx if align == "career_year" else int(r["season"]))
            ys.append(running)
            years.append(int(r["season"]))
            teams.append(r.get("team", ""))
        return xs, ys, years, teams

    x1, y1, yr1, tm1 = _series(d1_career)
    x2, y2, yr2, tm2 = _series(d2_career)

    fig = go.Figure()
    for name, xs, ys, yrs, tms, color, dash in [
        (d1_name, x1, y1, yr1, tm1, d1_color, "solid"),
        (d2_name, x2, y2, yr2, tm2, d2_color, "solid"),
    ]:
        if not xs:
            continue
        custom = [[yr, tm] for yr, tm in zip(yrs, tms)]
        x_hover = "Career Season %{x} (%{customdata[0]})" if align == "career_year" else "Season %{x}"
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines+markers",
                name=name,
                line=dict(color=color, width=3, dash=dash),
                marker=dict(size=6),
                customdata=custom,
                hovertemplate=(
                    f"<b>{name}</b><br>{x_hover}<br>"
                    f"Team: %{{customdata[1]}}<br>"
                    f"{y_title}: <b>%{{y:.0f}}</b> {unit_lbl.lower()}<extra></extra>"
                ),
            )
        )

    title_suffix = "by Career Season #" if align == "career_year" else "by Calendar Year"
    _apply_plotly_theme(fig, theme, f"{d1_name} vs {d2_name} — {y_title} ({title_suffix})")
    fig.update_layout(
        xaxis_title="Career Season #" if align == "career_year" else "Calendar Year",
        yaxis_title=y_title,
        height=440,
        margin=dict(l=54, r=24, t=78, b=46),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    if align == "career_year":
        fig.update_xaxes(dtick=1)
    return fig


def build_h2h_tape_html(
    d1: dict,
    d2: dict,
    rows: list[dict],
    theme: dict,
    duration_ms: int = 850,
) -> str:
    """
    60 FPS requestAnimationFrame animated Tale of the Tape comparison card.
    Bars smoothly expand outward from the center VS axis with staggered cascade
    and synchronized count-up readouts whenever the tab becomes visible.
    """
    import json

    payload = {
        "d1": d1,
        "d2": d2,
        "rows": rows,
        "durationMs": int(duration_ms),
    }
    data_json = json.dumps(payload)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700&family=JetBrains+Mono:wght@700&family=Titillium+Web:wght@700;900&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: {theme['bg']};
    color: {theme['text']};
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    overflow: hidden;
  }}
  .h2h-wrap {{
    margin: 4px 2px;
    background: {theme['card_bg']};
    border: 1px solid {theme['border']};
    border-radius: 14px;
    padding: 20px 22px 18px 22px;
    box-shadow: {theme['shadow']};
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
    min-width: 0;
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
    color: #FFFFFF;
    flex-shrink: 0;
  }}
  .h2h-name {{
    font-family: 'Titillium Web', sans-serif;
    font-size: 1.15rem;
    font-weight: 700;
    line-height: 1.15;
    color: {theme['text']};
  }}
  .h2h-sub {{
    font-size: 0.78rem;
    color: {theme['muted']};
    margin-top: 2px;
  }}
  .h2h-vs {{
    font-family: 'Titillium Web', sans-serif;
    font-weight: 900;
    font-size: 0.96rem;
    color: {theme['muted']};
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
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.55px;
    font-weight: 700;
    color: {theme['muted']};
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
    width: 0%;
    border-radius: 999px;
    will-change: width;
  }}
</style>
</head>
<body>
<div class="h2h-wrap" id="h2hCard"></div>
<script>
const CFG = {data_json};
const card = document.getElementById("h2hCard");

function avatarHtml(drv) {{
  if (drv.photo) {{
    return `<img class="h2h-avatar" src="${{drv.photo}}" referrerpolicy="no-referrer" style="border:2.5px solid ${{drv.color}};" onerror="this.outerHTML='<div class=\\'h2h-avatar-fb\\' style=\\'background:${{drv.color}};\\'>${{drv.initials}}</div>'" />`;
  }}
  return `<div class="h2h-avatar-fb" style="background:${{drv.color}};">${{drv.initials}}</div>`;
}}

function formatVal(v, kind) {{
  if (kind === "pct") return `${{v.toFixed(1)}}%`;
  return `${{Math.round(v)}}`;
}}

let rowsHtml = "";
CFG.rows.forEach((r, idx) => {{
  rowsHtml += `
    <div class="h2h-row">
      <div class="h2h-row-top">
        <span class="h2h-val-l" id="vl_${{idx}}" style="color:${{r.c1_txt}};">0</span>
        <span class="h2h-metric-lbl">${{r.label}}</span>
        <span class="h2h-val-r" id="vr_${{idx}}" style="color:${{r.c2_txt}};">0</span>
      </div>
      <div class="h2h-bar-track">
        <div class="h2h-bar-half left">
          <div class="h2h-bar-fill" id="bl_${{idx}}" style="background:${{CFG.d1.color}};opacity:${{r.op1}};"></div>
        </div>
        <div class="h2h-bar-half">
          <div class="h2h-bar-fill" id="br_${{idx}}" style="background:${{CFG.d2.color}};opacity:${{r.op2}};"></div>
        </div>
      </div>
    </div>
  `;
}});

card.innerHTML = `
  <div class="h2h-header">
    <div class="h2h-drv">
      ${{avatarHtml(CFG.d1)}}
      <div>
        <div class="h2h-name">${{CFG.d1.name}}</div>
        <div class="h2h-sub">${{CFG.d1.sub}}</div>
      </div>
    </div>
    <div class="h2h-vs">VS</div>
    <div class="h2h-drv right">
      <div>
        <div class="h2h-name">${{CFG.d2.name}}</div>
        <div class="h2h-sub">${{CFG.d2.sub}}</div>
      </div>
      ${{avatarHtml(CFG.d2)}}
    </div>
  </div>
  ${{rowsHtml}}
`;

let rafId = null;
let hasPlayed = false;

function easeOutCubic(t) {{
  return 1 - Math.pow(1 - t, 3);
}}

function setZeroState() {{
  CFG.rows.forEach((r, idx) => {{
    document.getElementById(`bl_${{idx}}`).style.width = "0%";
    document.getElementById(`br_${{idx}}`).style.width = "0%";
    document.getElementById(`vl_${{idx}}`).textContent = formatVal(0, r.kind);
    document.getElementById(`vr_${{idx}}`).textContent = formatVal(0, r.kind);
  }});
}}

function playAnimation() {{
  if (hasPlayed) return;
  hasPlayed = true;
  if (rafId) cancelAnimationFrame(rafId);

  const duration = CFG.durationMs || 850;
  const stagger = 55;
  let startTs = null;

  function step(ts) {{
    if (!startTs) startTs = ts;
    const elapsed = ts - startTs;
    let allDone = true;

    CFG.rows.forEach((r, idx) => {{
      const local = Math.max(0, elapsed - idx * stagger);
      const raw = Math.min(1, local / duration);
      if (raw < 1) allDone = false;
      const e = easeOutCubic(raw);

      document.getElementById(`bl_${{idx}}`).style.width = `${{(r.w1 * e).toFixed(2)}}%`;
      document.getElementById(`br_${{idx}}`).style.width = `${{(r.w2 * e).toFixed(2)}}%`;
      document.getElementById(`vl_${{idx}}`).textContent = formatVal(r.v1 * e, r.kind);
      document.getElementById(`vr_${{idx}}`).textContent = formatVal(r.v2 * e, r.kind);
    }});

    if (!allDone) {{
      rafId = requestAnimationFrame(step);
    }}
  }}

  rafId = requestAnimationFrame(step);
}}

function resetAnimation() {{
  if (!hasPlayed) return;
  hasPlayed = false;
  if (rafId) cancelAnimationFrame(rafId);
  setZeroState();
}}

function isFrameInViewport() {{
  try {{
    const fe = window.frameElement;
    if (fe && window.parent) {{
      const r = fe.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return false;
      const vh = window.parent.innerHeight || 800;
      return r.bottom > 40 && r.top < vh - 40;
    }}
  }} catch (e) {{}}
  return true;
}}

function checkVisibility() {{
  if (card.clientWidth < 50) {{
    resetAnimation();
    return;
  }}
  if (isFrameInViewport() && !hasPlayed) {{
    playAnimation();
  }}
}}

setZeroState();
checkVisibility();
setInterval(checkVisibility, 180);
</script>
</body>
</html>"""


def build_season_duel_html(
    d1_code: str,
    d1_color: str,
    d2_code: str,
    d2_color: str,
    rows: list[dict],
    theme: dict,
    subtitle: str = "HEAD-TO-HEAD DUEL",
    duration_ms: int = 780,
) -> str:
    """
    Compact, uncluttered 60 FPS animated 4-row Season Head-to-Head Duel strip
    designed to pair cleanly beneath the two Driver Cards on Tab 1.
    """
    import json

    payload = {
        "d1": {"code": d1_code, "color": d1_color},
        "d2": {"code": d2_code, "color": d2_color},
        "subtitle": subtitle,
        "rows": rows,
        "durationMs": int(duration_ms),
    }
    data_json = json.dumps(payload)

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@600;700&family=JetBrains+Mono:wght@700&family=Titillium+Web:wght@700;900&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: {theme['bg']};
    color: {theme['text']};
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    overflow: hidden;
  }}
  .duel-card {{
    margin: 4px 2px;
    background: {theme['card_bg']};
    border: 1px solid {theme['border']};
    border-radius: 14px;
    padding: 14px 20px 16px 20px;
    box-shadow: {theme['shadow']};
  }}
  .duel-hdr {{
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    padding-bottom: 10px;
    margin-bottom: 12px;
    border-bottom: 1px solid {theme['border']};
  }}
  .duel-tag {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'Titillium Web', sans-serif;
    font-size: 0.98rem;
    font-weight: 900;
    letter-spacing: 0.5px;
  }}
  .duel-tag.right {{
    justify-content: flex-end;
  }}
  .dot {{
    width: 9px;
    height: 9px;
    border-radius: 50%;
    display: inline-block;
  }}
  .duel-sub {{
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: {theme['muted']};
    background: {theme['row_alt']};
    border: 1px solid {theme['border']};
    border-radius: 999px;
    padding: 3px 12px;
  }}
  .duel-row {{
    margin-bottom: 10px;
  }}
  .duel-row:last-child {{
    margin-bottom: 0;
  }}
  .duel-top {{
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    font-size: 0.84rem;
    margin-bottom: 4px;
  }}
  .val-l {{ font-family: 'JetBrains Mono', monospace; font-weight: 700; text-align: left; }}
  .val-r {{ font-family: 'JetBrains Mono', monospace; font-weight: 700; text-align: right; }}
  .lbl {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: {theme['muted']};
    padding: 0 12px;
    position: relative;
  }}
  .tip-wrap {{
    position: relative;
    display: inline-flex;
    align-items: center;
    cursor: help;
  }}
  .tip-dot {{
    width: 14px;
    height: 14px;
    border-radius: 50%;
    border: 1px solid {theme['border']};
    background: {theme['row_alt']};
    color: {theme['muted']};
    font-size: 9px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    line-height: 1;
    transition: border-color 0.15s, color 0.15s;
  }}
  .tip-wrap:hover .tip-dot {{
    border-color: {theme['accent']};
    color: {theme['accent']};
  }}
  .tip-box {{
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
    bottom: calc(100% + 7px);
    width: 240px;
    padding: 7px 10px;
    border-radius: 8px;
    background: {theme['card_bg']};
    border: 1px solid {theme['border']};
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
    color: {theme['text']};
    font-family: 'Inter', -apple-system, sans-serif;
    font-size: 0.72rem;
    font-weight: 500;
    text-transform: none;
    letter-spacing: 0;
    line-height: 1.35;
    text-align: center;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.15s ease;
    z-index: 30;
  }}
  .tip-wrap.down .tip-box {{
    bottom: auto;
    top: calc(100% + 7px);
  }}
  .tip-wrap:hover .tip-box {{
    opacity: 1;
  }}
  .track {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
    height: 7px;
  }}
  .half {{
    background: {theme['row_alt']};
    border-radius: 999px;
    overflow: hidden;
    display: flex;
  }}
  .half.left {{ justify-content: flex-end; }}
  .fill {{
    height: 100%;
    width: 0%;
    border-radius: 999px;
    will-change: width;
  }}
</style>
</head>
<body>
<div class="duel-card" id="duelCard"></div>
<script>
const CFG = {data_json};
const card = document.getElementById("duelCard");

function fmtVal(v, kind) {{
  if (kind === "signed") {{
    const sign = v > 0.05 ? "+" : "";
    return `${{sign}}${{v.toFixed(1)}}`;
  }}
  return `${{Math.round(v)}}`;
}}

let rowsHtml = "";
CFG.rows.forEach((r, idx) => {{
  const tipHtml = r.tip
    ? `<span class="tip-wrap ${{idx === 0 ? "down" : ""}}"><span class="tip-dot">?</span><span class="tip-box">${{r.tip}}</span></span>`
    : "";
  rowsHtml += `
    <div class="duel-row">
      <div class="duel-top">
        <span class="val-l" id="dl_${{idx}}" style="color:${{r.c1_txt}};">0</span>
        <span class="lbl">${{r.label}}${{tipHtml}}</span>
        <span class="val-r" id="dr_${{idx}}" style="color:${{r.c2_txt}};">0</span>
      </div>
      <div class="track">
        <div class="half left"><div class="fill" id="fl_${{idx}}" style="background:${{CFG.d1.color}};opacity:${{r.op1}};"></div></div>
        <div class="half"><div class="fill" id="fr_${{idx}}" style="background:${{CFG.d2.color}};opacity:${{r.op2}};"></div></div>
      </div>
    </div>
  `;
}});

card.innerHTML = `
  <div class="duel-hdr">
    <div class="duel-tag"><span class="dot" style="background:${{CFG.d1.color}};"></span>${{CFG.d1.code}}</div>
    <div class="duel-sub">${{CFG.subtitle}}</div>
    <div class="duel-tag right">${{CFG.d2.code}}<span class="dot" style="background:${{CFG.d2.color}};"></span></div>
  </div>
  ${{rowsHtml}}
`;

let rafId = null;
let hasPlayed = false;

function easeOutCubic(t) {{ return 1 - Math.pow(1 - t, 3); }}

function setZero() {{
  CFG.rows.forEach((r, idx) => {{
    document.getElementById(`fl_${{idx}}`).style.width = "0%";
    document.getElementById(`fr_${{idx}}`).style.width = "0%";
    document.getElementById(`dl_${{idx}}`).textContent = fmtVal(0, r.kind);
    document.getElementById(`dr_${{idx}}`).textContent = fmtVal(0, r.kind);
  }});
}}

function play() {{
  if (hasPlayed) return;
  hasPlayed = true;
  if (rafId) cancelAnimationFrame(rafId);
  const dur = CFG.durationMs || 780;
  const stagger = 55;
  let startTs = null;

  function step(ts) {{
    if (!startTs) startTs = ts;
    const elapsed = ts - startTs;
    let done = true;
    CFG.rows.forEach((r, idx) => {{
      const local = Math.max(0, elapsed - idx * stagger);
      const raw = Math.min(1, local / dur);
      if (raw < 1) done = false;
      const e = easeOutCubic(raw);
      document.getElementById(`fl_${{idx}}`).style.width = `${{(r.w1 * e).toFixed(2)}}%`;
      document.getElementById(`fr_${{idx}}`).style.width = `${{(r.w2 * e).toFixed(2)}}%`;
      document.getElementById(`dl_${{idx}}`).textContent = fmtVal(r.v1 * e, r.kind);
      document.getElementById(`dr_${{idx}}`).textContent = fmtVal(r.v2 * e, r.kind);
    }});
    if (!done) rafId = requestAnimationFrame(step);
  }}
  rafId = requestAnimationFrame(step);
}}

function reset() {{
  if (!hasPlayed) return;
  hasPlayed = false;
  if (rafId) cancelAnimationFrame(rafId);
  setZero();
}}

function inView() {{
  try {{
    const fe = window.frameElement;
    if (fe && window.parent) {{
      const r = fe.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return false;
      const vh = window.parent.innerHeight || 800;
      return r.bottom > 40 && r.top < vh - 40;
    }}
  }} catch (e) {{}}
  return true;
}}

function check() {{
  if (card.clientWidth < 50) {{ reset(); return; }}
  if (inView() && !hasPlayed) play();
}}

setZero();
check();
setInterval(check, 180);
</script>
</body>
</html>"""


def build_constructor_share_plotly(standings: list[dict], theme: dict, season: int) -> go.Figure:
    """Clean modern donut chart of constructor points share for a season."""
    names = []
    points = []
    colors = []
    fallback = ["#E10600", "#3671C6", "#00D2BE", "#FF8000", "#A855F7", "#22C55E", "#F59E0B", "#64748B"]
    for i, s in enumerate(standings):
        pts = float(s.get("points", 0) or 0)
        if pts <= 0:
            continue
        cname = s["Constructor"]["name"]
        names.append(cname)
        points.append(pts)
        colors.append(TEAM_COLORS.get(cname, fallback[i % len(fallback)]))

    total_pts = sum(points) or 1.0
    slice_text = [
        f"{(p / total_pts) * 100:.1f}%" if (p / total_pts) * 100 >= 4.5 else ""
        for p in points
    ]
    fig = go.Figure(
        go.Pie(
            labels=names,
            values=points,
            hole=0.56,
            marker=dict(colors=colors, line=dict(color=theme["bg"], width=2)),
            text=slice_text,
            texttemplate="%{text}",
            textinfo="text",
            textposition="inside",
            insidetextorientation="horizontal",
            hovertemplate="<b>%{label}</b><br>Points: <b>%{value:.0f}</b> (%{percent})<extra></extra>",
        )
    )
    _apply_plotly_theme(fig, theme, f"{season} Constructor Points Share")
    fig.update_layout(
        height=440,
        margin=dict(l=20, r=20, t=70, b=60),
        legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5),
        annotations=[
            dict(
                text=f"<b>{total_pts:.0f}</b><br><span style='font-size:11px;color:{theme['muted']}'>Total Pts</span>",
                x=0.5,
                y=0.5,
                font=dict(size=18, color=theme["text"]),
                showarrow=False,
            )
        ],
        meta={"skipAnim": True},
    )
    return fig

def build_telemetry_plotly(traces: list[dict], theme: dict) -> go.Figure:
    """Compares speed (km/h) over normalized lap progress (0-100%) for 1 or 2 drivers."""
    fig = go.Figure()
    for t in traces:
        df = pd.DataFrame(t["data"])
        if df.empty or "speed" not in df.columns:
            continue
        progress = [i / max(len(df) - 1, 1) * 100 for i in range(len(df))]
        fig.add_trace(
            go.Scatter(
                x=progress,
                y=df["speed"],
                mode="lines",
                name=t["label"],
                line=dict(width=2.5, color=t.get("color")),
                hovertemplate=f"<b>{t['label']}</b><br>Lap %: %{{x:.1f}}%<br>Speed: %{{y}} km/h<extra></extra>",
            )
        )
    _apply_plotly_theme(fig, theme, "Fastest Lap Speed Trace Comparison")
    fig.update_layout(
        xaxis_title="Lap Progress (%)",
        yaxis_title="Speed (km/h)",
        hovermode="x unified",
        height=400,
        margin=dict(l=52, r=24, t=78, b=42),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(color=theme["text"], size=12),
        ),
    )
    fig.update_xaxes(title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]))
    fig.update_yaxes(title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]))
    return fig


def build_telemetry_channels_plotly(traces: list[dict], theme: dict) -> go.Figure:
    """
    Synchronized 3-panel telemetry comparison sharing Lap Progress (%):
      Row 1: Speed (km/h)
      Row 2: Throttle (%) & Brake zones
      Row 3: Gear (1–8)
    """
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.50, 0.27, 0.23],
    )

    for t in traces:
        df = pd.DataFrame(t["data"])
        if df.empty or "speed" not in df.columns:
            continue
        n = len(df)
        progress = [i / max(n - 1, 1) * 100.0 for i in range(n)]
        col = t.get("color") or theme["accent"]
        lbl = t["label"]

        # Row 1: Speed
        fig.add_trace(
            go.Scatter(
                x=progress,
                y=df["speed"],
                mode="lines",
                name=lbl,
                legendgroup=lbl,
                line=dict(width=2.4, color=col),
                hovertemplate=f"<b>{lbl}</b> Speed: %{{y:.0f}} km/h<extra></extra>",
            ),
            row=1,
            col=1,
        )

        # Row 2: Throttle (%)
        if "throttle" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=df["throttle"],
                    mode="lines",
                    name=f"{lbl} Throttle",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=2.0, color=col),
                    hovertemplate=f"<b>{lbl}</b> Throttle: %{{y:.0f}}%<extra></extra>",
                ),
                row=2,
                col=1,
            )

        # Row 2 overlay: Brake indicator (normalized to 0..100, subtle dotted)
        if "brake" in df.columns:
            brk_raw = [float(b or 0) for b in df["brake"]]
            max_b = max(brk_raw) if brk_raw else 0.0
            brk = [b * 100.0 for b in brk_raw] if 0 < max_b <= 1 else brk_raw
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=brk,
                    mode="lines",
                    name=f"{lbl} Brake",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=1.4, color=col, dash="dot"),
                    opacity=0.65,
                    hovertemplate=f"<b>{lbl}</b> Brake: %{{y:.0f}}%<extra></extra>",
                ),
                row=2,
                col=1,
            )

        # Row 3: Gear (stepped)
        if "n_gear" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=df["n_gear"],
                    mode="lines",
                    name=f"{lbl} Gear",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=2.0, color=col, shape="hv"),
                    hovertemplate=f"<b>{lbl}</b> Gear: G%{{y}}<extra></extra>",
                ),
                row=3,
                col=1,
            )

    _apply_plotly_theme(fig, theme, "Synchronized Telemetry — Speed · Throttle/Brake · Gear")
    fig.update_layout(
        height=620,
        hovermode="x unified",
        margin=dict(l=58, r=24, t=78, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=theme["text"], size=12)),
        meta={"skipAnim": True},
    )
    fig.update_yaxes(title_text="Speed (km/h)", row=1, col=1, gridcolor=theme["border"])
    fig.update_yaxes(title_text="Thr / Brk (%)", range=[-5, 108], dtick=50, row=2, col=1, gridcolor=theme["border"])
    fig.update_yaxes(title_text="Gear", range=[0.5, 8.6], dtick=2, row=3, col=1, gridcolor=theme["border"])
    fig.update_xaxes(title_text="Lap Progress (%)", row=3, col=1, gridcolor=theme["border"])
    return fig


def build_race_pace_boxplot_plotly(
    laps: list[dict],
    drivers_map: dict[int, dict],
    theme: dict,
    ordered_driver_nums: list[int] | None = None,
    top_n: int = 10,
) -> go.Figure:
    """
    Clean Race Pace distribution (Box Plot) for the top finishers, filtering
    out pit-out laps and Safety Car outliers (> 1.07x median lap time).
    """
    valid_durs = [
        float(l["lap_duration"])
        for l in laps
        if l.get("lap_duration") and not l.get("is_pit_out_lap") and float(l["lap_duration"]) > 40.0
    ]
    if len(valid_durs) < 10:
        return go.Figure()

    median_lap = float(pd.Series(valid_durs).median())
    upper_cutoff = median_lap * 1.07
    lower_cutoff = median_lap * 0.90

    by_driver: dict[int, list[float]] = {}
    for l in laps:
        dur = l.get("lap_duration")
        d_num = l.get("driver_number")
        if not dur or d_num is None or l.get("is_pit_out_lap"):
            continue
        val = float(dur)
        if lower_cutoff <= val <= upper_cutoff:
            by_driver.setdefault(d_num, []).append(val)

    if not by_driver:
        return go.Figure()

    if ordered_driver_nums:
        target_nums = [d for d in ordered_driver_nums if d in by_driver and len(by_driver[d]) >= 5][:top_n]
    else:
        target_nums = sorted(
            [d for d, vals in by_driver.items() if len(vals) >= 5],
            key=lambda d: float(pd.Series(by_driver[d]).median()),
        )[:top_n]

    if not target_nums:
        return go.Figure()

    fig = go.Figure()
    for d_num in target_nums:
        d_info = drivers_map.get(d_num, {})
        code = d_info.get("name_acronym", str(d_num))
        col_hex = d_info.get("team_colour")
        color = f"#{col_hex}" if col_hex else theme["accent"]
        fig.add_trace(
            go.Box(
                y=by_driver[d_num],
                name=code,
                marker=dict(color=color, size=4, opacity=0.7),
                line=dict(color=color, width=2),
                boxmean=True,
                hovertemplate=f"<b>{code}</b><br>Lap Time: <b>%{{y:.2f}}s</b><extra></extra>",
            )
        )

    _apply_plotly_theme(fig, theme, f"Clean Race Pace Distribution (Top {len(target_nums)} Finishers)")
    fig.update_layout(
        xaxis_title="Driver (Finishing Order)",
        yaxis_title="Lap Time (s)",
        height=410,
        showlegend=False,
        margin=dict(l=58, r=24, t=66, b=46),
        meta={"skipAnim": True},
    )
    return fig


COMPOUND_COLORS = {
    "SOFT": "#FF3333",
    "MEDIUM": "#FFD12E",
    "HARD": "#EAEAEA",
    "INTERMEDIATE": "#39B54A",
    "WET": "#0067AD",
}


def build_stints_plotly(
    stints: list[dict],
    drivers_map: dict[int, dict],
    theme: dict,
    ordered_driver_nums: list[int] | None = None,) -> go.Figure:
    """Horizontal bar timeline showing tire compounds, ordered by final race position."""
    is_light = theme["bg"].upper() in ("#FFFFFF", "#FFF", "#F8F9FB")
    compound_colors = dict(COMPOUND_COLORS)
    if is_light:
        compound_colors["HARD"] = "#C7CBD4"

    fig = go.Figure()
    seen_compounds = set()
    for s in stints:
        d_num = s["driver_number"]
        acronym = drivers_map.get(d_num, {}).get("name_acronym", str(d_num))
        compound = (s.get("compound") or "UNKNOWN").upper()
        lap_start = s.get("lap_start", 1)
        lap_end = s.get("lap_end", lap_start)
        length = max(1, lap_end - lap_start + 1)
        show_legend = compound not in seen_compounds
        seen_compounds.add(compound)

        fig.add_trace(
            go.Bar(
                y=[acronym],
                x=[length],
                base=[lap_start],
                orientation="h",
                name=compound,
                legendgroup=compound,
                showlegend=show_legend,
                marker=dict(
                    color=compound_colors.get(compound, "#888888"),
                    line=dict(color=theme["bg"], width=1.2),
                ),
                hovertemplate=f"<b>{acronym}</b> — {compound}<br>Laps {lap_start}–{lap_end} ({length} laps)<extra></extra>",
            )
        )

    _apply_plotly_theme(fig, theme, "Tire Strategy & Stints (Race Finishing Order)")
    fig.update_layout(
        barmode="overlay",
        xaxis_title="Lap Number",
        yaxis_title="Driver",
        height=610,
        margin=dict(l=58, r=24, t=92, b=46),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(color=theme["text"], size=12),
        ),
    )

    if ordered_driver_nums:
        ordered_acronyms = [
            drivers_map[d]["name_acronym"]
            for d in ordered_driver_nums
            if d in drivers_map and drivers_map[d].get("name_acronym")
        ]
        if ordered_acronyms:
            fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(ordered_acronyms)))

    fig.update_xaxes(title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]))
    fig.update_yaxes(title_font=dict(color=theme["text"]), tickfont=dict(color=theme["text"]))
    return fig


def build_telemetry_channels_plotly(traces: list[dict], theme: dict) -> go.Figure:
    """
    Synchronized 3-panel telemetry comparison sharing Lap Progress (%):
      Row 1: Speed (km/h)
      Row 2: Throttle (%) & Brake zones
      Row 3: Gear (1–8)
    """
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.50, 0.27, 0.23],
    )

    for t in traces:
        df = pd.DataFrame(t["data"])
        if df.empty or "speed" not in df.columns:
            continue
        n = len(df)
        progress = [i / max(n - 1, 1) * 100.0 for i in range(n)]
        col = t.get("color") or theme["accent"]
        lbl = t["label"]

        # Row 1: Speed
        fig.add_trace(
            go.Scatter(
                x=progress,
                y=df["speed"],
                mode="lines",
                name=lbl,
                legendgroup=lbl,
                line=dict(width=2.4, color=col),
                hovertemplate=f"<b>{lbl}</b> Speed: %{{y:.0f}} km/h<extra></extra>",
            ),
            row=1,
            col=1,
        )

        # Row 2: Throttle (%)
        if "throttle" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=df["throttle"],
                    mode="lines",
                    name=f"{lbl} Throttle",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=2.0, color=col),
                    hovertemplate=f"<b>{lbl}</b> Throttle: %{{y:.0f}}%<extra></extra>",
                ),
                row=2,
                col=1,
            )

        # Row 2 overlay: Brake indicator (normalized to 0..100, subtle dotted)
        if "brake" in df.columns:
            brk_raw = [float(b or 0) for b in df["brake"]]
            max_b = max(brk_raw) if brk_raw else 0.0
            brk = [b * 100.0 for b in brk_raw] if 0 < max_b <= 1 else brk_raw
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=brk,
                    mode="lines",
                    name=f"{lbl} Brake",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=1.4, color=col, dash="dot"),
                    opacity=0.65,
                    hovertemplate=f"<b>{lbl}</b> Brake: %{{y:.0f}}%<extra></extra>",
                ),
                row=2,
                col=1,
            )

        # Row 3: Gear (stepped)
        if "n_gear" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=progress,
                    y=df["n_gear"],
                    mode="lines",
                    name=f"{lbl} Gear",
                    legendgroup=lbl,
                    showlegend=False,
                    line=dict(width=2.0, color=col, shape="hv"),
                    hovertemplate=f"<b>{lbl}</b> Gear: G%{{y}}<extra></extra>",
                ),
                row=3,
                col=1,
            )

    _apply_plotly_theme(fig, theme, "Synchronized Telemetry — Speed · Throttle/Brake · Gear")
    fig.update_layout(
        height=620,
        hovermode="x unified",
        margin=dict(l=58, r=24, t=78, b=44),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=theme["text"], size=12)),
        meta={"skipAnim": True},
    )
    fig.update_yaxes(title_text="Speed (km/h)", row=1, col=1, gridcolor=theme["border"])
    fig.update_yaxes(title_text="Thr / Brk (%)", range=[-5, 108], dtick=50, row=2, col=1, gridcolor=theme["border"])
    fig.update_yaxes(title_text="Gear", range=[0.5, 8.6], dtick=2, row=3, col=1, gridcolor=theme["border"])
    fig.update_xaxes(title_text="Lap Progress (%)", row=3, col=1, gridcolor=theme["border"])
    return fig


def build_race_pace_boxplot_plotly(
    laps: list[dict],
    drivers_map: dict[int, dict],
    theme: dict,
    ordered_driver_nums: list[int] | None = None,
    top_n: int = 10,
) -> go.Figure:
    """
    Clean Race Pace distribution (Box Plot) for the top finishers, filtering
    out pit-out laps and Safety Car outliers (> 1.07x median lap time).
    """
    valid_durs = [
        float(l["lap_duration"])
        for l in laps
        if l.get("lap_duration") and not l.get("is_pit_out_lap") and float(l["lap_duration"]) > 40.0
    ]
    if len(valid_durs) < 10:
        return go.Figure()

    median_lap = float(pd.Series(valid_durs).median())
    upper_cutoff = median_lap * 1.07
    lower_cutoff = median_lap * 0.90

    by_driver: dict[int, list[float]] = {}
    for l in laps:
        dur = l.get("lap_duration")
        d_num = l.get("driver_number")
        if not dur or d_num is None or l.get("is_pit_out_lap"):
            continue
        val = float(dur)
        if lower_cutoff <= val <= upper_cutoff:
            by_driver.setdefault(d_num, []).append(val)

    if not by_driver:
        return go.Figure()

    if ordered_driver_nums:
        target_nums = [d for d in ordered_driver_nums if d in by_driver and len(by_driver[d]) >= 5][:top_n]
    else:
        target_nums = sorted(
            [d for d, vals in by_driver.items() if len(vals) >= 5],
            key=lambda d: float(pd.Series(by_driver[d]).median()),
        )[:top_n]

    if not target_nums:
        return go.Figure()

    fig = go.Figure()
    for d_num in target_nums:
        d_info = drivers_map.get(d_num, {})
        code = d_info.get("name_acronym", str(d_num))
        col_hex = d_info.get("team_colour")
        color = f"#{col_hex}" if col_hex else theme["accent"]
        fig.add_trace(
            go.Box(
                y=by_driver[d_num],
                name=code,
                marker=dict(color=color, size=4, opacity=0.7),
                line=dict(color=color, width=2),
                boxmean=True,
                hovertemplate=f"<b>{code}</b><br>Lap Time: <b>%{{y:.2f}}s</b><extra></extra>",
            )
        )

    _apply_plotly_theme(fig, theme, f"Clean Race Pace Distribution (Top {len(target_nums)} Finishers)")
    fig.update_layout(
        xaxis_title="Driver (Finishing Order)",
        yaxis_title="Lap Time (s)",
        height=410,
        showlegend=False,
        margin=dict(l=58, r=24, t=66, b=46),
        meta={"skipAnim": True},
    )
    return fig

def make_driver_radar_chart(drivers_stats: list[dict], theme: dict) -> go.Figure:
    """
    Creates a normalized Radar (Spider) chart comparing 2+ drivers across key metrics.
    drivers_stats item example:
    {
        "name": "Max Verstappen",
        "color": "#3671C6",
        "win_pct": 65.0,
        "podium_pct": 85.0,
        "points_per_race": 19.8,
        "finish_pct": 95.0,
        "top5_pct": 90.0,
    }
    """
    categories = [
        "Win Rate (%)",
        "Podium Rate (%)",
        "Avg Points / Race",
        "Finish Rate (%)",
        "Top 5 Rate (%)",
    ]

    # Avg Points/Race değerini 0-100 ölçeğine oturtmak için (maks 26 puan baz alındı)
    fig = go.Figure()
    for d in drivers_stats:
        ppr = float(d.get("points_per_race", 0) or 0)
        pts_norm = min((ppr / 26.0) * 100.0, 100.0)
        values = [
            float(d.get("win_pct", 0) or 0),
            float(d.get("podium_pct", 0) or 0),
            pts_norm,
            float(d.get("finish_pct", 0) or 0),
            float(d.get("top5_pct", 0) or 0),
        ]
        display_labels = [
            f"{values[0]:.1f}%",
            f"{values[1]:.1f}%",
            f"{ppr:.2f} pts/race",
            f"{values[3]:.1f}%",
            f"{values[4]:.1f}%",
        ]
        # Grafiğin kapanması için ilk değeri sona tekrar ekle
        values_closed = values + [values[0]]
        cats_closed = categories + [categories[0]]
        labels_closed = display_labels + [display_labels[0]]

        fig.add_trace(
            go.Scatterpolar(
                r=values_closed,
                theta=cats_closed,
                customdata=labels_closed,
                fill="toself",
                opacity=0.62,
                name=d["name"],
                line=dict(
                    color=d.get("color", theme["accent"]),
                    width=2.6,
                    dash=d.get("dash", "solid"),
                ),
                hovertemplate="%{theta}: <b>%{customdata}</b><extra>" + d["name"] + "</extra>",
            )
        )

    fig.update_layout(
        polar=dict(
            bgcolor=theme["card_bg"],
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[25, 50, 75, 100],
                ticktext=["25", "50", "75", "100"],
                showticklabels=True,
                tickfont=dict(color=theme["muted"], size=10),
                gridcolor=theme["border"],
                linecolor=theme["border"],
            ),
            angularaxis=dict(
                gridcolor=theme["border"],
                linecolor=theme["border"],
                tickfont=dict(color=theme["text"], size=12),
            ),
        ),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=-0.16,
            xanchor="center",
            x=0.5,
            font=dict(color=theme["text"], size=12),
        ),
        height=440,
        margin=dict(l=60, r=60, t=35, b=68),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["bg"],
        font=dict(color=theme["text"], family="Inter, -apple-system, BlinkMacSystemFont, sans-serif"),
    )
    return fig

def build_speed_delta_plotly(traces: list[dict], theme: dict) -> go.Figure:
    """
    2 pilotun hız telemetrisini 0-100% tur ilerlemesine hizalayıp
    hız farkını (Pilot 1 - Pilot 2, km/h) çizer.
    """
    if len(traces) < 2:
        return go.Figure()

    t1, t2 = traces[0], traces[1]
    s1 = [p.get("speed", 0) for p in t1["data"] if p.get("speed") is not None]
    s2 = [p.get("speed", 0) for p in t2["data"] if p.get("speed") is not None]

    if len(s1) < 5 or len(s2) < 5:
        return go.Figure()

    # İki diziyi 200 ortak noktaya (%0 -> %100 tur ilerlemesi) hizala
    n_pts = 200
    def resample(arr):
        m = len(arr)
        out = []
        for i in range(n_pts):
            pos = i * (m - 1) / (n_pts - 1)
            lo = int(pos)
            hi = min(lo + 1, m - 1)
            frac = pos - lo
            out.append(arr[lo] * (1 - frac) + arr[hi] * frac)
        return out

    x_pct = [i * 100.0 / (n_pts - 1) for i in range(n_pts)]
    r1 = resample(s1)
    r2 = resample(s2)
    delta = [a - b for a, b in zip(r1, r2)]

    c1 = t1.get("color") or theme["accent"]
    c2 = t2.get("color") or "#3671C6"

    fig = go.Figure()
    # Sıfır çizgisi
    fig.add_hline(y=0, line_dash="dash", line_color=theme["muted"], line_width=1)

    # Pilot 1'in daha hızlı olduğu bölgeler (> 0)
    fig.add_trace(
        go.Scatter(
            x=x_pct,
            y=[d if d >= 0 else 0 for d in delta],
            mode="lines",
            line=dict(color=c1, width=0),
            fill="tozeroy",
            name=f"{t1['label']} faster",
            hoverinfo="skip",
        )
    )
    # Pilot 2'nin daha hızlı olduğu bölgeler (< 0)
    fig.add_trace(
        go.Scatter(
            x=x_pct,
            y=[d if d <= 0 else 0 for d in delta],
            mode="lines",
            line=dict(color=c2, width=0),
            fill="tozeroy",
            name=f"{t2['label']} faster",
            hoverinfo="skip",
        )
    )
    # Ana fark çizgisi (hover için)
    fig.add_trace(
        go.Scatter(
            x=x_pct,
            y=delta,
            mode="lines",
            line=dict(color=theme["text"], width=1.8),
            showlegend=False,
            hovertemplate="Lap Progress: <b>%{x:.1f}%</b><br>Speed Delta ("
            + f"{t1['label']} - {t2['label']}): <b>%{{y:+.1f}} km/h</b><extra></extra>",
        )
    )

    fig.update_layout(
        title=dict(
            text=f"Speed Delta: {t1['label']} vs {t2['label']} (km/h)",
            x=0.01,
            xanchor="left",
            font=dict(color=theme["text"], size=16),
        ),
        height=280,
        margin=dict(l=52, r=20, t=72, b=36),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["card_bg"],
        font=dict(color=theme["text"], family="Inter, -apple-system, BlinkMacSystemFont, sans-serif"),
        xaxis=dict(
            title=dict(text="Lap Progress (%)", font=dict(color=theme["text"])),
            tickfont=dict(color=theme["text"]),
            gridcolor=theme["border"],
        ),
        yaxis=dict(
            title=dict(text="Δ Speed (km/h)", font=dict(color=theme["text"])),
            tickfont=dict(color=theme["text"]),
            gridcolor=theme["border"],
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(color=theme["text"]),
        ),
    )
    return fig

def build_track_dominance_plotly(trace_xy: list[dict], traces: list[dict], theme: dict) -> go.Figure:
    """
    Pisti mini-sektörlere bölerek hangi bölgede hangi sürücünün daha hızlı olduğunu
    sürücü rengiyle çizer; hover'da hız, kümülatif süre ve zaman farkını gösterir.
    """
    if len(traces) < 2 or len(trace_xy) < 10:
        return go.Figure()

    t1, t2 = traces[0], traces[1]
    s1 = [p.get("speed", 0) for p in t1["data"] if p.get("speed") is not None]
    s2 = [p.get("speed", 0) for p in t2["data"] if p.get("speed") is not None]
    xs_raw = [p["x"] for p in trace_xy if p.get("x") is not None and p.get("y") is not None]
    ys_raw = [p["y"] for p in trace_xy if p.get("x") is not None and p.get("y") is not None]

    if len(s1) < 10 or len(s2) < 10 or len(xs_raw) < 10:
        return go.Figure()

    n_pts = 240
    def resample(arr):
        m = len(arr)
        out = []
        for i in range(n_pts):
            pos = i * (m - 1) / (n_pts - 1)
            lo = int(pos)
            hi = min(lo + 1, m - 1)
            frac = pos - lo
            out.append(arr[lo] * (1 - frac) + arr[hi] * frac)
        return out

    x = resample(xs_raw)
    y = resample(ys_raw)
    v1 = resample(s1)
    v2 = resample(s2)

    # Hızla ters orantılı ağırlıklandırma ile kümülatif süre hesabı (toplamı gerçek tur süresine eşit)
    dur1 = float(t1.get("lap_duration") or 90.0)
    dur2 = float(t2.get("lap_duration") or 90.0)
    w1 = [1.0 / max(v, 30.0) for v in v1]
    w2 = [1.0 / max(v, 30.0) for v in v2]
    sw1, sw2 = sum(w1), sum(w2)

    cum1, cum2 = [], []
    acc1 = acc2 = 0.0
    for a, b in zip(w1, w2):
        acc1 += (a / sw1) * dur1
        acc2 += (b / sw2) * dur2
        cum1.append(acc1)
        cum2.append(acc2)

    def fmt_t(sec: float) -> str:
        m = int(sec // 60)
        s = sec % 60
        return f"{m}:{s:06.3f}" if m > 0 else f"{s:.3f}s"

    c1 = t1.get("color") or theme["accent"]
    c2 = t2.get("color") or "#3671C6"

    fig = go.Figure()
    n_sectors = 24
    step = n_pts // n_sectors
    shown1 = shown2 = False

    for sec_idx in range(n_sectors):
        i0 = sec_idx * step
        i1 = n_pts - 1 if sec_idx == n_sectors - 1 else (sec_idx + 1) * step
        avg1 = sum(v1[i0:i1 + 1]) / (i1 - i0 + 1)
        avg2 = sum(v2[i0:i1 + 1]) / (i1 - i0 + 1)

        p1_faster = avg1 >= avg2
        seg_color = c1 if p1_faster else c2
        seg_name = f"{t1['label']} faster" if p1_faster else f"{t2['label']} faster"
        show_leg = (not shown1) if p1_faster else (not shown2)
        if p1_faster:
            shown1 = True
        else:
            shown2 = True

        hover_texts = []
        for k in range(i0, i1 + 1):
            dt = cum1[k] - cum2[k]
            leader = t1["label"] if dt <= 0 else t2["label"]
            hover_texts.append(
                f"<b>Sector {sec_idx + 1}/{n_sectors}</b> ({k * 100 / (n_pts - 1):.0f}%)<br>"
                f"{t1['label']}: <b>{v1[k]:.0f} km/h</b> · {fmt_t(cum1[k])}<br>"
                f"{t2['label']}: <b>{v2[k]:.0f} km/h</b> · {fmt_t(cum2[k])}<br>"
                f"Time Delta ({t1['label']} - {t2['label']}): <b>{dt:+.3f}s</b> ({leader} ahead)"
            )

        fig.add_trace(
            go.Scatter(
                x=x[i0:i1 + 1],
                y=y[i0:i1 + 1],
                mode="lines",
                name=seg_name,
                showlegend=show_leg,
                line=dict(color=seg_color, width=9),
                text=hover_texts,
                hovertemplate="%{text}<extra></extra>",
            )
        )

    lap1_lbl = f"L{t1.get('lap_number', '?')} ({fmt_t(dur1)})"
    lap2_lbl = f"L{t2.get('lap_number', '?')} ({fmt_t(dur2)})"

    fig.update_yaxes(scaleanchor="x", scaleratio=1, visible=False)
    fig.update_xaxes(visible=False)
    fig.update_layout(
        title=dict(
            text=f"Track Dominance: {t1['label']} {lap1_lbl} vs {t2['label']} {lap2_lbl}",
            x=0.01,
            xanchor="left",
            font=dict(color=theme["text"], size=16),
        ),
        height=370,
        margin=dict(l=12, r=12, t=66, b=12),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["bg"],
        font=dict(color=theme["text"], family="Inter, -apple-system, BlinkMacSystemFont, sans-serif"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            font=dict(color=theme["text"]),
        ),
    )
    return fig


def build_feature_importance_plotly(importances: dict[str, float], theme: dict) -> go.Figure:
    """Horizontal bar chart of XGBoost Ranker normalized feature importances (%)."""
    if not importances:
        return go.Figure()

    items = sorted(importances.items(), key=lambda kv: kv[1])
    labels = [k for k, _ in items]
    values = [v for _, v in items]
    max_val = max(values) if values else 10.0

    # Highlight the strongest feature in theme accent, others in subtle tinted accent
    n = len(values)
    bar_colors = []
    for i in range(n):
        ratio = (i + 1) / max(n, 1)
        if i == n - 1:
            bar_colors.append(theme["accent"])
        else:
            alpha = round(0.32 + 0.48 * ratio, 2)
            if theme["accent"].upper() == "#00D2BE":
                bar_colors.append(f"rgba(0, 210, 190, {alpha})")
            else:
                bar_colors.append(f"rgba(225, 6, 0, {alpha})")

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(color=bar_colors, line=dict(color=theme["bg"], width=0.5)),
            text=[f" {v:.1f}%" for v in values],
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color=theme["text"], size=12),
            hovertemplate="<b>%{y}</b><br>Importance: <b>%{x:.1f}%</b><extra></extra>",
        )
    )
    _apply_plotly_theme(fig, theme, "XGBoost Feature Importance (%)")
    fig.update_layout(
        xaxis_title="Relative Importance (%)",
        yaxis_title="",
        xaxis=dict(range=[0, max(max_val * 1.24, 15)]),
        height=350,
        margin=dict(l=185, r=42, t=64, b=42),
        showlegend=False,
    )
    return fig


def build_backtest_scatter_plotly(rows: list[dict], race_title: str, theme: dict) -> go.Figure:
    """Predicted vs Actual finishing position scatter plot with a y=x perfect-fit line."""
    if not rows:
        return go.Figure()

    max_p = max(
        max((r.get("predicted_position", 20) for r in rows), default=20),
        max((r.get("finishing_position", 20) for r in rows), default=20),
    )

    fig = go.Figure()
    # Perfect prediction reference line (y = x)
    fig.add_trace(
        go.Scatter(
            x=[1, max_p],
            y=[1, max_p],
            mode="lines",
            name="Perfect Prediction (y = x)",
            line=dict(color=theme["muted"], width=1.6, dash="dash"),
            hoverinfo="skip",
        )
    )

    colors = [
        r.get("team_color") or TEAM_COLORS.get(r.get("team_name", ""), theme["accent"])
        for r in rows
    ]
    custom = [
        [
            r.get("driver_name", r.get("driver_code", "")),
            r.get("team_name", ""),
            r.get("grid_position", "-"),
            int(r.get("predicted_position", 0)) - int(r.get("finishing_position", 0)),
        ]
        for r in rows
    ]

    fig.add_trace(
        go.Scatter(
            x=[r["predicted_position"] for r in rows],
            y=[r["finishing_position"] for r in rows],
            mode="markers+text",
            name="Drivers",
            text=[r["driver_code"] for r in rows],
            textposition="top center",
            textfont=dict(color=theme["text"], size=10),
            marker=dict(
                size=11,
                color=colors,
                line=dict(color=theme["bg"], width=1.5),
            ),
            customdata=custom,
            hovertemplate=(
                "<b>%{customdata[0]}</b> (%{customdata[1]})<br>"
                "Grid: P%{customdata[2]}<br>"
                "Predicted: <b>P%{x}</b> · Actual: <b>P%{y}</b><extra></extra>"
            ),
        )
    )

    _apply_plotly_theme(fig, theme, f"Predicted vs. Actual Finishing Order — {race_title}")
    fig.update_layout(
        xaxis_title="Predicted Position",
        yaxis_title="Actual Finishing Position",
        height=440,
        margin=dict(l=54, r=24, t=78, b=46),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        meta={"skipAnim": True},
    )
    fig.update_xaxes(range=[0.2, max_p + 1.0], dtick=2, autorange=False)
    fig.update_yaxes(range=[0.2, max_p + 1.1], dtick=2, autorange=False)
    return fig

def build_track_replay_plotly(
    d1: dict,
    theme: dict,
    d2: dict | None = None,
    show_heatmap: bool = True,
    speed_mult: float = 1.0,
) -> go.Figure:
    """
    Kusursuz kesintisiz Hız Isı Haritası, sıfır zıplamalı (float interpolasyonlu)
    akıcı animasyon, canlı Hız/Vites/DRS HUD'u ve Hayalet Araç.
    """
    n_pts = 360
    n_frames = 240

    def resample(arr, n):
        m = len(arr)
        if m == 0:
            return [0.0] * n
        if m == 1:
            return [float(arr[0])] * n
        out = []
        for i in range(n):
            pos = i * (m - 1) / (n - 1)
            lo = int(pos)
            hi = min(lo + 1, m - 1)
            frac = pos - lo
            out.append(arr[lo] * (1.0 - frac) + arr[hi] * frac)
        return out

    def resample_nearest(arr, n):
        m = len(arr)
        if m == 0:
            return [0] * n
        return [arr[min(int(round(i * (m - 1) / (n - 1))), m - 1)] for i in range(n)]

    def interp_at(arr, frac_0_to_1):
        pos = max(0.0, min(1.0, frac_0_to_1)) * (len(arr) - 1)
        lo = int(pos)
        hi = min(lo + 1, len(arr) - 1)
        f = pos - lo
        return arr[lo] * (1.0 - f) + arr[hi] * f

    def speed_to_rgb(v, vmin, vmax):
        t = max(0.0, min(1.0, (v - vmin) / max(vmax - vmin, 1.0)))
        if t < 0.5:
            u = t * 2.0
            r = int(232 + (255 - 232) * u)
            g = int(30 + (201 - 30) * u)
            b = int(32 + (6 - 32) * u)
        else:
            u = (t - 0.5) * 2.0
            r = int(255 + (0 - 255) * u)
            g = int(201 + (210 - 201) * u)
            b = int(6 + (106 - 6) * u)
        return f"rgb({r},{g},{b})"

    def prep_driver(d):
        tx = [p["x"] for p in d["trace"] if p.get("x") is not None and p.get("y") is not None]
        ty = [p["y"] for p in d["trace"] if p.get("x") is not None and p.get("y") is not None]
        tel = d.get("telemetry") or []
        sp = [p.get("speed", 0) or 0 for p in tel]
        gr = [p.get("n_gear", 0) or 0 for p in tel]
        drs = [p.get("drs", 0) or 0 for p in tel]
        thr = [p.get("throttle", 0) or 0 for p in tel]
        brk = [p.get("brake", 0) or 0 for p in tel]
        return {
            "x": resample(tx, n_pts),
            "y": resample(ty, n_pts),
            "speed": resample(sp, n_pts) if sp else [0.0] * n_pts,
            "gear": [int(g) for g in resample_nearest(gr, n_pts)] if gr else [0] * n_pts,
            "drs": [1 if v >= 10 else 0 for v in resample_nearest(drs, n_pts)] if drs else [0] * n_pts,
            "throttle": [int(round(t)) for t in resample_nearest(thr, n_pts)] if thr else [0] * n_pts,
            "brake": [1 if b > 0 else 0 for b in resample_nearest(brk, n_pts)] if brk else [0] * n_pts,
            "dur": float(d.get("duration") or 90.0),
            "label": d["label"],
            "color": d.get("color") or theme["accent"],
        }

    p1 = prep_driver(d1)
    p2 = prep_driver(d2) if d2 else None
    max_dur = max(p1["dur"], p2["dur"]) if p2 else p1["dur"]

    # Döngüyü kapat (son noktayı başa bağla ki S/F'te boşluk kalmasın)
    x_closed = p1["x"] + [p1["x"][0]]
    y_closed = p1["y"] + [p1["y"][0]]
    sp_closed = p1["speed"] + [p1["speed"][0]]
    n_closed = len(x_closed)

    data_traces = []

    # Alt taban pisti (viraj ek yerlerinde sıfır boşluk garantisi)
    data_traces.append(
        go.Scatter(
            x=x_closed,
            y=y_closed,
            mode="lines",
            line=dict(color=theme["border"], width=11),
            hoverinfo="skip",
            showlegend=False,
        )
    )

    if show_heatmap and any(p1["speed"]):
        vmin = 60.0
        vmax = float(max(max(p1["speed"]), 300))
        n_seg = 90
        step = n_closed // n_seg
        for s_idx in range(n_seg):
            i0 = s_idx * step
            # +2 bindirme (overlap) ile ek yerlerindeki tüm çatlakları kapat
            i1 = n_closed - 1 if s_idx == n_seg - 1 else min((s_idx + 1) * step + 1, n_closed - 1)
            avg_sp = sum(sp_closed[i0:i1 + 1]) / (i1 - i0 + 1)
            seg_col = speed_to_rgb(avg_sp, vmin, vmax)
            data_traces.append(
                go.Scatter(
                    x=x_closed[i0:i1 + 1],
                    y=y_closed[i0:i1 + 1],
                    mode="lines",
                    line=dict(color=seg_col, width=10),
                    hovertemplate=f"Speed: <b>{avg_sp:.0f} km/h</b><extra></extra>",
                    showlegend=False,
                )
            )
        data_traces.append(
            go.Scatter(
                x=[p1["x"][0], p1["x"][0]],
                y=[p1["y"][0], p1["y"][0]],
                mode="markers",
                marker=dict(
                    size=0.1,
                    opacity=0,
                    color=[vmin, vmax],
                    colorscale=[[0.0, "rgb(232,30,32)"], [0.5, "rgb(255,201,6)"], [1.0, "rgb(0,210,106)"]],
                    showscale=True,
                    colorbar=dict(
                        title=dict(text="km/h", font=dict(color=theme["text"])),
                        tickfont=dict(color=theme["text"]),
                        thickness=12,
                        len=0.55,
                    ),
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    # Start / Finish işareti
    data_traces.append(
        go.Scatter(
            x=[p1["x"][0]],
            y=[p1["y"][0]],
            mode="markers+text",
            marker=dict(size=11, color=theme["text"], symbol="square"),
            text=["S/F"],
            textposition="top center",
            textfont=dict(color=theme["text"], size=11),
            hoverinfo="skip",
            showlegend=False,
        )
    )

    min_x, max_x = min(p1["x"]), max(p1["x"])
    min_y, max_y = min(p1["y"]), max(p1["y"])
    hud_x = min_x
    hud_y = max_y + (max_y - min_y) * 0.14

    has_drs = any(p1["drs"]) or (p2 is not None and any(p2["drs"]))

    def fmt_extra(p, idx):
        if has_drs:
            return "🟢 DRS" if p["drs"][idx] else "⚪ DRS"
        if p["brake"][idx]:
            return "🔴 BRK"
        return f"🟢 THR {p['throttle'][idx]:3d}%"

    def hud_text(t_sec, f1, f2=None):
        i1 = min(int(round(f1 * (n_pts - 1))), n_pts - 1)
        prefix = f"TIME {t_sec:05.2f}s ({speed_mult:g}x) "
        pad = "&nbsp;" * len(prefix)
        sp1 = f"{p1['speed'][i1]:3.0f}".replace(" ", "&nbsp;")
        txt = f"{prefix}| {p1['label']}: {sp1} km/h · G{p1['gear'][i1]} · {fmt_extra(p1, i1)}"
        if p2 is not None and f2 is not None:
            i2 = min(int(round(f2 * (n_pts - 1))), n_pts - 1)
            sp2 = f"{p2['speed'][i2]:3.0f}".replace(" ", "&nbsp;")
            txt += f"<br>{pad}| {p2['label']}: {sp2} km/h · G{p2['gear'][i2]} · {fmt_extra(p2, i2)}"
        return txt

    animated_indices = [len(data_traces)]
    data_traces.append(
        go.Scatter(
            x=[hud_x],
            y=[hud_y],
            mode="text",
            text=[hud_text(0.0, 0.0, 0.0 if p2 else None)],
            textposition="middle right",
            textfont=dict(color=theme["text"], size=13, family="monospace"),
            hoverinfo="skip",
            showlegend=False,
        )
    )

    animated_indices.append(len(data_traces))
    data_traces.append(
        go.Scatter(
            x=[p1["x"][0]],
            y=[p1["y"][0]],
            mode="markers+text",
            name=p1["label"],
            text=[p1["label"]],
            textposition="top center",
            textfont=dict(color=theme["text"], size=11),
            marker=dict(size=16, color=p1["color"], line=dict(color="white", width=2)),
        )
    )

    if p2:
        animated_indices.append(len(data_traces))
        data_traces.append(
            go.Scatter(
                x=[p2["x"][0]],
                y=[p2["y"][0]],
                mode="markers+text",
                name=f"{p2['label']} (Ghost)",
                text=[p2["label"]],
                textposition="bottom center",
                textfont=dict(color=theme["text"], size=11),
                marker=dict(size=15, color=p2["color"], opacity=0.85, line=dict(color="white", width=2)),
            )
        )

    frame_ms = max(16, int((max_dur * 1000.0) / (n_frames - 1) / max(speed_mult, 0.25)))

    frames = []
    for k in range(n_frames):
        t_sec = k * max_dur / (n_frames - 1)
        f1 = min(1.0, t_sec / p1["dur"])
        f2 = min(1.0, t_sec / p2["dur"]) if p2 else None

        frame_data = [
            go.Scatter(x=[hud_x], y=[hud_y], text=[hud_text(t_sec, f1, f2)]),
            go.Scatter(
                x=[interp_at(x_closed, f1)],
                y=[interp_at(y_closed, f1)],
                text=[p1["label"]],
            ),
        ]
        if p2 and f2 is not None:
            x2_c = p2["x"] + [p2["x"][0]]
            y2_c = p2["y"] + [p2["y"][0]]
            frame_data.append(
                go.Scatter(
                    x=[interp_at(x2_c, f2)],
                    y=[interp_at(y2_c, f2)],
                    text=[p2["label"]],
                )
            )

        frames.append(go.Frame(data=frame_data, traces=animated_indices, name=str(k)))

    fig = go.Figure(data=data_traces, frames=frames)
    fig.update_yaxes(scaleanchor="x", scaleratio=1, visible=False)
    fig.update_xaxes(visible=False)
    fig.update_layout(
        height=640,
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["bg"],
        font=dict(color=theme["text"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(color=theme["text"])),
        margin=dict(l=15, r=15, t=40, b=75),
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "showactive": False,
                "x": 0.01,
                "y": -0.05,
                "xanchor": "left",
                "yanchor": "top",
                "pad": {"r": 10, "t": 8},
                "bgcolor": theme["card_bg"],
                "bordercolor": theme["border"],
                "font": {"color": theme["text"], "size": 13},
                "buttons": [
                    {
                        "label": "▶  Play",
                        "method": "animate",
                        "args": [
                            None,
                            {
                                "frame": {"duration": frame_ms, "redraw": False},
                                "transition": {"duration": frame_ms, "easing": "linear"},
                                "fromcurrent": True,
                            },
                        ],
                    },
                    {
                        "label": "⏸  Pause",
                        "method": "animate",
                        "args": [[None], {"frame": {"duration": 0, "redraw": False}, "mode": "immediate"}],
                    },
                ],
            }
        ],
    )
    return fig

def build_track_replay_html(
    d1: dict,
    theme: dict,
    d2: dict | None = None,
    show_heatmap: bool = True,
    speed_mult: float = 1.0,
) -> str:
    """
    60 FPS HTML5 Canvas + Modern Eğimli/Kavisli Gaz & Fren Tüplü Pist Animasyonu.
    Tüm yıllar (2023-2026) ve Hayalet Araç (Ghost Car) ile tam uyumludur.
    """
    import json

    n_pts = 360

    def resample(arr, n):
        m = len(arr)
        if m == 0:
            return [0.0] * n
        if m == 1:
            return [float(arr[0])] * n
        out = []
        for i in range(n):
            pos = i * (m - 1) / (n - 1)
            lo = int(pos)
            hi = min(lo + 1, m - 1)
            frac = pos - lo
            out.append(round(arr[lo] * (1.0 - frac) + arr[hi] * frac, 2))
        return out

    def resample_nearest(arr, n):
        m = len(arr)
        if m == 0:
            return [0] * n
        return [int(arr[min(int(round(i * (m - 1) / (n - 1))), m - 1)]) for i in range(n)]

    def prep_driver(d):
        tx = [p["x"] for p in d["trace"] if p.get("x") is not None and p.get("y") is not None]
        ty = [p["y"] for p in d["trace"] if p.get("x") is not None and p.get("y") is not None]
        tel = d.get("telemetry") or []
        sp = [p.get("speed", 0) or 0 for p in tel]
        gr = [p.get("n_gear", 0) or 0 for p in tel]
        drs = [p.get("drs", 0) or 0 for p in tel]
        thr = [p.get("throttle", 0) or 0 for p in tel]
        brk_raw = [p.get("brake", 0) or 0 for p in tel]
        # OpenF1'de brake bazen 0-100, bazen 0/1 veya 0/100 gelir; 0-100 ölçeğine normalize et
        max_b = max(brk_raw) if brk_raw else 0
        if 0 < max_b <= 1:
            brk = [b * 100.0 for b in brk_raw]
        else:
            brk = [float(b) for b in brk_raw]

        return {
            "x": resample(tx, n_pts),
            "y": resample(ty, n_pts),
            "speed": resample(sp, n_pts) if sp else [0.0] * n_pts,
            "gear": resample_nearest(gr, n_pts) if gr else [0] * n_pts,
            "drs": [1 if v >= 10 else 0 for v in resample_nearest(drs, n_pts)] if drs else [0] * n_pts,
            "throttle": resample(thr, n_pts) if thr else [0.0] * n_pts,
            "brake": resample(brk, n_pts) if brk else [0.0] * n_pts,
            "dur": float(d.get("duration") or 90.0),
            "label": d["label"],
            "color": d.get("color") or theme["accent"],
        }

    p1 = prep_driver(d1)
    p2 = prep_driver(d2) if d2 else None
    has_drs = any(p1["drs"]) or (p2 is not None and any(p2["drs"]))

    payload = {
        "p1": p1,
        "p2": p2,
        "showHeatmap": bool(show_heatmap),
        "speedMult": float(speed_mult),
        "hasDrs": bool(has_drs),
        "theme": {
            "bg": theme["bg"],
            "cardBg": theme["card_bg"],
            "text": theme["text"],
            "border": theme["border"],
            "accent": theme["accent"],
        },
    }
    data_json = json.dumps(payload)

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: {theme["bg"]};
    color: {theme["text"]};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace;
    overflow: hidden;
    user-select: none;
  }}
  .wrap {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px;
    height: 485px;
  }}
  .hud-grid {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 12px;
    align-items: stretch;
  }}
  .driver-card {{
    flex: 0 1 340px;
    max-width: 340px;
    width: 100%;
    background: {theme["card_bg"]};
    border: 1px solid {theme["border"]};
    border-radius: 12px;
    padding: 8px 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .card-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    font-weight: 700;
  }}
  .driver-tag {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .dot {{
    width: 11px;
    height: 11px;
    border-radius: 50%;
    border: 2px solid #fff;
    display: inline-block;
  }}
  .stats-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 13px;
  }}
  .gear-badge {{
    background: {theme["row_alt"]};
    border: 1px solid {theme["border"]};
    padding: 2px 7px;
    border-radius: 6px;
    font-weight: 700;
  }}
  .drs-badge {{
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.5px;
    background: {theme["row_alt"]};
    color: {theme["muted"]};
    border: 1px solid {theme["border"]};
    transition: background 0.12s, color 0.12s, box-shadow 0.12s;
  }}
  .drs-badge.on {{
    background: #00d26a;
    color: #061b0e;
    border-color: #00ff84;
    box-shadow: 0 0 10px rgba(0,210,106,0.7);
  }}
  .tubes {{
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .tube-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .tube-lbl {{
    width: 34px;
    font-size: 11px;
    font-weight: 800;
    opacity: 0.85;
    letter-spacing: 0.5px;
  }}
  /* Kavisli ve eğimli modern tüp çerçevesi */
  .tube-shell {{
    flex: 1;
    height: 14px;
    background: rgba(0, 0, 0, 0.45);
    border: 1.5px solid rgba(255, 255, 255, 0.16);
    border-radius: 999px;
    transform: skewX(-18deg);
    overflow: hidden;
    position: relative;
    box-shadow: inset 0 2px 5px rgba(0,0,0,0.65);
  }}
  .tube-fill {{
    height: 100%;
    width: 0%;
    border-radius: 999px;
    will-change: width;
  }}
  .tube-fill.thr {{
    background: linear-gradient(90deg, #00a84f 0%, #00e676 60%, #a6ff00 100%);
    box-shadow: 0 0 12px rgba(0, 230, 118, 0.75);
  }}
  .tube-fill.brk {{
    background: linear-gradient(90deg, #b71c1c 0%, #ff1744 65%, #ff6e40 100%);
    box-shadow: 0 0 12px rgba(255, 23, 68, 0.75);
  }}
  .tube-pct {{
    width: 38px;
    text-align: right;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 700;
  }}
  .canvas-box {{
    flex: 1;
    position: relative;
    min-height: 0;
  }}
  canvas {{
    width: 100%;
    height: 100%;
    display: block;
  }}
  .controls {{
    display: flex;
    align-items: center;
    gap: 10px;
    background: {theme["card_bg"]};
    border: 1px solid {theme["border"]};
    border-radius: 10px;
    padding: 8px 12px;
  }}
  .btn {{
    background: {theme["accent"]};
    color: #fff;
    border: none;
    border-radius: 7px;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    min-width: 82px;
  }}
  .btn.secondary {{
    background: {theme["row_alt"]};
    color: {theme["text"]};
    border: 1px solid {theme["border"]};
    min-width: auto;
  }}
  .btn:hover {{ opacity: 0.9; }}
  .time-lbl {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 13px;
    font-weight: 700;
    min-width: 112px;
  }}
  input[type="range"] {{
    flex: 1;
    accent-color: {theme["accent"]};
    cursor: pointer;
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hud-grid" id="hudGrid"></div>
  <div class="canvas-box">
    <canvas id="trackCanvas"></canvas>
  </div>
  <div class="controls">
    <button class="btn" id="playBtn">▶ Play</button>
    <button class="btn secondary" id="resetBtn">↺</button>
    <span class="time-lbl" id="timeLbl">00.00s (1x)</span>
    <input type="range" id="scrubber" min="0" max="1000" value="0" />
  </div>
</div>

<script>
const CFG = {data_json};
const p1 = CFG.p1;
const p2 = CFG.p2;
const maxDur = p2 ? Math.max(p1.dur, p2.dur) : p1.dur;
const speedMult = CFG.speedMult || 1.0;

// HUD kartlarını oluştur
const hudGrid = document.getElementById("hudGrid");
function createCard(id, drv, isGhost) {{
  const drsHtml = CFG.hasDrs ? `<span class="drs-badge" id="drs_${{id}}">DRS</span>` : "";
  const div = document.createElement("div");
  div.className = "driver-card";
  div.innerHTML = `
    <div class="card-top">
      <div class="driver-tag">
        <span class="dot" style="background:${{drv.color}}"></span>
        <span>${{drv.label}}${{isGhost ? " (Ghost)" : ""}}</span>
      </div>
      <div class="stats-row">
        <span id="spd_${{id}}">0 km/h</span>
        <span class="gear-badge" id="gear_${{id}}">G0</span>
        ${{drsHtml}}
      </div>
    </div>
    <div class="tubes">
      <div class="tube-row">
        <span class="tube-lbl">THR</span>
        <div class="tube-shell"><div class="tube-fill thr" id="thrBar_${{id}}"></div></div>
        <span class="tube-pct" id="thrPct_${{id}}">0%</span>
      </div>
      <div class="tube-row">
        <span class="tube-lbl">BRK</span>
        <div class="tube-shell"><div class="tube-fill brk" id="brkBar_${{id}}"></div></div>
        <span class="tube-pct" id="brkPct_${{id}}">0%</span>
      </div>
    </div>
  `;
  hudGrid.appendChild(div);
}}
createCard("1", p1, false);
if (p2) createCard("2", p2, true);

// Canvas & ölçekleme
const canvas = document.getElementById("trackCanvas");
const ctx = canvas.getContext("2d");
let W = 800, H = 450, dpr = window.devicePixelRatio || 1;
let offCanvas = document.createElement("canvas");
let offCtx = offCanvas.getContext("2d");

const allX = p2 ? p1.x.concat(p2.x) : p1.x;
const allY = p2 ? p1.y.concat(p2.y) : p1.y;
const minX = Math.min(...allX), maxX = Math.max(...allX);
const minY = Math.min(...allY), maxY = Math.max(...allY);
const spanX = Math.max(maxX - minX, 1), spanY = Math.max(maxY - minY, 1);

let scale = 1, padX = 0, padY = 0;
function toScreen(x, y) {{
  return [
    padX + (x - minX) * scale,
    H - (padY + (y - minY) * scale)
  ];
}}

function speedColor(v, vmin, vmax) {{
  const t = Math.max(0, Math.min(1, (v - vmin) / Math.max(vmax - vmin, 1)));
  let r, g, b;
  if (t < 0.5) {{
    const u = t * 2;
    r = Math.round(232 + (255 - 232) * u);
    g = Math.round(30 + (201 - 30) * u);
    b = Math.round(32 + (6 - 32) * u);
  }} else {{
    const u = (t - 0.5) * 2;
    r = Math.round(255 + (0 - 255) * u);
    g = Math.round(201 + (210 - 201) * u);
    b = Math.round(6 + (106 - 6) * u);
  }}
  return `rgb(${{r}},${{g}},${{b}})`;
}}

function renderStaticTrack() {{
  const rect = canvas.getBoundingClientRect();
  W = Math.max(rect.width, 300);
  H = Math.max(rect.height, 260);
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  offCanvas.width = W * dpr;
  offCanvas.height = H * dpr;
  offCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const margin = 36;
  scale = Math.min((W - margin * 2) / spanX, (H - margin * 2) / spanY);
  padX = (W - spanX * scale) / 2;
  padY = (H - spanY * scale) / 2;

  offCtx.clearRect(0, 0, W, H);
  offCtx.lineCap = "round";
  offCtx.lineJoin = "round";

  const n = p1.x.length;
  // Alt taban pisti
  offCtx.beginPath();
  for (let i = 0; i <= n; i++) {{
    const [sx, sy] = toScreen(p1.x[i % n], p1.y[i % n]);
    if (i === 0) offCtx.moveTo(sx, sy);
    else offCtx.lineTo(sx, sy);
  }}
  offCtx.strokeStyle = CFG.theme.border;
  offCtx.lineWidth = 12;
  offCtx.stroke();

  if (CFG.showHeatmap && p1.speed.some(v => v > 0)) {{
    const vmin = 60;
    const vmax = Math.max(300, ...p1.speed);
    for (let i = 0; i < n; i++) {{
      const [x0, y0] = toScreen(p1.x[i], p1.y[i]);
      const [x1, y1] = toScreen(p1.x[(i + 1) % n], p1.y[(i + 1) % n]);
      offCtx.beginPath();
      offCtx.moveTo(x0, y0);
      offCtx.lineTo(x1, y1);
      offCtx.strokeStyle = speedColor(p1.speed[i], vmin, vmax);
      offCtx.lineWidth = 9;
      offCtx.stroke();
    }}
  }}

  // Start / Finish işareti (araç etiketiyle çakışmaması için yana/aşağı hizalı)
  const [sfx, sfy] = toScreen(p1.x[0], p1.y[0]);
  offCtx.fillStyle = CFG.theme.text;
  offCtx.fillRect(sfx - 4, sfy - 4, 8, 8);
  offCtx.font = "bold 10px monospace";
  offCtx.textAlign = "left";
  offCtx.fillStyle = CFG.theme.text;
  offCtx.fillText("S/F", sfx + 10, sfy + 4);
}}

function interp(arr, frac) {{
  const n = arr.length;
  const pos = Math.max(0, Math.min(1, frac)) * (n - 1);
  const lo = Math.floor(pos);
  const hi = Math.min(lo + 1, n - 1);
  const f = pos - lo;
  return arr[lo] * (1 - f) + arr[hi] * f;
}}

function updateDriverUI(id, drv, frac) {{
  const spd = interp(drv.speed, frac);
  const thr = Math.max(0, Math.min(100, interp(drv.throttle, frac)));
  const brk = Math.max(0, Math.min(100, interp(drv.brake, frac)));
  const idx = Math.min(drv.gear.length - 1, Math.round(frac * (drv.gear.length - 1)));
  const gear = drv.gear[idx];

  document.getElementById(`spd_${{id}}`).textContent = `${{Math.round(spd)}} km/h`;
  document.getElementById(`gear_${{id}}`).textContent = `G${{gear}}`;
  document.getElementById(`thrBar_${{id}}`).style.width = `${{thr.toFixed(1)}}%`;
  document.getElementById(`thrPct_${{id}}`).textContent = `${{Math.round(thr)}}%`;
  document.getElementById(`brkBar_${{id}}`).style.width = `${{brk.toFixed(1)}}%`;
  document.getElementById(`brkPct_${{id}}`).textContent = `${{Math.round(brk)}}%`;

  if (CFG.hasDrs) {{
    const el = document.getElementById(`drs_${{id}}`);
    if (el) el.classList.toggle("on", drv.drs[idx] === 1);
  }}
}}

function drawCar(drv, frac, labelOffsetY) {{
  const x = interp(drv.x, frac);
  const y = interp(drv.y, frac);
  const [sx, sy] = toScreen(x, y);

  ctx.beginPath();
  ctx.arc(sx, sy, 8.5, 0, Math.PI * 2);
  ctx.fillStyle = drv.color;
  ctx.fill();
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = "#ffffff";
  ctx.stroke();

  ctx.font = "bold 11px monospace";
  ctx.fillStyle = CFG.theme.text;
  ctx.textAlign = "center";
  ctx.fillText(drv.label, sx, sy + labelOffsetY);
}}

// Animasyon döngüsü (60 FPS)
let playing = false;
let simTime = 0.0;
let lastTs = null;
const playBtn = document.getElementById("playBtn");
const resetBtn = document.getElementById("resetBtn");
const scrubber = document.getElementById("scrubber");
const timeLbl = document.getElementById("timeLbl");

function drawFrame() {{
  ctx.clearRect(0, 0, W, H);
  ctx.drawImage(offCanvas, 0, 0, W, H);

  const f1 = Math.min(1, simTime / p1.dur);
  updateDriverUI("1", p1, f1);
  drawCar(p1, f1, -13);

  if (p2) {{
    const f2 = Math.min(1, simTime / p2.dur);
    updateDriverUI("2", p2, f2);
    drawCar(p2, f2, 20);
  }}

  timeLbl.textContent = `${{simTime.toFixed(2).padStart(5, "0")}}s (${{speedMult}}x)`;
  scrubber.value = Math.round((simTime / maxDur) * 1000);
}}

function tick(ts) {{
  if (playing) {{
    if (lastTs !== null) {{
      const dt = (ts - lastTs) / 1000.0;
      simTime += dt * speedMult;
      if (simTime >= maxDur) {{
        simTime = maxDur;
        playing = false;
        playBtn.textContent = "▶ Play";
      }}
    }}
    lastTs = ts;
    drawFrame();
  }} else {{
    lastTs = null;
  }}
  requestAnimationFrame(tick);
}}

playBtn.addEventListener("click", () => {{
  if (simTime >= maxDur) simTime = 0;
  playing = !playing;
  playBtn.textContent = playing ? "⏸ Pause" : "▶ Play";
  lastTs = null;
}});

resetBtn.addEventListener("click", () => {{
  playing = false;
  simTime = 0;
  playBtn.textContent = "▶ Play";
  drawFrame();
}});

scrubber.addEventListener("input", () => {{
  simTime = (Number(scrubber.value) / 1000) * maxDur;
  drawFrame();
}});

window.addEventListener("resize", () => {{
  renderStaticTrack();
  drawFrame();
}});

renderStaticTrack();
drawFrame();
requestAnimationFrame(tick);
</script>
</body>
</html>
"""

def build_animated_plotly_html(
    fig: go.Figure,
    bg_color: str = "#0E1117",
    text_color: str = "#E6EDF3",
    duration_ms: int = 750,
    border_color: str = "",
) -> str:
    """
    Tüm Plotly grafiklerini (bar, line, radar) 60 FPS animasyonla açar:
    - Plotly 6+ binary (bdata) dizilerini düz listeye çevirir (Career Stats dahil tüm barlar çalışır).
    - Grafik gerçekten ekrana girdiğinde 1 kez oynar; aynı sekmede kaydırınca tekrarlamaz.
    - Sekme değiştirip geri dönünce sıfırlanır ve tekrar oynar.
    """
    import json

    def to_plain(obj):
        if hasattr(obj, "tolist"):
            return to_plain(obj.tolist())
        if isinstance(obj, dict):
            return {k: to_plain(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [to_plain(v) for v in obj]
        return obj

    fig_dict = to_plain(fig.to_plotly_json())

    # Plotly'nin bdata (binary) kodlamasını düz JSON dizilerine çevir
    for i, tr in enumerate(fig.data):
        for attr in ("x", "y", "r", "text", "customdata"):
            val = getattr(tr, attr, None)
            if val is not None:
                fig_dict["data"][i][attr] = to_plain(val)

    fig_json = json.dumps(fig_dict)
    height = fig.layout.height or 420
    frame_css = (
        f"border: 1px solid {border_color}; border-radius: 12px; overflow: hidden; box-sizing: border-box;"
        if border_color
        else ""
    )

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  html, body {{
    margin: 0;
    padding: 0;
    background: transparent;
    overflow: hidden;
  }}
  #chart {{
    width: 100%;
    height: {height}px;
    background: {bg_color};
    {frame_css}
  }}
</style>
</head>
<body>
<div id="chart"></div>
<script>
const figObj = {fig_json};
const targetData = figObj.data || [];
const layout = figObj.layout || {{}};
const textColor = {json.dumps(text_color)};

layout.autosize = true;
layout.paper_bgcolor = layout.paper_bgcolor || {json.dumps(bg_color)};
layout.plot_bgcolor = layout.plot_bgcolor || {json.dumps(bg_color)};
layout.font = Object.assign({{}}, layout.font || {{}}, {{ color: textColor }});

// Eksen başlık çakışmalarını ve Light/Dark tema renklerini düzelt
Object.keys(layout).forEach(k => {{
  if (k.startsWith("xaxis") || k.startsWith("yaxis")) {{
    const ax = layout[k];
    if (!ax) return;
    ax.automargin = true;
    ax.tickfont = Object.assign({{}}, ax.tickfont || {{}}, {{ color: textColor }});
    if (ax.title) {{
      if (typeof ax.title === "string") ax.title = {{ text: ax.title }};
      ax.title.standoff = 14;
      ax.title.font = Object.assign({{}}, ax.title.font || {{}}, {{ color: textColor }});
    }}
  }}
}});

// Pist haritaları, Tire Strategy (yatay bar) ve meta.skipAnim için animasyonu kapat
const isMapChart = Boolean(layout.yaxis && layout.yaxis.scaleanchor);
const isTireStrategy = targetData.some(tr => tr.type === "bar" && tr.orientation === "h");
const isExplicitSkip = Boolean(layout.meta && layout.meta.skipAnim);
const skipAnim = isMapChart || isTireStrategy || isExplicitSkip;

if (!isTireStrategy) {{
  layout.barcornerradius = 15;
}}

const isReversedY = Boolean(layout.yaxis && layout.yaxis.autorange === "reversed");
const hasBar = targetData.some(tr => tr.type === "bar");
const yTitleText = String((layout.yaxis && layout.yaxis.title && (layout.yaxis.title.text || layout.yaxis.title)) || "").toLowerCase();
const isSpeedTrace = !hasBar && yTitleText.includes("speed") && !yTitleText.includes("Δ") && !yTitleText.includes("delta");

let baseVal = 0;

if (!skipAnim) {{
  let minY = Infinity, maxY = -Infinity;
  targetData.forEach(tr => {{
    if (Array.isArray(tr.y)) {{
      tr.y.forEach(v => {{
        const num = typeof v === "number" ? v : (v !== null && v !== "" && !isNaN(Number(v)) ? Number(v) : NaN);
        if (isFinite(num)) {{
          if (num < minY) minY = num;
          if (num > maxY) maxY = num;
        }}
      }});
    }}
  }});

  if (maxY > -Infinity) {{
    layout.yaxis = layout.yaxis || {{}};
    const span = Math.max(maxY - minY, 1);
    const shouldZoomY = !hasBar && minY > 0 && (isSpeedTrace || minY > maxY * 0.25);
    if (isReversedY) {{
      baseVal = Math.max(maxY + 1, 20);
      layout.yaxis.autorange = false;
      layout.yaxis.range = [baseVal, 0.5];
    }} else if (shouldZoomY) {{
      baseVal = (minY + maxY) / 2;
      if (!layout.yaxis.range) {{
        const pad = Math.max(span * 0.14, isSpeedTrace ? 15 : 0.6);
        layout.yaxis.autorange = false;
        layout.yaxis.range = [Math.max(0, minY - pad), maxY + pad];
      }}
    }} else if (!layout.yaxis.range) {{
      baseVal = 0;
      const pad = Math.max(span, 10) * 0.12;
      const lo = minY < 0 ? minY - pad : 0;
      const hi = maxY > 0 ? maxY + pad : 0;
      layout.yaxis.autorange = false;
      layout.yaxis.range = [lo, hi];
    }}
  }}

  let maxR = -Infinity;
  targetData.forEach(tr => {{
    if (tr.type === "scatterpolar" && Array.isArray(tr.r)) {{
      tr.r.forEach(v => {{ if (typeof v === "number" && v > maxR) maxR = v; }});
    }}
  }});
  if (maxR > 0) {{
    layout.polar = layout.polar || {{}};
    layout.polar.radialaxis = layout.polar.radialaxis || {{}};
    if (!layout.polar.radialaxis.range) {{
      layout.polar.radialaxis.range = [0, maxR * 1.1];
    }}
  }}
}}

function interpVal(v, e) {{
  const num = typeof v === "number" ? v : (v !== null && v !== "" && !isNaN(Number(v)) ? Number(v) : NaN);
  if (!isFinite(num)) return v;
  return baseVal + (num - baseVal) * e;
}}

function makeFrameData(e) {{
  return targetData.map(tr => {{
    const copy = Object.assign({{}}, tr);
    if (skipAnim) return copy;
    if (tr.type === "bar" && Array.isArray(tr.y)) {{
      copy.y = tr.y.map(v => interpVal(v, e));
    }} else if (tr.type === "scatterpolar" && Array.isArray(tr.r)) {{
      copy.r = tr.r.map(v => (typeof v === "number" ? v * e : v));
    }} else if ((!tr.type || tr.type === "scatter") && Array.isArray(tr.y)) {{
      copy.y = tr.y.map(v => interpVal(v, e));
    }}
    return copy;
  }});
}}

const el = document.getElementById("chart");
let rafId = null;
let plotInitialized = false;
let plotReady = false;
let hasPlayed = false;

function easeOutCubic(t) {{
  return 1 - Math.pow(1 - t, 3);
}}

function applyProgress(e) {{
  const idxY = [], upY = [], idxR = [], upR = [];
  targetData.forEach((tr, i) => {{
    if (tr.type === "bar" && Array.isArray(tr.y)) {{
      idxY.push(i);
      upY.push(tr.y.map(v => interpVal(v, e)));
    }} else if (tr.type === "scatterpolar" && Array.isArray(tr.r)) {{
      idxR.push(i);
      upR.push(tr.r.map(v => (typeof v === "number" ? v * e : v)));
    }} else if ((!tr.type || tr.type === "scatter") && Array.isArray(tr.y)) {{
      idxY.push(i);
      upY.push(tr.y.map(v => interpVal(v, e)));
    }}
  }});
  if (idxY.length) Plotly.restyle(el, {{y: upY}}, idxY);
  if (idxR.length) Plotly.restyle(el, {{r: upR}}, idxR);
}}

function playAnimation() {{
  if (!plotReady || skipAnim || hasPlayed) return;
  hasPlayed = true;
  if (rafId) cancelAnimationFrame(rafId);
  const duration = {duration_ms};
  let startTs = null;

  function step(ts) {{
    if (!startTs) startTs = ts;
    const raw = Math.min(1, (ts - startTs) / duration);
    applyProgress(easeOutCubic(raw));
    if (raw < 1) rafId = requestAnimationFrame(step);
  }}

  rafId = requestAnimationFrame(step);
}}

function resetAnimation() {{
  if (!hasPlayed) return;
  hasPlayed = false;
  if (rafId) cancelAnimationFrame(rafId);
  if (plotReady && !skipAnim) applyProgress(0);
}}

function isFrameInViewport() {{
  try {{
    const fe = window.frameElement;
    if (fe && window.parent) {{
      const r = fe.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return false;
      const vh = window.parent.innerHeight || 800;
      return r.bottom > 50 && r.top < vh - 50;
    }}
  }} catch (e) {{}}
  return true;
}}

function initPlotIfVisible() {{
  if (plotInitialized || el.clientWidth < 50) return;
  plotInitialized = true;
  Plotly.newPlot(el, makeFrameData(skipAnim ? 1 : 0), layout, {{
    responsive: true,
    displayModeBar: "hover",
    displaylogo: false,
    modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"]
  }}).then(() => {{
    plotReady = true;
    if (isFrameInViewport()) {{
      playAnimation();
    }}
  }});
}}

function checkVisibility() {{
  // Önce iframe içi genişlikten sekme gizli mi kontrol et (gizli sekmede Plotly.newPlot çalıştırma!)
  if (el.clientWidth < 50) {{
    if (plotReady) resetAnimation();
    return;
  }}
  if (!plotInitialized) {{
    initPlotIfVisible();
    return;
  }}
  if (!plotReady) return;
  if (isFrameInViewport() && !hasPlayed) {{
    Plotly.Plots.resize(el);
    playAnimation();
  }}
}}

window.addEventListener("resize", () => {{
  if (plotReady && el.clientWidth >= 50) Plotly.Plots.resize(el);
}});

checkVisibility();
setInterval(checkVisibility, 200);
</script>
</body>
</html>
"""

def build_track_replay_3d_html(
    d1: dict,
    theme: dict,
    d2: dict | None = None,
    show_heatmap: bool = True,
    speed_mult: float = 1.0,
) -> str:
    """
    60 FPS Three.js (WebGL) 3D Pist Animasyonu:
    - Gerçek Z (yükseklik) verisiyle 3D TubeGeometry + Speed Heatmap
    - Orbit (360° fare kontrolü), Chase Cam (araç takibi) ve Top 3D kamera modları
    - Kompakt eğimli THR / BRK tüplü canlı HUD ve Ghost Car desteği
    """
    import json

    n_pts = 360

    def resample(arr, n):
        m = len(arr)
        if m == 0:
            return [0.0] * n
        if m == 1:
            return [float(arr[0])] * n
        out = []
        for i in range(n):
            pos = i * (m - 1) / (n - 1)
            lo = int(pos)
            hi = min(lo + 1, m - 1)
            frac = pos - lo
            out.append(round(arr[lo] * (1.0 - frac) + arr[hi] * frac, 2))
        return out

    def resample_nearest(arr, n):
        m = len(arr)
        if m == 0:
            return [0] * n
        return [int(arr[min(int(round(i * (m - 1) / (n - 1))), m - 1)]) for i in range(n)]

    def prep_driver(d):
        pts = [p for p in d["trace"] if p.get("x") is not None and p.get("y") is not None]
        tx = [p["x"] for p in pts]
        ty = [p["y"] for p in pts]
        tz = [p.get("z", 0) or 0 for p in pts]
        tel = d.get("telemetry") or []
        sp = [p.get("speed", 0) or 0 for p in tel]
        gr = [p.get("n_gear", 0) or 0 for p in tel]
        drs = [p.get("drs", 0) or 0 for p in tel]
        thr = [p.get("throttle", 0) or 0 for p in tel]
        brk_raw = [p.get("brake", 0) or 0 for p in tel]
        max_b = max(brk_raw) if brk_raw else 0
        brk = [b * 100.0 for b in brk_raw] if 0 < max_b <= 1 else [float(b) for b in brk_raw]

        return {
            "x": resample(tx, n_pts),
            "y": resample(ty, n_pts),
            "z": resample(tz, n_pts),
            "speed": resample(sp, n_pts) if sp else [0.0] * n_pts,
            "gear": resample_nearest(gr, n_pts) if gr else [0] * n_pts,
            "drs": [1 if v >= 10 else 0 for v in resample_nearest(drs, n_pts)] if drs else [0] * n_pts,
            "throttle": resample(thr, n_pts) if thr else [0.0] * n_pts,
            "brake": resample(brk, n_pts) if brk else [0.0] * n_pts,
            "dur": float(d.get("duration") or 90.0),
            "label": d["label"],
            "color": d.get("color") or theme["accent"],
        }

    p1 = prep_driver(d1)
    p2 = prep_driver(d2) if d2 else None
    has_drs = any(p1["drs"]) or (p2 is not None and any(p2["drs"]))

    payload = {
        "p1": p1,
        "p2": p2,
        "showHeatmap": bool(show_heatmap),
        "speedMult": float(speed_mult),
        "hasDrs": bool(has_drs),
        "theme": {
            "bg": theme["bg"],
            "cardBg": theme["card_bg"],
            "text": theme["text"],
            "border": theme["border"],
            "accent": theme["accent"],
        },
    }
    data_json = json.dumps(payload)

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: {theme["bg"]};
    color: {theme["text"]};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace;
    overflow: hidden;
    user-select: none;
  }}
  .wrap {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px;
    height: 485px;
  }}
  .hud-grid {{
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 10px;
  }}
  .driver-card {{
    flex: 0 1 340px;
    max-width: 340px;
    width: 100%;
    background: {theme["card_bg"]};
    border: 1px solid {theme["border"]};
    border-radius: 12px;
    padding: 8px 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .card-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 13px;
    font-weight: 700;
  }}
  .driver-tag {{ display: flex; align-items: center; gap: 8px; }}
  .dot {{
    width: 11px; height: 11px; border-radius: 50%;
    border: 2px solid #fff; display: inline-block;
  }}
  .stats-row {{
    display: flex; align-items: center; gap: 8px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px;
  }}
  .gear-badge {{
    background: {theme["row_alt"]};
    border: 1px solid {theme["border"]};
    padding: 2px 7px; border-radius: 6px; font-weight: 700;
  }}
  .drs-badge {{
    padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 800;
    background: {theme["row_alt"]}; color: {theme["muted"]}; border: 1px solid {theme["border"]};
  }}
  .drs-badge.on {{
    background: #00d26a; color: #061b0e; border-color: #00ff84;
    box-shadow: 0 0 10px rgba(0,210,106,0.7);
  }}
  .tubes {{ display: flex; flex-direction: column; gap: 5px; }}
  .tube-row {{ display: flex; align-items: center; gap: 8px; }}
  .tube-lbl {{ width: 32px; font-size: 11px; font-weight: 800; opacity: 0.85; }}
  .tube-shell {{
    flex: 1; height: 10px;
    background: rgba(0, 0, 0, 0.45);
    border: 1.5px solid rgba(255, 255, 255, 0.16);
    border-radius: 999px; transform: skewX(-18deg);
    overflow: hidden; box-shadow: inset 0 2px 5px rgba(0,0,0,0.65);
  }}
  .tube-fill {{ height: 100%; width: 0%; border-radius: 999px; will-change: width; }}
  .tube-fill.thr {{
    background: linear-gradient(90deg, #00a84f 0%, #00e676 60%, #a6ff00 100%);
    box-shadow: 0 0 10px rgba(0, 230, 118, 0.75);
  }}
  .tube-fill.brk {{
    background: linear-gradient(90deg, #b71c1c 0%, #ff1744 65%, #ff6e40 100%);
    box-shadow: 0 0 10px rgba(255, 23, 68, 0.75);
  }}
  .tube-pct {{
    width: 36px; text-align: right;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; font-weight: 700;
  }}
  .viewport {{
    flex: 1;
    position: relative;
    min-height: 0;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid {theme["border"]};
    cursor: grab;
  }}
  .viewport:active {{ cursor: grabbing; }}
  .cam-bar {{
    position: absolute;
    top: 10px;
    right: 10px;
    display: flex;
    gap: 6px;
    z-index: 10;
  }}
  .cam-btn {{
    background: rgba(15, 18, 25, 0.78);
    color: #fff;
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
    backdrop-filter: blur(6px);
  }}
  .cam-btn.active {{
    background: {theme["accent"]};
    border-color: {theme["accent"]};
  }}
  .hint {{
    position: absolute;
    bottom: 8px;
    left: 12px;
    font-size: 11px;
    opacity: 0.65;
    pointer-events: none;
    z-index: 10;
  }}
  .controls {{
    display: flex; align-items: center; gap: 10px;
    background: {theme["card_bg"]}; border: 1px solid {theme["border"]};
    border-radius: 10px; padding: 8px 12px;
  }}
  .btn {{
    background: {theme["accent"]}; color: #fff; border: none; border-radius: 7px;
    padding: 6px 14px; font-size: 13px; font-weight: 700; cursor: pointer; min-width: 82px;
  }}
  .btn.secondary {{ background: {theme["row_alt"]}; color: {theme["text"]}; border: 1px solid {theme["border"]}; min-width: auto; }}
  .time-lbl {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 13px; font-weight: 700; min-width: 112px;
  }}
  input[type="range"] {{ flex: 1; accent-color: {theme["accent"]}; cursor: pointer; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hud-grid" id="hudGrid"></div>
  <div class="viewport" id="viewport">
    <div class="cam-bar">
      <button class="cam-btn active" data-cam="orbit">Orbit</button>
      <button class="cam-btn" data-cam="chase">Chase Cam</button>
      <button class="cam-btn" data-cam="top">Top 3D</button>
    </div>
    <div class="hint">Drag to rotate · Scroll to zoom</div>
  </div>
  <div class="controls">
    <button class="btn" id="playBtn">▶ Play</button>
    <button class="btn secondary" id="resetBtn">↺</button>
    <span class="time-lbl" id="timeLbl">00.00s (1x)</span>
    <input type="range" id="scrubber" min="0" max="1000" value="0" />
  </div>
</div>

<script>
const CFG = {data_json};
const p1 = CFG.p1;
const p2 = CFG.p2;
const maxDur = p2 ? Math.max(p1.dur, p2.dur) : p1.dur;
const speedMult = CFG.speedMult || 1.0;

// HUD Kartları
const hudGrid = document.getElementById("hudGrid");
function createCard(id, drv, isGhost) {{
  const drsHtml = CFG.hasDrs ? `<span class="drs-badge" id="drs_${{id}}">DRS</span>` : "";
  const div = document.createElement("div");
  div.className = "driver-card";
  div.innerHTML = `
    <div class="card-top">
      <div class="driver-tag">
        <span class="dot" style="background:${{drv.color}}"></span>
        <span>${{drv.label}}${{isGhost ? " (Ghost)" : ""}}</span>
      </div>
      <div class="stats-row">
        <span id="spd_${{id}}">0 km/h</span>
        <span class="gear-badge" id="gear_${{id}}">G0</span>
        ${{drsHtml}}
      </div>
    </div>
    <div class="tubes">
      <div class="tube-row">
        <span class="tube-lbl">THR</span>
        <div class="tube-shell"><div class="tube-fill thr" id="thrBar_${{id}}"></div></div>
        <span class="tube-pct" id="thrPct_${{id}}">0%</span>
      </div>
      <div class="tube-row">
        <span class="tube-lbl">BRK</span>
        <div class="tube-shell"><div class="tube-fill brk" id="brkBar_${{id}}"></div></div>
        <span class="tube-pct" id="brkPct_${{id}}">0%</span>
      </div>
    </div>
  `;
  hudGrid.appendChild(div);
}}
createCard("1", p1, false);
if (p2) createCard("2", p2, true);

// Koordinatları 3D sahneye normalize et (-50..50 arası)
const allX = p2 ? p1.x.concat(p2.x) : p1.x;
const allY = p2 ? p1.y.concat(p2.y) : p1.y;
const allZ = p2 ? p1.z.concat(p2.z) : p1.z;
const cx = (Math.min(...allX) + Math.max(...allX)) / 2;
const cy = (Math.min(...allY) + Math.max(...allY)) / 2;
const minZ = Math.min(...allZ);
const spanXY = Math.max(Math.max(...allX) - Math.min(...allX), Math.max(...allY) - Math.min(...allY), 1);
const scaleXY = 92.0 / spanXY;
const scaleZ = scaleXY * 2.6; // Yokuş/inişleri 3D'de daha belirgin yap

function to3D(x, y, z) {{
  return new THREE.Vector3(
    (x - cx) * scaleXY,
    Math.max(0, (z - minZ) * scaleZ) + 0.8,
    -(y - cy) * scaleXY
  );
}}

// Three.js Sahnesi
const vp = document.getElementById("viewport");
const scene = new THREE.Scene();
scene.background = new THREE.Color(CFG.theme.bg);

const camera = new THREE.PerspectiveCamera(45, vp.clientWidth / Math.max(vp.clientHeight, 1), 0.1, 1000);
const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(vp.clientWidth, vp.clientHeight);
vp.appendChild(renderer.domElement);

// Işıklar & Zemin Izgarası
scene.add(new THREE.AmbientLight(0xffffff, 0.75));
const dirLight = new THREE.DirectionalLight(0xffffff, 0.9);
dirLight.position.set(40, 80, 40);
scene.add(dirLight);

// Zemin düzlemi + belirgin ızgara
const isDark = new THREE.Color(CFG.theme.bg).getHSL({{}}).l < 0.5;
const groundPlane = new THREE.Mesh(
  new THREE.PlaneGeometry(150, 150),
  new THREE.MeshBasicMaterial({{
    color: isDark ? 0x181b22 : 0xeaecef,
    transparent: true,
    opacity: 0.75,
    side: THREE.DoubleSide
  }})
);
groundPlane.rotation.x = -Math.PI / 2;
groundPlane.position.y = 0;
scene.add(groundPlane);

const gridColor = isDark ? 0x4b5263 : 0xb8bec8;
const grid = new THREE.GridHelper(150, 30, gridColor, gridColor);
grid.position.y = 0.02;
grid.material.opacity = isDark ? 0.5 : 0.65;
grid.material.transparent = true;
scene.add(grid);

// Pist 3D Borusu (TubeGeometry + Speed Heatmap vertex renkleri)
const n = p1.x.length;
const pts3D = [];
for (let i = 0; i < n; i++) {{
  pts3D.push(to3D(p1.x[i], p1.y[i], p1.z[i]));
}}
const curve = new THREE.CatmullRomCurve3(pts3D, true);
const tubularSegs = 420;
const tubeGeo = new THREE.TubeGeometry(curve, tubularSegs, 0.95, 10, true);

function speedColorRGB(v, vmin, vmax) {{
  const t = Math.max(0, Math.min(1, (v - vmin) / Math.max(vmax - vmin, 1)));
  if (t < 0.5) {{
    const u = t * 2;
    return [(232 + (255 - 232) * u) / 255, (30 + (201 - 30) * u) / 255, (32 + (6 - 32) * u) / 255];
  }} else {{
    const u = (t - 0.5) * 2;
    return [(255 + (0 - 255) * u) / 255, (201 + (210 - 201) * u) / 255, (6 + (106 - 6) * u) / 255];
  }}
}}

function interp(arr, frac) {{
  const len = arr.length;
  const pos = Math.max(0, Math.min(1, frac)) * (len - 1);
  const lo = Math.floor(pos);
  const hi = Math.min(lo + 1, len - 1);
  const f = pos - lo;
  return arr[lo] * (1 - f) + arr[hi] * f;
}}

const posAttr = tubeGeo.attributes.position;
const colors = new Float32Array(posAttr.count * 3);
const radialSegs = 10;
const useHeat = CFG.showHeatmap && p1.speed.some(v => v > 0);
const vmin = 60, vmax = Math.max(300, ...p1.speed);
const baseCol = new THREE.Color(CFG.theme.border);

for (let i = 0; i <= tubularSegs; i++) {{
  const frac = i / tubularSegs;
  const rgb = useHeat ? speedColorRGB(interp(p1.speed, frac), vmin, vmax) : [baseCol.r, baseCol.g, baseCol.b];
  for (let j = 0; j <= radialSegs; j++) {{
    const idx = (i * (radialSegs + 1) + j) * 3;
    if (idx + 2 < colors.length) {{
      colors[idx] = rgb[0];
      colors[idx + 1] = rgb[1];
      colors[idx + 2] = rgb[2];
    }}
  }}
}}
tubeGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
const tubeMat = new THREE.MeshStandardMaterial({{ vertexColors: true, roughness: 0.4, metalness: 0.15 }});
scene.add(new THREE.Mesh(tubeGeo, tubeMat));

// Pistin zemindeki gölge izi (elevation derinliği için)
const shadowPts = pts3D.map(p => new THREE.Vector3(p.x, 0.08, p.z));
shadowPts.push(shadowPts[0].clone());
const shadowGeo = new THREE.BufferGeometry().setFromPoints(shadowPts);
const shadowLine = new THREE.Line(
  shadowGeo,
  new THREE.LineBasicMaterial({{
    color: isDark ? 0xffffff : 0x000000,
    transparent: true,
    opacity: 0.22
  }})
);
scene.add(shadowLine);

// Pistten zemine inen ince dikey yükseklik çizgileri
const pillarPts = [];
for (let i = 0; i < pts3D.length; i += 6) {{
  const p = pts3D[i];
  if (p.y > 1.2) {{
    pillarPts.push(new THREE.Vector3(p.x, 0.08, p.z));
    pillarPts.push(new THREE.Vector3(p.x, p.y - 0.5, p.z));
  }}
}}
if (pillarPts.length > 0) {{
  const pillarGeo = new THREE.BufferGeometry().setFromPoints(pillarPts);
  const pillars = new THREE.LineSegments(
    pillarGeo,
    new THREE.LineBasicMaterial({{
      color: isDark ? 0x8b949e : 0x57606a,
      transparent: true,
      opacity: 0.35
    }})
  );
  scene.add(pillars);
}}

// Start / Finish Kapısı
const sfPos = pts3D[0];
const sfRing = new THREE.Mesh(
  new THREE.TorusGeometry(2.0, 0.22, 10, 24),
  new THREE.MeshBasicMaterial({{ color: 0xffffff }})
);
sfRing.position.copy(sfPos);
const sfTan = curve.getTangent(0);
sfRing.lookAt(sfPos.clone().add(sfTan));
scene.add(sfRing);

// 3D Araç Oluşturucu
function makeCarMesh(colorHex, opacity) {{
  const group = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.ConeGeometry(1.35, 3.6, 12),
    new THREE.MeshStandardMaterial({{
      color: colorHex,
      emissive: colorHex,
      emissiveIntensity: 0.45,
      roughness: 0.25,
      transparent: opacity < 1,
      opacity: opacity
    }})
  );
  body.rotation.x = Math.PI / 2;
  group.add(body);

  const halo = new THREE.Mesh(
    new THREE.RingGeometry(1.6, 2.1, 24),
    new THREE.MeshBasicMaterial({{ color: 0xffffff, side: THREE.DoubleSide, transparent: true, opacity: 0.75 }})
  );
  halo.rotation.x = -Math.PI / 2;
  halo.position.y = -0.4;
  group.add(halo);

  scene.add(group);
  return group;
}}

const car1 = makeCarMesh(p1.color, 1.0);
const car2 = p2 ? makeCarMesh(p2.color, 0.8) : null;

// Kamera Kontrolü (Orbit / Chase / Top)
let camMode = "orbit";
let yaw = 0.7, pitch = 0.65, dist = 105;
let dragging = false, lastX = 0, lastY = 0;

vp.addEventListener("pointerdown", e => {{
  if (e.target.closest(".cam-bar")) return;
  dragging = true; lastX = e.clientX; lastY = e.clientY;
}});
window.addEventListener("pointerup", () => dragging = false);
window.addEventListener("pointermove", e => {{
  if (!dragging || camMode !== "orbit") return;
  yaw -= (e.clientX - lastX) * 0.007;
  pitch = Math.max(0.18, Math.min(1.48, pitch + (e.clientY - lastY) * 0.007));
  lastX = e.clientX; lastY = e.clientY;
}});
vp.addEventListener("wheel", e => {{
  e.preventDefault();
  dist = Math.max(35, Math.min(200, dist + e.deltaY * 0.08));
}}, {{ passive: false }});

document.querySelectorAll(".cam-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll(".cam-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    camMode = btn.dataset.cam;
  }});
}});

// HUD Güncelleme
function updateDriverUI(id, drv, frac) {{
  const spd = interp(drv.speed, frac);
  const thr = Math.max(0, Math.min(100, interp(drv.throttle, frac)));
  const brk = Math.max(0, Math.min(100, interp(drv.brake, frac)));
  const idx = Math.min(drv.gear.length - 1, Math.round(frac * (drv.gear.length - 1)));
  document.getElementById(`spd_${{id}}`).textContent = `${{Math.round(spd)}} km/h`;
  document.getElementById(`gear_${{id}}`).textContent = `G${{drv.gear[idx]}}`;
  document.getElementById(`thrBar_${{id}}`).style.width = `${{thr.toFixed(1)}}%`;
  document.getElementById(`thrPct_${{id}}`).textContent = `${{Math.round(thr)}}%`;
  document.getElementById(`brkBar_${{id}}`).style.width = `${{brk.toFixed(1)}}%`;
  document.getElementById(`brkPct_${{id}}`).textContent = `${{Math.round(brk)}}%`;
  if (CFG.hasDrs) {{
    const el = document.getElementById(`drs_${{id}}`);
    if (el) el.classList.toggle("on", drv.drs[idx] === 1);
  }}
}}

function placeCar(mesh, drv, frac) {{
  const pos = to3D(interp(drv.x, frac), interp(drv.y, frac), interp(drv.z, frac));
  const nextFrac = Math.min(1, frac + 0.004);
  const nextPos = to3D(interp(drv.x, nextFrac), interp(drv.y, nextFrac), interp(drv.z, nextFrac));
  mesh.position.copy(pos);
  mesh.position.y += 1.2;
  if (nextPos.distanceTo(pos) > 0.001) {{
    mesh.lookAt(nextPos.x, nextPos.y + 1.2, nextPos.z);
  }}
  return {{ pos, dir: nextPos.clone().sub(pos).normalize() }};
}}

// Animasyon Döngüsü (60 FPS)
let playing = false, simTime = 0.0, lastTs = null;
const playBtn = document.getElementById("playBtn");
const resetBtn = document.getElementById("resetBtn");
const scrubber = document.getElementById("scrubber");
const timeLbl = document.getElementById("timeLbl");

const smoothCamPos = new THREE.Vector3(60, 60, 60);
const smoothLookAt = new THREE.Vector3(0, 0, 0);

function tick(ts) {{
  if (playing) {{
    if (lastTs !== null) {{
      simTime += ((ts - lastTs) / 1000.0) * speedMult;
      if (simTime >= maxDur) {{
        simTime = maxDur;
        playing = false;
        playBtn.textContent = "▶ Play";
      }}
    }}
    lastTs = ts;
  }} else {{
    lastTs = null;
  }}

  const f1 = Math.min(1, simTime / p1.dur);
  updateDriverUI("1", p1, f1);
  const c1State = placeCar(car1, p1, f1);

  if (p2 && car2) {{
    const f2 = Math.min(1, simTime / p2.dur);
    updateDriverUI("2", p2, f2);
    placeCar(car2, p2, f2);
  }}

  // Kamera Konumlandırma
  if (camMode === "orbit") {{
    const targetPos = new THREE.Vector3(
      Math.cos(yaw) * Math.cos(pitch) * dist,
      Math.sin(pitch) * dist,
      Math.sin(yaw) * Math.cos(pitch) * dist
    );
    camera.position.lerp(targetPos, 0.12);
    camera.lookAt(0, 2, 0);
  }} else if (camMode === "chase") {{
    const desiredPos = c1State.pos.clone().sub(c1State.dir.clone().multiplyScalar(18)).add(new THREE.Vector3(0, 10, 0));
    const desiredLook = c1State.pos.clone().add(c1State.dir.clone().multiplyScalar(12));
    smoothCamPos.lerp(desiredPos, 0.08);
    smoothLookAt.lerp(desiredLook, 0.12);
    camera.position.copy(smoothCamPos);
    camera.lookAt(smoothLookAt);
  }} else {{
    camera.position.lerp(new THREE.Vector3(0, 115, 32), 0.1);
    camera.lookAt(0, 0, 0);
  }}

  timeLbl.textContent = `${{simTime.toFixed(2).padStart(5, "0")}}s (${{speedMult}}x)`;
  scrubber.value = Math.round((simTime / maxDur) * 1000);

  renderer.render(scene, camera);
  requestAnimationFrame(tick);
}}

playBtn.addEventListener("click", () => {{
  if (simTime >= maxDur) simTime = 0;
  playing = !playing;
  playBtn.textContent = playing ? "⏸ Pause" : "▶ Play";
  lastTs = null;
}});
resetBtn.addEventListener("click", () => {{
  playing = false; simTime = 0; playBtn.textContent = "▶ Play";
}});
scrubber.addEventListener("input", () => {{
  simTime = (Number(scrubber.value) / 1000) * maxDur;
}});
window.addEventListener("resize", () => {{
  camera.aspect = vp.clientWidth / Math.max(vp.clientHeight, 1);
  camera.updateProjectionMatrix();
  renderer.setSize(vp.clientWidth, vp.clientHeight);
}});

requestAnimationFrame(tick);
</script>
</body>
</html>
"""


def build_ambient_cursor_html(
    accent_hex: str,
    is_dark: bool,
    mode: str = "dot_matrix",
) -> str:
    """
    Mounts a GPU-friendly 60 FPS interactive <canvas> background engine onto the
    parent Streamlit window (with a subtle soft depth aura behind it).
    Supports 3 live selectable modes:
      - 'dot_matrix': Interactive magnetic telemetry dot grid + click ripple
      - 'constellation': Floating telemetry particles + dynamic cursor network
      - 'aero_flow': F1 wind-tunnel CFD particle streamlines deflecting around cursor
    Smoothly tracks the cursor when active and drifts autonomously when idle,
    leaving the window, switching tabs, or hovering embedded chart/3D iframes.
    """
    import json

    orb_opacity = 0.09 if is_dark else 0.05
    cfg_json = json.dumps({
        "accent": accent_hex,
        "isDark": bool(is_dark),
        "orbOpacity": orb_opacity,
        "mode": mode,
    })

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:transparent;">
<script>
(function() {{
  const CFG = {cfg_json};
  let pWin, pDoc;
  try {{
    pWin = window.parent;
    pDoc = pWin.document;
    if (!pDoc || !pDoc.head) return;
  }} catch (e) {{
    return;
  }}

  pWin.__f1AmbientCfg = CFG;

  const ENGINE_VER = 4;
  if (pWin.__f1AmbientEngineVer !== ENGINE_VER) {{
    const oldScript = pDoc.getElementById("f1-ambient-engine-script");
    if (oldScript) oldScript.remove();
    const oldOrb = pDoc.getElementById("f1-ambient-spotlight-orb");
    if (oldOrb) oldOrb.remove();
    const oldCanvas = pDoc.getElementById("f1-ambient-canvas");
    if (oldCanvas) oldCanvas.remove();

    const s = pDoc.createElement("script");
    s.id = "f1-ambient-engine-script";
    s.textContent = `(function() {{
      if (window.__f1AmbientRafId) {{
        window.cancelAnimationFrame(window.__f1AmbientRafId);
      }}
      window.__f1AmbientEngineVer = 4;

      const ORB_ID = "f1-ambient-spotlight-orb";
      const CANVAS_ID = "f1-ambient-canvas";
      const ORB_SIZE = 540;
      const ORB_HALF = ORB_SIZE / 2;

      function hexToRgb(hex) {{
        const clean = String(hex || "#FF1E00").replace("#", "");
        const full = clean.length === 3
          ? clean.split("").map(c => c + c).join("")
          : clean.padEnd(6, "0");
        const num = parseInt(full, 16);
        return {{
          r: (num >> 16) & 255,
          g: (num >> 8) & 255,
          b: num & 255,
        }};
      }}

      let vw = window.innerWidth || 1280;
      let vh = window.innerHeight || 800;
      let dpr = Math.min(window.devicePixelRatio || 1, 2);

      function ensureNodes() {{
        const cfg = window.__f1AmbientCfg || {{ accent: "#FF1E00", isDark: true, orbOpacity: 0.09, mode: "dot_matrix" }};
        const host = document.querySelector('[data-testid="stAppViewContainer"]') || document.body;
        if (!host) return {{ orb: null, canvas: null, ctx: null }};

        let orb = document.getElementById(ORB_ID);
        if (!orb) {{
          orb = document.createElement("div");
          orb.id = ORB_ID;
          Object.assign(orb.style, {{
            position: "fixed",
            top: "0px",
            left: "0px",
            width: ORB_SIZE + "px",
            height: ORB_SIZE + "px",
            borderRadius: "50%",
            pointerEvents: "none",
            zIndex: "0",
            filter: "blur(76px)",
            willChange: "transform, opacity",
            transition: "background 0.4s ease, opacity 0.4s ease",
          }});
          host.prepend(orb);
        }} else if (orb.parentElement !== host) {{
          host.prepend(orb);
        }}

        orb.style.background = "radial-gradient(circle, " + cfg.accent + " 0%, transparent 68%)";
        orb.style.opacity = String(cfg.orbOpacity != null ? cfg.orbOpacity : 0.09);

        let canvas = document.getElementById(CANVAS_ID);
        if (!canvas) {{
          canvas = document.createElement("canvas");
          canvas.id = CANVAS_ID;
          Object.assign(canvas.style, {{
            position: "fixed",
            top: "0px",
            left: "0px",
            width: "100vw",
            height: "100vh",
            pointerEvents: "none",
            zIndex: "0",
          }});
          orb.insertAdjacentElement("afterend", canvas);
        }} else if (canvas.parentElement !== host) {{
          orb.insertAdjacentElement("afterend", canvas);
        }}

        const targetW = Math.round(vw * dpr);
        const targetH = Math.round(vh * dpr);
        if (canvas.width !== targetW || canvas.height !== targetH) {{
          canvas.width = targetW;
          canvas.height = targetH;
        }}

        const ctx = canvas.getContext("2d");
        return {{ orb, canvas, ctx }};
      }}

      window.__f1AmbientApply = ensureNodes;

      // Shared focus state
      let fx = vw * 0.56;
      let fy = vh * 0.38;
      let tgtX = fx;
      let tgtY = fy;
      let lastMouseTs = 0;
      let mouseInside = false;
      const ripples = [];

      // Mode 2: Constellation particles
      const netParticles = [];
      function initNet() {{
        netParticles.length = 0;
        const count = 66;
        for (let i = 0; i < count; i++) {{
          netParticles.push({{
            x: Math.random() * vw,
            y: Math.random() * vh,
            vx: (Math.random() - 0.5) * 0.55,
            vy: (Math.random() - 0.5) * 0.55,
            r: 1.4 + Math.random() * 1.5,
            phase: Math.random() * Math.PI * 2,
          }});
        }}
      }}

      // Mode 3: F1 Aero Wind-Tunnel particles
      const aeroParticles = [];
      function initAero() {{
        aeroParticles.length = 0;
        const count = 115;
        for (let i = 0; i < count; i++) {{
          const laneY = ((i + 0.5) / count) * vh + (Math.random() - 0.5) * 18;
          const baseSpeed = 1.05 + Math.random() * 1.15;
          aeroParticles.push({{
            x: Math.random() * vw,
            y: laneY,
            homeY: laneY,
            vx: baseSpeed,
            vy: 0,
            baseSpeed: baseSpeed,
            r: 1.2 + Math.random() * 1.2,
            trail: [],
          }});
        }}
      }}

      initNet();
      initAero();

      function handleResize() {{
        vw = window.innerWidth || 1280;
        vh = window.innerHeight || 800;
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        ensureNodes();
        initNet();
        initAero();
      }}

      function onMove(e) {{
        if (typeof e.clientX !== "number" || typeof e.clientY !== "number") return;
        mouseInside = true;
        lastMouseTs = performance.now();
        tgtX = e.clientX;
        tgtY = e.clientY;
      }}

      function onClick(e) {{
        if (typeof e.clientX !== "number" || typeof e.clientY !== "number") return;
        ripples.push({{ x: e.clientX, y: e.clientY, r: 8, maxR: 260, alpha: 1.0 }});
        if (ripples.length > 5) ripples.shift();

        // Nudge constellation particles outward slightly on click
        for (let i = 0; i < netParticles.length; i++) {{
          const p = netParticles[i];
          const dx = p.x - e.clientX;
          const dy = p.y - e.clientY;
          const d = Math.hypot(dx, dy);
          if (d > 1 && d < 180) {{
            const force = (1 - d / 180) * 2.2;
            p.vx += (dx / d) * force;
            p.vy += (dy / d) * force;
          }}
        }}
        // Brief DRS boost on nearby aero particles
        for (let i = 0; i < aeroParticles.length; i++) {{
          const p = aeroParticles[i];
          const d = Math.hypot(p.x - e.clientX, p.y - e.clientY);
          if (d < 190) {{
            p.vx += (1 - d / 190) * 3.0;
          }}
        }}
      }}

      if (!window.__f1AmbientListenersV2) {{
        window.__f1AmbientListenersV2 = true;
        window.addEventListener("resize", handleResize, {{ passive: true }});
        window.addEventListener("mousemove", onMove, {{ capture: true, passive: true }});
        window.addEventListener("pointermove", onMove, {{ capture: true, passive: true }});
        window.addEventListener("mousedown", onClick, {{ capture: true, passive: true }});
        document.addEventListener("mouseleave", function() {{ mouseInside = false; }}, {{ passive: true }});
        window.addEventListener("blur", function() {{ mouseInside = false; }}, {{ passive: true }});
        document.addEventListener("visibilitychange", function() {{
          if (document.hidden) mouseInside = false;
        }});
      }}

      function drawDotMatrix(ctx, accent, isDark, ts) {{
        const spacing = 17;
        const radius = 190;
        const baseR = 0.9;
        const baseRgb = isDark ? "226,232,240" : "15,23,42";
        const baseAlpha = isDark ? 0.08 : 0.07;
        const pulse = 0.5 + 0.5 * Math.sin(ts * 0.0022);
        const hasRipples = ripples.length > 0;

        const cols = Math.ceil(vw / spacing) + 1;
        const rows = Math.ceil(vh / spacing) + 1;
        const activeDots = [];

        // Single batched draw pass for all passive dots (fast 60 FPS even at 4,000+ dots)
        ctx.fillStyle = "rgba(" + baseRgb + "," + baseAlpha + ")";
        ctx.beginPath();

        for (let r = 0; r < rows; r++) {{
          const gy = r * spacing;
          const dy = gy - fy;
          const nearRow = Math.abs(dy) < radius;

          for (let c = 0; c < cols; c++) {{
            const gx = c * spacing;
            let energy = 0;
            let px = gx;
            let py = gy;

            if (nearRow) {{
              const dx = gx - fx;
              if (Math.abs(dx) < radius) {{
                const dist = Math.hypot(dx, dy);
                if (dist < radius) {{
                  const norm = 1 - dist / radius;
                  energy = norm * norm;
                  if (dist > 0.5) {{
                    const push = energy * 6.5;
                    px += (dx / dist) * push;
                    py += (dy / dist) * push;
                  }}
                }}
              }}
            }}

            if (hasRipples) {{
              for (let k = 0; k < ripples.length; k++) {{
                const rp = ripples[k];
                const rd = Math.hypot(gx - rp.x, gy - rp.y);
                const band = Math.abs(rd - rp.r);
                if (band < 32) {{
                  const wave = (1 - band / 32) * rp.alpha;
                  if (wave > energy) energy = wave;
                }}
              }}
            }}

            if (energy > 0.02) {{
              activeDots.push(px, py, energy);
            }} else {{
              ctx.moveTo(gx + baseR, gy);
              ctx.arc(gx, gy, baseR, 0, Math.PI * 2);
            }}
          }}
        }}
        ctx.fill();

        // Draw energized magnetic & ripple dots in accent color
        for (let i = 0; i < activeDots.length; i += 3) {{
          const px = activeDots[i];
          const py = activeDots[i + 1];
          const energy = activeDots[i + 2];
          const dotR = baseR + energy * (1.65 + pulse * 0.22);
          const a = Math.min(0.84, baseAlpha + energy * (isDark ? 0.66 : 0.54));
          ctx.fillStyle = "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + a.toFixed(3) + ")";
          ctx.beginPath();
          ctx.arc(px, py, dotR, 0, Math.PI * 2);
          ctx.fill();
        }}
      }}

      function drawConstellation(ctx, accent, isDark, ts) {{
        const linkDist = 140;
        const mouseLinkDist = 195;
        const baseRgb = isDark ? "203,213,225" : "30,41,59";

        for (let i = 0; i < netParticles.length; i++) {{
          const p = netParticles[i];
          const dx = fx - p.x;
          const dy = fy - p.y;
          const d = Math.hypot(dx, dy);

          // Gentle magnetic swirl near focus
          if (d > 26 && d < mouseLinkDist) {{
            const pull = (1 - d / mouseLinkDist) * 0.018;
            p.vx += (dx / d) * pull;
            p.vy += (dy / d) * pull;
          }} else if (d > 0.5 && d <= 26) {{
            p.vx -= (dx / d) * 0.06;
            p.vy -= (dy / d) * 0.06;
          }}

          // Soft velocity damping so particles stay calm
          p.vx *= 0.992;
          p.vy *= 0.992;
          const speed = Math.hypot(p.vx, p.vy);
          if (speed < 0.22) {{
            p.vx += (Math.random() - 0.5) * 0.06;
            p.vy += (Math.random() - 0.5) * 0.06;
          }} else if (speed > 1.8) {{
            p.vx = (p.vx / speed) * 1.8;
            p.vy = (p.vy / speed) * 1.8;
          }}

          p.x += p.vx;
          p.y += p.vy;
          if (p.x < -12) p.x = vw + 12;
          if (p.x > vw + 12) p.x = -12;
          if (p.y < -12) p.y = vh + 12;
          if (p.y > vh + 12) p.y = -12;
        }}

        // Draw particle-to-particle links
        ctx.lineWidth = 0.85;
        for (let i = 0; i < netParticles.length; i++) {{
          const a = netParticles[i];
          for (let j = i + 1; j < netParticles.length; j++) {{
            const b = netParticles[j];
            const dist = Math.hypot(a.x - b.x, a.y - b.y);
            if (dist < linkDist) {{
              const nearFocus = Math.min(Math.hypot(a.x - fx, a.y - fy), Math.hypot(b.x - fx, b.y - fy)) < mouseLinkDist;
              const alpha = (1 - dist / linkDist) * (nearFocus ? (isDark ? 0.34 : 0.26) : (isDark ? 0.14 : 0.11));
              ctx.strokeStyle = nearFocus
                ? "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + alpha.toFixed(3) + ")"
                : "rgba(" + baseRgb + "," + alpha.toFixed(3) + ")";
              ctx.beginPath();
              ctx.moveTo(a.x, a.y);
              ctx.lineTo(b.x, b.y);
              ctx.stroke();
            }}
          }}
        }}

        // Draw cursor/focus links + particles
        for (let i = 0; i < netParticles.length; i++) {{
          const p = netParticles[i];
          const df = Math.hypot(p.x - fx, p.y - fy);
          const twinkle = 0.78 + 0.22 * Math.sin(ts * 0.0025 + p.phase);

          if (df < mouseLinkDist) {{
            const la = (1 - df / mouseLinkDist) * (isDark ? 0.42 : 0.30);
            ctx.strokeStyle = "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + la.toFixed(3) + ")";
            ctx.lineWidth = 1.0;
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(fx, fy);
            ctx.stroke();

            const da = (0.45 + (1 - df / mouseLinkDist) * 0.48) * twinkle;
            ctx.fillStyle = "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + da.toFixed(3) + ")";
            ctx.beginPath();
            ctx.arc(p.x, p.y, p.r * 1.35, 0, Math.PI * 2);
            ctx.fill();
          }} else {{
            const da = (isDark ? 0.30 : 0.24) * twinkle;
            ctx.fillStyle = "rgba(" + baseRgb + "," + da.toFixed(3) + ")";
            ctx.beginPath();
            ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
            ctx.fill();
          }}
        }}

        // Subtle focus node dot
        ctx.fillStyle = "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + (isDark ? "0.65" : "0.48") + ")";
        ctx.beginPath();
        ctx.arc(fx, fy, 2.8, 0, Math.PI * 2);
        ctx.fill();
      }}

      function drawAeroFlow(ctx, accent, isDark) {{
        const deflectR = 175;
        const baseRgb = isDark ? "203,213,225" : "30,41,59";

        for (let i = 0; i < aeroParticles.length; i++) {{
          const p = aeroParticles[i];
          const dx = p.x - fx;
          const dy = p.y - fy;
          const dist = Math.hypot(dx, dy);

          let energy = 0;
          if (dist < deflectR && dist > 1) {{
            const norm = 1 - dist / deflectR;
            energy = norm * norm;
            // Aerodynamic deflection around the cursor "nosecone"
            const signY = dy >= 0 ? 1 : -1;
            p.vy += signY * energy * 0.55;
            // Bernoulli speed-up around the obstacle
            p.vx += energy * 0.24;
          }}

          // Smooth laminar return toward original wind-tunnel lane
          p.vy += (p.homeY - p.y) * 0.008;
          p.vy *= 0.90;
          p.vx += (p.baseSpeed - p.vx) * 0.05;

          p.x += p.vx;
          p.y += p.vy;

          p.trail.push({{ x: p.x, y: p.y }});
          if (p.trail.length > 6) p.trail.shift();

          if (p.x > vw + 20) {{
            p.x = -16;
            p.y = p.homeY;
            p.vy = 0;
            p.vx = p.baseSpeed;
            p.trail.length = 0;
          }}

          const speedFactor = Math.min(1, Math.max(0, (p.vx - p.baseSpeed) / 1.4));
          const heat = Math.min(1, Math.max(energy * 1.15, speedFactor));

          // Draw sleek CFD streamline trail
          if (p.trail.length > 1) {{
            ctx.beginPath();
            ctx.moveTo(p.trail[0].x, p.trail[0].y);
            for (let t = 1; t < p.trail.length; t++) {{
              ctx.lineTo(p.trail[t].x, p.trail[t].y);
            }}
            const lineA = heat > 0.08
              ? Math.min(0.75, 0.18 + heat * (isDark ? 0.56 : 0.45))
              : (isDark ? 0.13 : 0.10);
            ctx.strokeStyle = heat > 0.08
              ? "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + lineA.toFixed(3) + ")"
              : "rgba(" + baseRgb + "," + lineA.toFixed(3) + ")";
            ctx.lineWidth = 1.0 + heat * 1.1;
            ctx.stroke();
          }}

          // Leading particle dot
          const dotA = heat > 0.08
            ? Math.min(0.92, 0.35 + heat * 0.58)
            : (isDark ? 0.28 : 0.22);
          ctx.fillStyle = heat > 0.08
            ? "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + dotA.toFixed(3) + ")"
            : "rgba(" + baseRgb + "," + dotA.toFixed(3) + ")";
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r + heat * 1.2, 0, Math.PI * 2);
          ctx.fill();
        }}
      }}

      function tick(ts) {{
        const nodes = ensureNodes();
        const cfg = window.__f1AmbientCfg || {{ accent: "#FF1E00", isDark: true, mode: "dot_matrix" }};
        const mode = cfg.mode || "dot_matrix";

        if (mode === "off") {{
          if (nodes.orb) nodes.orb.style.opacity = "0";
          if (nodes.ctx) {{
            nodes.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            nodes.ctx.clearRect(0, 0, vw, vh);
          }}
          ripples.length = 0;
          window.__f1AmbientRafId = window.requestAnimationFrame(tick);
          return;
        }}

        const accent = hexToRgb(cfg.accent);
        const isDark = cfg.isDark !== false;

        const now = performance.now();
        const isTracking = mouseInside && lastMouseTs > 0 && (now - lastMouseTs) < 2400 && !document.hidden;

        if (!isTracking) {{
          const t = ts * 0.00042;
          tgtX = vw * 0.52 + Math.sin(t) * (vw * 0.30);
          tgtY = vh * 0.46 + Math.cos(t * 0.78) * (vh * 0.28);
        }}

        const ease = isTracking ? 0.14 : 0.032;
        fx += (tgtX - fx) * ease;
        fy += (tgtY - fy) * ease;

        if (nodes.orb) {{
          nodes.orb.style.transform =
            "translate3d(" + (fx - ORB_HALF).toFixed(1) + "px, " + (fy - ORB_HALF).toFixed(1) + "px, 0px)";
        }}

        // Update click ripples
        for (let i = ripples.length - 1; i >= 0; i--) {{
          ripples[i].r += 6.2;
          ripples[i].alpha = Math.max(0, 1 - ripples[i].r / ripples[i].maxR);
          if (ripples[i].alpha <= 0.01) ripples.splice(i, 1);
        }}

        if (nodes.ctx) {{
          const ctx = nodes.ctx;
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, vw, vh);

          if (mode === "constellation") {{
            drawConstellation(ctx, accent, isDark, ts);
          }} else if (mode === "aero_flow") {{
            drawAeroFlow(ctx, accent, isDark);
          }} else {{
            drawDotMatrix(ctx, accent, isDark, ts);
          }}

          // Subtle ripple ring visual for all modes
          for (let i = 0; i < ripples.length; i++) {{
            const rp = ripples[i];
            ctx.strokeStyle = "rgba(" + accent.r + "," + accent.g + "," + accent.b + "," + (rp.alpha * 0.32).toFixed(3) + ")";
            ctx.lineWidth = 1.3;
            ctx.beginPath();
            ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
            ctx.stroke();
          }}
        }}

        window.__f1AmbientRafId = window.requestAnimationFrame(tick);
      }}

      window.__f1AmbientRafId = window.requestAnimationFrame(tick);
    }})();`;
    pDoc.head.appendChild(s);
  }} else if (typeof pWin.__f1AmbientApply === "function") {{
    pWin.__f1AmbientApply();
  }}
}})();
</script>
</body>
</html>"""