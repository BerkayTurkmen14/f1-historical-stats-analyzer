"""
f1_api.py
---------
A small wrapper around the Jolpica-F1 API (the official successor to Ergast).
Docs: https://github.com/jolpica/jolpica-f1
Base URL: https://api.jolpi.ca/ergast/f1
No API key required, completely free.
"""

import requests
import time
from datetime import date
from functools import lru_cache

BASE_URL = "https://api.jolpi.ca/ergast/f1"
REQUEST_DELAY = 0.3  # small delay between requests to be nice to the API


@lru_cache(maxsize=256)
def _get(endpoint: str, limit: int = 100) -> dict:
    url = f"{BASE_URL}/{endpoint}.json?limit={limit}"
    for attempt in range(3):
        response = requests.get(url, timeout=15)
        if response.status_code == 429:
            time.sleep(1.5 * (attempt + 1))  # Rate limit varsa bekle ve tekrar dene
            continue
        response.raise_for_status()
        time.sleep(REQUEST_DELAY)
        return response.json()["MRData"]
    response.raise_for_status()


def get_driver_standings(season: int) -> list[dict]:
    """Returns the final driver standings for a given season."""
    data = _get(f"{season}/driverStandings")
    standings_lists = data["StandingsTable"]["StandingsLists"]
    if not standings_lists:
        return []
    return standings_lists[0]["DriverStandings"]


def get_constructor_standings(season: int) -> list[dict]:
    """Returns the final constructor standings for a given season."""
    data = _get(f"{season}/constructorStandings")
    standings_lists = data["StandingsTable"]["StandingsLists"]
    if not standings_lists:
        return []
    return standings_lists[0]["ConstructorStandings"]


def get_season_race_results(season: int) -> list[dict]:
    """Returns the results of EVERY race in a season using pagination."""
    races_by_round: dict[str, dict] = {}
    offset = 0
    limit = 100
    while True:
        url = f"{BASE_URL}/{season}/results.json?limit={limit}&offset={offset}"
        response = None
        for attempt in range(3):
            response = requests.get(url, timeout=15)
            if response.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        if response is None or response.status_code != 200:
            break
        data = response.json().get("MRData", {})
        races = data.get("RaceTable", {}).get("Races", [])
        if not races:
            break
        for race in races:
            rnd = race["round"]
            if rnd not in races_by_round:
                races_by_round[rnd] = dict(race)
                races_by_round[rnd]["Results"] = list(race.get("Results", []))
            else:
                races_by_round[rnd]["Results"].extend(race.get("Results", []))
        total = int(data.get("total", 0))
        offset += limit
        if offset >= total:
            break
        time.sleep(0.2)
    return sorted(races_by_round.values(), key=lambda r: int(r["round"]))

def get_driver_points_progression(season: int) -> tuple[list[str], dict[str, list[float]]]:
    """
    Computes each driver's cumulative points after every race in a season.
    Returns: (race_labels, progression)
      race_labels -> ["Round 1", "Round 2", ...]
      progression -> {"VER": [25, 43, 61, ...], "HAM": [...], ...}
    Drivers who joined mid-season (or left early) have their missing rounds
    padded with their last known total, so all lists share the same length.
    """
    races = get_season_race_results(season)
    race_labels = [f"Round {race['round']}" for race in races]
    totals: dict[str, float] = {}
    progression: dict[str, list[float]] = {}

    for race in races:
        race_points = {r["Driver"]["code"]: float(r["points"]) for r in race["Results"]}

        # Update the running total for every driver in this race
        for code, pts in race_points.items():
            totals[code] = totals.get(code, 0.0) + pts

        # Append the current total for every driver seen so far
        for code in totals:
            progression.setdefault(code, []).append(totals[code])

    # Pad progression lists so they all match the number of rounds
    total_rounds = len(race_labels)
    for code, values in progression.items():
        missing = total_rounds - len(values)
        if missing > 0:
            progression[code] = [0.0] * missing + values

    return race_labels, progression


def get_driver_stats_summary(season: int) -> dict[str, dict]:
    """
    Builds a per-driver summary for a season by scanning every race result.
    Returns: {"VER": {"name": "Max Verstappen", "wins": 9, "podiums": 14,
                       "points": 437.0, "races": 22}, ...}
    """
    races = get_season_race_results(season)
    stats: dict[str, dict] = {}

    for race in races:
        for result in race["Results"]:
            code = result["Driver"]["code"]
            name = f"{result['Driver']['givenName']} {result['Driver']['familyName']}"
            points = float(result["points"])
            position = result["position"]

            entry = stats.setdefault(
                code, {"name": name, "wins": 0, "podiums": 0, "points": 0.0, "races": 0}
            )
            entry["races"] += 1
            entry["points"] += points

            if position.isdigit():
                pos = int(position)
                if pos == 1:
                    entry["wins"] += 1
                if pos <= 3:
                    entry["podiums"] += 1

    return stats


