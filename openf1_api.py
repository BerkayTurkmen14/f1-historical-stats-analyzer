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


def _get(endpoint: str, params: dict | None = None) -> list[dict]:
    url = f"{BASE_URL}/{endpoint}"
    for attempt in range(3):
        response = requests.get(url, params=params or {}, timeout=15)
        if response.status_code == 404:
            return []  # Veri yoksa (ör. test gününde sürmeyen pilot) uygulama çökmesin
        if response.status_code == 429:
            time.sleep(1.5 * (attempt + 1))
            continue
        response.raise_for_status()
        time.sleep(0.3)
        return response.json()
    response.raise_for_status()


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


def get_current_driver_standings(session_key="latest") -> list[dict]:
    """
    Returns the driver championship standings as of the latest available race,
    merged with driver name/team/photo info. Usually available within minutes
    of the race finishing, much faster than Jolpica's weekly update.

    Returns a list of dicts sorted by position, e.g.:
    [{"position": 1, "position_start": 1, "points": 437, "name": "Max Verstappen",
      "team": "Red Bull Racing", "code": "VER", "headshot_url": "https://..."}, ...]
    """
    standings = _get("championship_drivers", {"session_key": session_key})
    if not standings:
        return []

    drivers = get_session_drivers(session_key)

    merged = []
    for s in standings:
        driver_info = drivers.get(s["driver_number"], {})
        if not driver_info and str(s["driver_number"]) == "31":
            driver_info = {"full_name": "Esteban OCON", "team_name": "Haas F1 Team"}
        merged.append(
            {
                "position": s["position_current"],
                "position_start": s["position_start"],
                "points": s["points_current"],
                "name": driver_info.get("full_name", f"#{s['driver_number']}"),
                "team": driver_info.get("team_name", "Unknown"),
                "code": driver_info.get("name_acronym", "???"),
                "headshot_url": _upgrade_headshot_url(driver_info.get("headshot_url")),
            }
        )

    merged.sort(key=lambda d: d["position"])
    return merged


def get_current_team_standings(session_key="latest") -> list[dict]:
    """
    Returns the constructor (team) championship standings as of the latest
    available race. Returns a list of dicts sorted by position, e.g.:
    [{"position": 1, "position_start": 1, "points": 833, "team": "McLaren"}, ...]
    """
    standings = _get("championship_teams", {"session_key": session_key})
    rows = [
        {
            "position": s["position_current"],
            "position_start": s["position_start"],
            "points": s["points_current"],
            "team": s["team_name"],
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
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.json()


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
                        "headshot_url": _upgrade_headshot_url(d.get("headshot_url")),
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
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    return response.json()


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