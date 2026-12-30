"""
openf1_api.py
--------------
A small wrapper around the OpenF1 API (https://openf1.org).
Used specifically for "as current as possible" data: OpenF1 publishes
session results and championship standings within minutes of a race
finishing, unlike Jolpica-F1 which updates once a week. This means
brand-new drivers (e.g. mid-season rookies) show up here immediately.

Note: only *historical/completed-session* endpoints are used here, which
are free and require no authentication. True live/streaming telemetry is
a separate, paid tier of OpenF1 and is NOT used by this module.
"""

import time
import requests
from datetime import datetime, timedelta
from urllib.parse import quote

BASE_URL = "https://api.openf1.org/v1"

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "F1-Historical-Stats-Analyzer/2.0"})


def _get_url(url: str, params: dict | None = None, timeout: int = 20) -> list[dict]:
    """Fetches an OpenF1 endpoint with retry & backoff on 429/5xx."""
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            response = _SESSION.get(url, params=params, timeout=timeout)
            if response.status_code == 404:
                return []
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 1.5 * (attempt + 1)
                time.sleep(min(wait, 8.0))
                continue
            if 500 <= response.status_code < 600:
                time.sleep(1.0 * (attempt + 1))
                continue
            response.raise_for_status()
            time.sleep(0.25)
            return response.json()
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(1.0 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise requests.HTTPError(f"OpenF1 rate limit or error on {url}")


def _get(endpoint: str, params: dict | None = None) -> list[dict]:
    return _get_url(f"{BASE_URL}/{endpoint}", params=params or {}, timeout=15)


def _format_driver_name(raw: str | None, fallback: str) -> str:
    """Converts OpenF1's 'Max VERSTAPPEN' format to clean 'Max Verstappen'."""
    if not raw:
        return fallback
    parts = raw.split()
    out = []
    for p in parts:
        if p.isupper() and len(p) > 2:
            out.append(p.capitalize())
        else:
            out.append(p)
    return " ".join(out)


def get_latest_session() -> dict | None:
    """Returns info about the most recent session (practice/qualifying/race/...)."""
    sessions = _get("sessions", {"session_key": "latest"})
    return sessions[0] if sessions else None


def get_latest_weather(session_key="latest") -> dict | None:
    """Returns the most recent weather reading for a session (updated every minute)."""
    readings = _get("weather", {"session_key": session_key})
    if not readings:
        return None
    return max(readings, key=lambda r: r["date"])


def get_session_drivers(session_key="latest") -> dict[int, dict]:
    """
    Returns every driver who took part in a session, keyed by driver_number.
    Includes brand-new drivers immediately, since it reflects who actually drove.
    """
    drivers = _get("drivers", {"session_key": session_key})
    return {d["driver_number"]: d for d in drivers}


# Official face-cropped F1 studio portraits for drivers whose OpenF1 headshot_url
# is missing, returns the gray silhouette fallback, or uses a zoomed-out torso crop.
_HEADSHOT_OVERRIDES: dict[str, str] = {
    "LEC": "https://media.formula1.com/image/upload/c_fill,w_280,h_280,g_face/q_auto/v1740000001/common/f1/2026/ferrari/chalec01/2026ferrarichalec01right.webp",
    "LIN": "https://media.formula1.com/image/upload/c_fill,w_280,h_280,g_face/q_auto/v1740000001/common/f1/2026/racingbulls/arvlin01/2026racingbullsarvlin01right.webp",
    "TSU": "https://media.formula1.com/image/upload/c_fill,w_280,h_280,g_face/q_auto/v1740000001/common/f1/2025/racingbulls/yuktsu01/2025racingbullsyuktsu01right.webp",
}


def _backfill_missing_drivers(drivers: dict[int, dict], needed_nums: set[int]) -> dict[int, dict]:
    """
    Fills in metadata for drivers who scored points earlier in the season
    but didn't participate in the latest session (so they don't appear as 'Driver #N').
    """
    missing = {n for n in needed_nums if n not in drivers or not drivers[n].get("headshot_url")}
    if not missing:
        return drivers

    latest = get_latest_session()
    year = latest.get("year") if latest else None
    if year:
        try:
            sessions = _get("sessions", {"year": year, "session_name": "Race"})
        except Exception:
            sessions = []

        # Scan a few earlier races (from recent to start of season) until missing drivers are resolved
        checked = 0
        for sess in reversed(sessions[:-1]):
            if not missing or checked >= 5:
                break
            checked += 1
            try:
                prev_drivers = get_session_drivers(sess["session_key"])
            except Exception:
                continue
            for num in list(missing):
                if num in prev_drivers:
                    info = prev_drivers[num]
                    if num not in drivers:
                        drivers[num] = info
                    else:
                        merged_info = dict(info)
                        merged_info.update({k: v for k, v in drivers[num].items() if v})
                        drivers[num] = merged_info
                    if drivers[num].get("headshot_url") and drivers[num].get("team_name"):
                        missing.discard(num)

    # Direct OpenF1 lookup for any driver number still missing (e.g. replaced earlier in the season)
    for num in list(missing):
        if num in drivers and drivers[num].get("full_name"):
            continue
        try:
            records = _get("drivers", {"driver_number": num})
        except Exception:
            records = []
        if not records:
            continue
        best = next(
            (r for r in reversed(records) if r.get("full_name") and r.get("headshot_url")),
            next((r for r in reversed(records) if r.get("full_name")), records[-1]),
        )
        if num not in drivers:
            drivers[num] = best
        else:
            merged_info = dict(best)
            merged_info.update({k: v for k, v in drivers[num].items() if v})
            drivers[num] = merged_info

    return drivers


def get_current_driver_standings(session_key="latest") -> list[dict]:
    """
    Returns the driver championship standings as of the latest available race,
    merged with driver name/team/photo/team_colour info and position-change data.
    """
    standings = _get("championship_drivers", {"session_key": session_key})
    if not standings:
        return []

    drivers = get_session_drivers(session_key)
    needed_nums = {s["driver_number"] for s in standings}
    drivers = _backfill_missing_drivers(drivers, needed_nums)

    merged = []
    for s in standings:
        num = s["driver_number"]
        driver_info = drivers.get(num, {})
        code = driver_info.get("name_acronym") or f"#{num}"
        headshot = _HEADSHOT_OVERRIDES.get(code) or _upgrade_headshot_url(driver_info.get("headshot_url"))
        merged.append(
            {
                "position": s["position_current"],
                "position_start": s.get("position_start"),
                "points": s["points_current"],
                "name": _format_driver_name(driver_info.get("full_name"), f"Driver #{num}"),
                "team": driver_info.get("team_name") or "—",
                "team_colour": driver_info.get("team_colour"),
                "code": code,
                "headshot_url": headshot,
            }
        )

    merged.sort(key=lambda d: d["position"])
    return merged


def get_current_team_standings(session_key="latest") -> list[dict]:
    """
    Returns the constructor (team) championship standings as of the latest
    available race, including position_start and team_colour when available.
    """
    standings = _get("championship_teams", {"session_key": session_key})
    team_colors: dict[str, str] = {}
    try:
        drivers = get_session_drivers(session_key)
        for d in drivers.values():
            if d.get("team_name") and d.get("team_colour"):
                team_colors[d["team_name"]] = d["team_colour"]
    except Exception:
        pass

    rows = [
        {
            "position": s["position_current"],
            "position_start": s.get("position_start"),
            "points": s["points_current"],
            "team": s["team_name"],
            "team_colour": team_colors.get(s["team_name"]),
        }
        for s in standings
    ]
    rows.sort(key=lambda d: d["position"])
    return rows


# ---------------------------------------------------------------------
# Track map / fastest lap replay
# ---------------------------------------------------------------------

def get_meetings(year: int) -> list[dict]:
    """Returns every Grand Prix / testing weekend ('meeting') for a given year."""
    meetings = _get("meetings", {"year": year})
    return sorted(meetings, key=lambda m: m.get("date_start", ""))


def get_sessions_for_meeting(meeting_key: int) -> list[dict]:
    """Returns every session (Practice, Qualifying, Race, ...) within a meeting."""
    return _get("sessions", {"meeting_key": meeting_key})


def get_fastest_lap(session_key: int) -> dict | None:
    """Returns the fastest valid lap of a session, across all drivers."""
    laps = _get("laps", {"session_key": session_key})
    valid = [lap for lap in laps if lap.get("lap_duration") and lap.get("date_start")]
    if not valid:
        return None
    return min(valid, key=lambda lap: lap["lap_duration"])


def get_lap_trace(session_key: int, driver_number: int, date_start_iso: str, duration_seconds: float) -> list[dict]:
    """
    Returns the car's (x, y, z) location samples covering one specific lap,
    used to draw/replay the lap on a track map.
    """
    start_iso = date_start_iso.replace("Z", "+00:00")
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = start_dt + timedelta(seconds=duration_seconds + 1)  # small buffer

    # OpenF1 encodes comparison operators directly into the parameter name
    # (e.g. "date>=...", "date<=..."), which requests' params dict can't
    # express, so the query string is built manually here.
    url = (
        f"{BASE_URL}/location?session_key={session_key}&driver_number={driver_number}"
        f"&date>={quote(start_dt.isoformat())}&date<={quote(end_dt.isoformat())}"
    )
    return _get_url(url, timeout=20)


def get_driver_meta_for_year(year: int) -> dict[str, dict]:
    """
    Best-effort lookup of driver photos and team colours for a given year,
    keyed by 3-letter driver code (e.g. "VER"). OpenF1 only covers 2023+,
    so this returns an empty dict for earlier seasons — callers should fall
    back to a generic avatar in that case.

    Checks the Race session of the last few meetings of the year (most
    recent first) until it finds one with driver data, since most drivers
    who raced that season will appear in any of those. Capped to a handful
    of meetings so it stays fast even for a season still in progress.
    """
    if year < 2023:
        return {}

    meetings = get_meetings(year)
    if not meetings:
        return {}

    for meeting in reversed(meetings[-5:]):
        sessions = get_sessions_for_meeting(meeting["meeting_key"])
        race_sessions = [s for s in sessions if s.get("session_name") == "Race"]
        target_sessions = race_sessions or sessions[-1:]

        for session in target_sessions:
            drivers = get_session_drivers(session["session_key"])
            if drivers:
                return {
                    d["name_acronym"]: {
                        "headshot_url": _HEADSHOT_OVERRIDES.get(d["name_acronym"])
                        or _upgrade_headshot_url(d.get("headshot_url")),
                        "team_colour": d.get("team_colour"),
                        "team_name": d.get("team_name"),
                    }
                    for d in drivers.values()
                }
    return {}

def get_lap_telemetry(session_key: int, driver_number: int, date_start_iso: str, duration_seconds: float) -> list[dict]:
    """Returns car_data (speed, throttle, brake, n_gear, rpm) for a single lap."""
    start_iso = date_start_iso.replace("Z", "+00:00")
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = start_dt + timedelta(seconds=duration_seconds + 1)
    url = (
        f"{BASE_URL}/car_data?session_key={session_key}&driver_number={driver_number}"
        f"&date>={quote(start_dt.isoformat())}&date<={quote(end_dt.isoformat())}"
    )
    return _get_url(url, timeout=20)


def get_driver_laps(session_key: int, driver_number: int) -> dict[int, dict]:
    """Returns valid laps keyed by lap_number for a specific driver in a session."""
    laps = _get("laps", {"session_key": session_key, "driver_number": driver_number})
    return {
        int(l["lap_number"]): l
        for l in laps
        if l.get("lap_number") and l.get("lap_duration") and l.get("date_start")
    }


def get_session_laps(session_key: int) -> list[dict]:
    """Returns all laps for a session (used for Race Pace distribution analysis)."""
    return _get("laps", {"session_key": session_key})


def get_driver_fastest_lap(session_key: int, driver_number: int) -> dict | None:
    """Returns the fastest valid lap for a specific driver in a session."""
    laps = _get("laps", {"session_key": session_key, "driver_number": driver_number})
    valid = [lap for lap in laps if lap.get("lap_duration") and lap.get("date_start")]
    if not valid:
        return None
    return min(valid, key=lambda lap: lap["lap_duration"])


def get_session_stints(session_key: int) -> list[dict]:
    """Returns tire stint data (driver_number, compound, lap_start, lap_end)."""
    return _get("stints", {"session_key": session_key})

def get_session_classification(session_key: int) -> list[int]:
    """
    Returns driver_numbers ordered by their final position in the session
    (1st place first). Uses OpenF1's position endpoint.
    """
    positions = _get("position", {"session_key": session_key})
    if not positions:
        return []
    latest_by_driver: dict[int, dict] = {}
    for p in positions:
        d_num = p.get("driver_number")
        if d_num is None:
            continue
        if d_num not in latest_by_driver or p.get("date", "") >= latest_by_driver[d_num].get("date", ""):
            latest_by_driver[d_num] = p
    ordered = sorted(
        latest_by_driver.values(),
        key=lambda x: x.get("position") if x.get("position") is not None else 999,
    )
    return [p["driver_number"] for p in ordered]

def _upgrade_headshot_url(url: str | None) -> str | None:
    """Replaces OpenF1's low-res 1col thumbnail transform with a high-res version."""
    if not url:
        return None
    if ".transform/" in url:
        return url.split(".transform/")[0]
    return url.replace("1col", "4col")