def get_season_schedule(season: int) -> list[dict]:
    """Returns the full race calendar for a season (round, race name, circuit, date)."""
    data = _get(str(season))
    return data["RaceTable"]["Races"]


def get_next_race(season: int) -> dict | None:
    """Returns the next race on the calendar that hasn't happened yet, or None if the season is over."""
    schedule = get_season_schedule(season)
    today = date.today().isoformat()
    upcoming = [race for race in schedule if race["date"] >= today]
    return upcoming[0] if upcoming else None


def predict_next_race(season: int) -> tuple[dict | None, list[dict]]:
    """
    A simple, transparent heuristic prediction for the next race's finishing order —
    NOT a statistical model. It combines two signals in equal measure:
      - current championship points (season-long strength)
      - average finishing position over the last 3 completed races (recent form)
    It does not account for track-specific performance, weather, strategy,
    reliability, or anything that happens on the day — treat it as a fun
    "who's in form right now" indicator, not a forecast.

    Returns: (next_race, predicted_rows) where predicted_rows is sorted best-to-worst
    and each row has: code, name, team, points, avg_recent_finish, predicted_position.
    """
    next_race = get_next_race(season)
    if next_race is None:
        return None, []

    standings = get_driver_standings(season)
    if not standings:
        return next_race, []

    races = get_season_race_results(season)
    recent_races = races[-3:]

    recent_finishes: dict[str, list[int]] = {}
    for race in recent_races:
        for result in race["Results"]:
            code = result["Driver"]["code"]
            position = result["position"]
            if position.isdigit():
                recent_finishes.setdefault(code, []).append(int(position))

    max_points = max((float(s["points"]) for s in standings), default=1.0) or 1.0

    rows = []
    for s in standings:
        code = s["Driver"]["code"]
        name = f"{s['Driver']['givenName']} {s['Driver']['familyName']}"
        team = s["Constructors"][0]["name"] if s.get("Constructors") else ""
        points = float(s["points"])

        finishes = recent_finishes.get(code, [])
        avg_recent = sum(finishes) / len(finishes) if finishes else None

        points_score = points / max_points
        # No recent-form data (e.g. brand-new driver) gets a neutral middling score
        form_score = max(0.0, (21 - avg_recent) / 20) if avg_recent is not None else 0.4

        rows.append(
            {
                "code": code,
                "name": name,
                "team": team,
                "points": points,
                "avg_recent_finish": round(avg_recent, 1) if avg_recent is not None else None,
                "score": 0.5 * points_score + 0.5 * form_score,
            }
        )

    rows.sort(key=lambda r: r["score"], reverse=True)
    for i, row in enumerate(rows, start=1):
        row["predicted_position"] = i

    return next_race, rows

def get_driver_career_stats(driver_id: str) -> list[dict]:
    """
    Fetches ALL career results for a driver via Jolpica-F1 using pagination
    (since the API caps each response at 100 results) and aggregates by season.
    """
    all_races = []
    offset = 0
    limit = 100
    while True:
        url = f"{BASE_URL}/drivers/{driver_id}/results.json?limit={limit}&offset={offset}"
        response = None
        for attempt in range(3):
            response = requests.get(url, timeout=15)
            if response.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        if response is None or response.status_code != 200:
            break
        data = response.json().get("MRData", {})
        races = data.get("RaceTable", {}).get("Races", [])
        if not races:
            break
        all_races.extend(races)
        total = int(data.get("total", 0))
        offset += limit
        if offset >= total:
            break
        time.sleep(0.25)

    by_season: dict[int, dict] = {}
    for race in all_races:
        season = int(race["season"])
        results = race.get("Results", [])
        if not results:
            continue
        r = results[0]
        team = r["Constructor"]["name"] if r.get("Constructor") else "Unknown"
        pts = float(r.get("points", 0))
        pos = r.get("position", "")

        entry = by_season.setdefault(
            season, {"season": season, "points": 0.0, "wins": 0, "podiums": 0, "races": 0, "team": team}
        )
        entry["points"] += pts
        entry["races"] += 1
        entry["team"] = team
        if pos.isdigit():
            p = int(pos)
            if p == 1:
                entry["wins"] += 1
            if p <= 3:
                entry["podiums"] += 1

    return sorted(by_season.values(), key=lambda x: x["season"])

WORLD_TITLES = {
    "hamilton": 7,
    "michael_schumacher": 7,
    "fangio": 5,
    "prost": 4,
    "vettel": 4,
    "max_verstappen": 4,
    "brabham": 3,
    "stewart": 3,
    "lauda": 3,
    "piquet": 3,
    "senna": 3,
    "ascari": 2,
    "jim_clark": 2,
    "graham_hill": 2,
    "fittipaldi": 2,
    "hakkinen": 2,
    "alonso": 2,
    "antonelli": 1,
    "norris": 1,
    "farina": 1,
    "hawthorn": 1,
    "phil_hill": 1,
    "surtees": 1,
    "hulme": 1,
    "rindt": 1,
    "hunt": 1,
    "mario_andretti": 1,
    "scheckter": 1,
    "jones": 1,
    "keke_rosberg": 1,
    "mansell": 1,
    "damon_hill": 1,
    "villeneuve": 1,
    "raikkonen": 1,
    "button": 1,
    "rosberg": 1,
}


def get_driver_world_titles(driver_id: str) -> int:
    """Returns F1 World Championships count immediately without hitting rate limits."""
    return WORLD_TITLES.get(driver_id, 0)

CHAMPIONSHIP_YEARS = {
    "hamilton": {2008, 2014, 2015, 2017, 2018, 2019, 2020},
    "max_verstappen": {2021, 2022, 2023, 2024},
    "alonso": {2005, 2006},
    "norris": {2025},
    "antonelli": {2026},
    "vettel": {2010, 2011, 2012, 2013},
    "rosberg": {2016},
    "button": {2009},
    "raikkonen": {2007},
}


def get_driver_championship_years(driver_id: str) -> set[int]:
    """Returns the set of seasons in which the driver won the World Championship."""
    return CHAMPIONSHIP_YEARS.get(driver_id, set())

DRIVER_BIOS = {
    "hamilton": (
        "Lewis Hamilton is one of the most successful drivers in Formula 1 history with "
        "7 World Championships (2008, 2014, 2015, 2017–2020). After starting his career at "
        "McLaren, he dominated the hybrid era with Mercedes before joining Ferrari in 2025."
    ),
    "max_verstappen": (
        "Max Verstappen won 4 consecutive World Championships (2021–2024) with Red Bull Racing, "
        "delivering one of the most dominant runs of the modern era. He is known for his "
        "aggressive overtaking style and exceptional wet-weather pace."
    ),
    "alonso": (
        "Fernando Alonso won 2 World Championships with Renault (2005, 2006) and has competed "
        "for Ferrari, McLaren, Alpine, and Aston Martin across one of the longest and most "
        "versatile careers in Formula 1 history."
    ),
    "leclerc": (
        "Charles Leclerc is a Monegasque driver developed through the Ferrari Driver Academy. "
        "He stands out for his one-lap qualifying pace and strong performances on street "
        "circuits like Monaco."
    ),
    "norris": (
        "Lando Norris rose through McLaren's junior program to lead the team back to the top, "
        "winning his maiden World Championship in 2025. He is praised for his consistent race "
        "pace and tire management."
    ),
    "piastri": (
        "Oscar Piastri joined McLaren after winning back-to-back junior titles. Known for his "
        "calm composure and sharp racecraft, the Australian driver quickly established himself "
        "among the strongest competitors on the grid."
    ),
    "russell": (
        "George Russell earned his seat at Mercedes after impressing with Williams and became "
        "one of the team's leading drivers. He is particularly known for his consistency in qualifying."
    ),
    "antonelli": (
        "Andrea Kimi Antonelli is an Italian talent developed in the Mercedes junior program. "
        "Despite his young age, his raw pace and 2026 title campaign have placed him among "
        "Formula 1's brightest next-generation stars."
    ),
    "sainz": (
        "Carlos Sainz Jr. has raced for Toro Rosso, Renault, McLaren, and Ferrari, proving "
        "highly adaptable in every environment. He is known for his strategic race awareness "
        "and reliable points scoring."
    ),
}


def get_driver_bio(driver_id: str, driver_name: str, career: list[dict]) -> str:
    """Returns a short English bio for well-known drivers, or builds a dynamic summary fallback."""
    if driver_id in DRIVER_BIOS:
        return DRIVER_BIOS[driver_id]

    if not career:
        return f"No career summary available for {driver_name}."

    first_year = career[0]["season"]
    last_year = career[-1]["season"]
    total_wins = sum(r.get("wins", 0) for r in career)
    total_pts = sum(r.get("points", 0.0) for r in career)
    latest_team = career[-1].get("team", "Unknown Team")
    return (
        f"{driver_name} competed across {len(career)} seasons between {first_year} and {last_year}. "
        f"Over that span, the driver scored {total_pts:.0f} points and {total_wins} race wins, "
        f"most recently driving for {latest_team}."
    )