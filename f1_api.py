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
from urllib.parse import unquote

BASE_URL = "https://api.jolpi.ca/ergast/f1"
REQUEST_DELAY = 0.25  # small delay between requests to be nice to the API

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "F1-Historical-Stats-Analyzer/2.0"})

_WIKI_SESSION = requests.Session()
_WIKI_SESSION.headers.update(
    {"User-Agent": "F1-Historical-Stats-Analyzer/2.0 (https://github.com/f1-stats-analyzer)"}
)


def _request_mrdata(url: str, timeout: int = 15) -> dict:
    """Fetches a Jolpica-F1 JSON URL with retry & backoff on 429/5xx."""
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            response = _SESSION.get(url, timeout=timeout)
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 1.5 * (attempt + 1)
                time.sleep(min(wait, 8.0))
                continue
            if 500 <= response.status_code < 600:
                time.sleep(1.0 * (attempt + 1))
                continue
            response.raise_for_status()
            time.sleep(REQUEST_DELAY)
            return response.json().get("MRData", {})
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(1.0 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise requests.HTTPError(f"Failed to fetch {url} after retries")


@lru_cache(maxsize=256)
def _get(endpoint: str, limit: int = 100) -> dict:
    url = f"{BASE_URL}/{endpoint}.json?limit={limit}"
    return _request_mrdata(url)


def get_driver_standings(season: int) -> list[dict]:
    """Returns the final driver standings for a given season."""
    data = _get(f"{season}/driverStandings")
    standings_lists = data.get("StandingsTable", {}).get("StandingsLists", [])
    if not standings_lists:
        return []
    return standings_lists[0]["DriverStandings"]


def get_constructor_standings(season: int) -> list[dict]:
    """Returns the final constructor standings for a given season."""
    data = _get(f"{season}/constructorStandings")
    standings_lists = data.get("StandingsTable", {}).get("StandingsLists", [])
    if not standings_lists:
        return []
    return standings_lists[0]["ConstructorStandings"]


@lru_cache(maxsize=64)
def _get_season_race_results_cached(season: int) -> tuple[dict, ...]:
    """Cached paginated fetch of every race result in a season."""
    races_by_round: dict[str, dict] = {}
    offset = 0
    limit = 100
    while True:
        url = f"{BASE_URL}/{season}/results.json?limit={limit}&offset={offset}"
        data = _request_mrdata(url)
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
    return tuple(sorted(races_by_round.values(), key=lambda r: int(r["round"])))


def get_season_race_results(season: int) -> list[dict]:
    """Returns the results of EVERY race in a season using pagination (cached)."""
    return list(_get_season_race_results_cached(season))


@lru_cache(maxsize=32)
def _get_season_qualifying_cached(season: int) -> tuple[dict, ...]:
    """Cached paginated fetch of qualifying results for a season (returns empty tuple if unavailable)."""
    races_by_round: dict[str, dict] = {}
    offset = 0
    limit = 100
    while True:
        url = f"{BASE_URL}/{season}/qualifying.json?limit={limit}&offset={offset}"
        try:
            data = _request_mrdata(url)
        except Exception:
            break
        races = data.get("RaceTable", {}).get("Races", [])
        if not races:
            break
        for race in races:
            rnd = race["round"]
            if rnd not in races_by_round:
                races_by_round[rnd] = dict(race)
                races_by_round[rnd]["QualifyingResults"] = list(race.get("QualifyingResults", []))
            else:
                races_by_round[rnd]["QualifyingResults"].extend(race.get("QualifyingResults", []))
        total = int(data.get("total", 0))
        offset += limit
        if offset >= total:
            break
    return tuple(sorted(races_by_round.values(), key=lambda r: int(r["round"])))


def get_season_h2h_duel(season: int, code1: str, code2: str) -> dict:
    """
    Computes a concise season head-to-head duel between two drivers:
      - Qualifying H2H (uses true qualifying order, falls back to grid for older eras)
      - Race Finish H2H (across shared rounds)
      - Avg Grid -> Finish gain/loss
      - Fastest Laps count
    """
    races = get_season_race_results(season)
    quali_races = _get_season_qualifying_cached(season)

    quali_1 = quali_2 = 0
    quali_source = "Qualifying"

    if quali_races:
        for qr in quali_races:
            q_map = {}
            for res in qr.get("QualifyingResults", []):
                c = res.get("Driver", {}).get("code")
                p = res.get("position")
                if c and p and str(p).isdigit():
                    q_map[c] = int(p)
            if code1 in q_map and code2 in q_map:
                if q_map[code1] < q_map[code2]:
                    quali_1 += 1
                elif q_map[code2] < q_map[code1]:
                    quali_2 += 1
    else:
        quali_source = "Grid"

    race_1 = race_2 = 0
    fl_1 = fl_2 = 0
    gains_1: list[int] = []
    gains_2: list[int] = []
    shared_races = 0

    for race in races:
        r_map = {}
        g_map = {}
        for res in race.get("Results", []):
            c = res.get("Driver", {}).get("code")
            if not c:
                continue
            p = res.get("position")
            g = res.get("grid")
            if p and str(p).isdigit():
                r_map[c] = int(p)
            if g and str(g).isdigit() and int(g) > 0:
                g_map[c] = int(g)
            if res.get("FastestLap", {}).get("rank") == "1":
                if c == code1:
                    fl_1 += 1
                elif c == code2:
                    fl_2 += 1

        if code1 in r_map and code1 in g_map:
            gains_1.append(g_map[code1] - r_map[code1])
        if code2 in r_map and code2 in g_map:
            gains_2.append(g_map[code2] - r_map[code2])

        if code1 in r_map and code2 in r_map:
            shared_races += 1
            if r_map[code1] < r_map[code2]:
                race_1 += 1
            elif r_map[code2] < r_map[code1]:
                race_2 += 1

        if quali_source == "Grid" and code1 in g_map and code2 in g_map:
            if g_map[code1] < g_map[code2]:
                quali_1 += 1
            elif g_map[code2] < g_map[code1]:
                quali_2 += 1

    return {
        "quali_1": quali_1,
        "quali_2": quali_2,
        "quali_source": quali_source,
        "race_1": race_1,
        "race_2": race_2,
        "avg_gain_1": round(sum(gains_1) / len(gains_1), 2) if gains_1 else 0.0,
        "avg_gain_2": round(sum(gains_2) / len(gains_2), 2) if gains_2 else 0.0,
        "fastest_laps_1": fl_1,
        "fastest_laps_2": fl_2,
        "shared_races": shared_races,
    }


def get_constructor_stats_summary(season: int) -> dict[str, dict]:
    """
    Aggregates per-constructor season stats (wins, podiums, 1-2 finishes, points,
    races, and driver lineup) keyed by constructor name.
    """
    races = get_season_race_results(season)
    standings = get_constructor_standings(season)
    official_pts = {s["Constructor"]["name"]: float(s.get("points", 0) or 0) for s in standings}
    stats: dict[str, dict] = {}

    for race in races:
        per_team_positions: dict[str, list[int]] = {}
        for res in race.get("Results", []):
            cname = res.get("Constructor", {}).get("name")
            if not cname:
                continue
            entry = stats.setdefault(
                cname,
                {
                    "name": cname,
                    "wins": 0,
                    "podiums": 0,
                    "one_twos": 0,
                    "points": 0.0,
                    "races": 0,
                    "drivers": [],
                },
            )
            entry["points"] += float(res.get("points", 0) or 0)
            drv = res.get("Driver", {})
            d_lbl = drv.get("code") or drv.get("familyName", "")
            if d_lbl and d_lbl not in entry["drivers"]:
                entry["drivers"].append(d_lbl)
            pos = str(res.get("position", ""))
            if pos.isdigit():
                p = int(pos)
                per_team_positions.setdefault(cname, []).append(p)
                if p == 1:
                    entry["wins"] += 1
                if p <= 3:
                    entry["podiums"] += 1

        for cname, plist in per_team_positions.items():
            stats[cname]["races"] += 1
            if 1 in plist and 2 in plist:
                stats[cname]["one_twos"] += 1

    # Prefer official standings total points (includes Sprint points in modern eras)
    for cname, entry in stats.items():
        if cname in official_pts and official_pts[cname] > 0:
            entry["points"] = official_pts[cname]

    return stats


def get_constructor_cumulative_points(season: int) -> dict[str, list[tuple[int, float, str]]]:
    """Returns per-constructor cumulative GP points as [(round, cumulative_pts, race_name), ...]."""
    races = get_season_race_results(season)
    totals: dict[str, float] = {}
    cumulative: dict[str, list[tuple[int, float, str]]] = {}

    for race in races:
        rnd = int(race["round"])
        r_name = race["raceName"]
        round_pts: dict[str, float] = {}
        for res in race.get("Results", []):
            cname = res.get("Constructor", {}).get("name")
            if cname:
                round_pts[cname] = round_pts.get(cname, 0.0) + float(res.get("points", 0) or 0)
        for cname, pts in round_pts.items():
            totals[cname] = totals.get(cname, 0.0) + pts
        for cname in totals:
            cumulative.setdefault(cname, []).append((rnd, totals[cname], r_name))

    return cumulative


def get_season_positions(season: int) -> dict[str, list[tuple[int, int, str]]]:
    """Returns per-driver finishing positions as [(round, pos, race_name), ...]."""
    races = get_season_race_results(season)
    positions: dict[str, list[tuple[int, int, str]]] = {}
    for race in races:
        rnd = int(race["round"])
        r_name = race["raceName"]
        for res in race.get("Results", []):
            code = res.get("Driver", {}).get("code")
            pos = res.get("position")
            if code and pos and str(pos).isdigit():
                positions.setdefault(code, []).append((rnd, int(pos), r_name))
    return positions


def get_season_cumulative_points(season: int) -> dict[str, list[tuple[int, float, str]]]:
    """Returns per-driver cumulative GP points as [(round, cumulative_pts, race_name), ...]."""
    races = get_season_race_results(season)
    raw_pts: dict[str, list[tuple[int, float, str]]] = {}
    for race in races:
        rnd = int(race["round"])
        r_name = race["raceName"]
        for res in race.get("Results", []):
            code = res.get("Driver", {}).get("code")
            pts = float(res.get("points", 0) or 0)
            if code:
                raw_pts.setdefault(code, []).append((rnd, pts, r_name))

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
        race_points = {
            r["Driver"]["code"]: float(r["points"])
            for r in race["Results"]
            if "code" in r.get("Driver", {})
        }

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
    Includes wins, podiums, top5 finishes, DNFs, best finish, team, points, and races.
    """
    races = get_season_race_results(season)
    stats: dict[str, dict] = {}

    for race in races:
        for result in race["Results"]:
            driver = result.get("Driver", {})
            code = driver.get("code")
            if not code:
                continue
            name = f"{driver.get('givenName', '')} {driver.get('familyName', '')}".strip()
            team = result.get("Constructor", {}).get("name", "")
            points = float(result.get("points", 0) or 0)
            position = str(result.get("position", ""))
            pos_text = str(result.get("positionText", ""))
            status = str(result.get("status", ""))

            entry = stats.setdefault(
                code,
                {
                    "name": name,
                    "team": team,
                    "wins": 0,
                    "podiums": 0,
                    "top5": 0,
                    "dnfs": 0,
                    "points": 0.0,
                    "races": 0,
                    "best_finish": None,
                },
            )
            entry["races"] += 1
            entry["points"] += points
            if team:
                entry["team"] = team

            # Classify whether the driver finished the race (Finished or lapped)
            if status:
                finished = (status == "Finished" or status.startswith("+") or "Lap" in status) and pos_text.isdigit()
            else:
                finished = pos_text.isdigit()
            if not finished:
                entry["dnfs"] += 1

            if position.isdigit():
                pos = int(position)
                if entry["best_finish"] is None or pos < entry["best_finish"]:
                    entry["best_finish"] = pos
                if pos == 1:
                    entry["wins"] += 1
                if pos <= 3:
                    entry["podiums"] += 1
                if pos <= 5:
                    entry["top5"] += 1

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
        data = _request_mrdata(url)
        races = data.get("RaceTable", {}).get("Races", [])
        if not races:
            break
        all_races.extend(races)
        total = int(data.get("total", 0))
        offset += limit
        if offset >= total:
            break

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

@lru_cache(maxsize=1)
def _get_all_drivers_cached() -> tuple[dict, ...]:
    """Fetches every F1 driver in history (1950–present) from Jolpica-F1."""
    all_drivers: list[dict] = []
    offset = 0
    limit = 100
    while True:
        url = f"{BASE_URL}/drivers.json?limit={limit}&offset={offset}"
        data = _request_mrdata(url)
        drivers = data.get("DriverTable", {}).get("Drivers", [])
        if not drivers:
            break
        all_drivers.extend(drivers)
        total = int(data.get("total", 0))
        offset += limit
        if offset >= total:
            break
    all_drivers.sort(key=lambda d: (d.get("familyName", ""), d.get("givenName", "")))
    return tuple(all_drivers)


def get_all_drivers() -> list[dict]:
    """Returns all Formula 1 drivers from 1950 to present (cached)."""
    return list(_get_all_drivers_cached())


F1_LEGENDS = {
    "Michael Schumacher": "michael_schumacher",
    "Ayrton Senna": "senna",
    "Alain Prost": "prost",
    "Sebastian Vettel": "vettel",
    "Juan Manuel Fangio": "fangio",
    "Niki Lauda": "lauda",
    "Jim Clark": "clark",
    "Jackie Stewart": "stewart",
    "Mika Häkkinen": "hakkinen",
    "Kimi Räikkönen": "raikkonen",
    "Nigel Mansell": "mansell",
    "Nelson Piquet": "piquet",
    "Emerson Fittipaldi": "fittipaldi",
    "Jenson Button": "button",
    "Nico Rosberg": "rosberg",
    "Damon Hill": "damon_hill",
    "Jacques Villeneuve": "villeneuve",
    "Gilles Villeneuve": "gilles_villeneuve",
    "Mario Andretti": "mario_andretti",
    "James Hunt": "hunt",
    "Alberto Ascari": "ascari",
    "Jack Brabham": "brabham",
    "Graham Hill": "hill",
    "Daniel Ricciardo": "ricciardo",
    "Felipe Massa": "massa",
    "Rubens Barrichello": "barrichello",
}

DRIVER_WIKI_TITLES = {
    "michael_schumacher": "Michael_Schumacher",
    "senna": "Ayrton_Senna",
    "prost": "Alain_Prost",
    "vettel": "Sebastian_Vettel",
    "fangio": "Juan_Manuel_Fangio",
    "lauda": "Niki_Lauda",
    "clark": "Jim_Clark",
    "stewart": "Jackie_Stewart",
    "hakkinen": "Mika_Häkkinen",
    "raikkonen": "Kimi_Räikkönen",
    "mansell": "Nigel_Mansell",
    "piquet": "Nelson_Piquet",
    "fittipaldi": "Emerson_Fittipaldi",
    "button": "Jenson_Button",
    "rosberg": "Nico_Rosberg",
    "damon_hill": "Damon_Hill",
    "villeneuve": "Jacques_Villeneuve",
    "gilles_villeneuve": "Gilles_Villeneuve",
    "mario_andretti": "Mario_Andretti",
    "hunt": "James_Hunt",
    "ascari": "Alberto_Ascari",
    "brabham": "Jack_Brabham",
    "hill": "Graham_Hill",
    "ricciardo": "Daniel_Ricciardo",
    "massa": "Felipe_Massa",
    "barrichello": "Rubens_Barrichello",
    "hamilton": "Lewis_Hamilton",
    "max_verstappen": "Max_Verstappen",
    "alonso": "Fernando_Alonso",
    "leclerc": "Charles_Leclerc",
    "norris": "Lando_Norris",
    "piastri": "Oscar_Piastri",
    "russell": "George_Russell_(racing_driver)",
    "antonelli": "Kimi_Antonelli",
    "sainz": "Carlos_Sainz_Jr.",
    "bottas": "Valtteri_Bottas",
    "perez": "Sergio_Pérez",
    "ocon": "Esteban_Ocon",
    "gasly": "Pierre_Gasly",
    "albon": "Alexander_Albon",
    "stroll": "Lance_Stroll",
    "hulkenberg": "Nico_Hülkenberg",
    "tsunoda": "Yuki_Tsunoda",
    "bearman": "Oliver_Bearman",
    "lawson": "Liam_Lawson",
    "hadjar": "Isack_Hadjar",
    "bortoleto": "Gabriel_Bortoleto",
    "colapinto": "Franco_Colapinto",
}


_HOF_BASE = (
    "https://media.formula1.com/image/upload/"
    "c_fill,g_face,w_480,h_480/q_auto/v1740000001/"
    "fom-website/manual/Hall%20of%20Fame%202024"
)
_F1_STUDIO_BASE = "https://media.formula1.com/content/dam/fom-website/drivers"

# Curated official Formula 1 studio race-suit headshots & official F1 Hall of Fame racing portraits
OFFICIAL_F1_PORTRAITS = {
    # Official Formula 1 race-suit studio headshots (retired / recent modern drivers)
    "vettel": f"{_F1_STUDIO_BASE}/S/SEBVET01_Sebastian_Vettel/sebvet01.png",
    "raikkonen": f"{_F1_STUDIO_BASE}/K/KIMRAI01_Kimi_Raikkonen/kimrai01.png",
    "ricciardo": f"{_F1_STUDIO_BASE}/D/DANRIC01_Daniel_Ricciardo/danric01.png",
    "bottas": f"{_F1_STUDIO_BASE}/V/VALBOT01_Valtteri_Bottas/valbot01.png",
    "perez": f"{_F1_STUDIO_BASE}/S/SERPER01_Sergio_Perez/serper01.png",
    "magnussen": f"{_F1_STUDIO_BASE}/K/KEVMAG01_Kevin_Magnussen/kevmag01.png",
    "grosjean": f"{_F1_STUDIO_BASE}/R/ROMGRO01_Romain_Grosjean/romgro01.png",
    "kvyat": f"{_F1_STUDIO_BASE}/D/DANKVY01_Daniil_Kvyat/dankvy01.png",
    "mick_schumacher": f"{_F1_STUDIO_BASE}/M/MICSCH02_Mick_Schumacher/micsch02.png",
    "zhou": f"{_F1_STUDIO_BASE}/G/GUAZHO01_Guanyu_Zhou/guazho01.png",
    "latifi": f"{_F1_STUDIO_BASE}/N/NICLAF01_Nicholas_Latifi/niclaf01.png",
    "giovinazzi": f"{_F1_STUDIO_BASE}/A/ANTGIO01_Antonio_Giovinazzi/antgio01.png",
    "sargeant": f"{_F1_STUDIO_BASE}/L/LOGSAR01_Logan_Sargeant/logsar01.png",
    "kubica": f"{_F1_STUDIO_BASE}/R/ROBKUB01_Robert_Kubica/robkub01.png",
    # Official Formula 1 Hall of Fame racing portraits (1950–2016 World Champions)
    "farina": f"{_HOF_BASE}/GettyImages-856948472.webp",
    "fangio": f"{_HOF_BASE}/GettyImages-827612408.webp",
    "ascari": f"{_HOF_BASE}/GettyImages-106501211.webp",
    "hawthorn": f"{_HOF_BASE}/GettyImages-1068321752.webp",
    "brabham": f"{_HOF_BASE}/GettyImages-3323162.webp",
    "phil_hill": f"{_HOF_BASE}/GettyImages-71183243.webp",
    "hill": f"{_HOF_BASE}/GettyImages-864209082.webp",
    "clark": f"{_HOF_BASE}/GettyImages-1328924500.webp",
    "surtees": f"{_HOF_BASE}/GettyImages-3072443.webp",
    "hulme": f"{_HOF_BASE}/GettyImages-1063718326.webp",
    "stewart": f"{_HOF_BASE}/GettyImages-1443308803.webp",
    "rindt": f"{_HOF_BASE}/GettyImages-831631668.webp",
    "fittipaldi": f"{_HOF_BASE}/GettyImages-1189103543.webp",
    "lauda": f"{_HOF_BASE}/GettyImages-525577811.webp",
    "hunt": f"{_HOF_BASE}/GettyImages-827647160.webp",
    "mario_andretti": f"{_HOF_BASE}/GettyImages-851859388.webp",
    "scheckter": f"{_HOF_BASE}/GettyImages-79750356.webp",
    "jones": f"{_HOF_BASE}/GettyImages-868507192.webp",
    "piquet": f"{_HOF_BASE}/GettyImages-1066217104.webp",
    "keke_rosberg": f"{_HOF_BASE}/GettyImages-464497739.webp",
    "prost": f"{_HOF_BASE}/GettyImages-537112453.webp",
    "senna": f"{_HOF_BASE}/GettyImages-659224375.webp",
    "mansell": f"{_HOF_BASE}/GettyImages-865701928.webp",
    "michael_schumacher": f"{_HOF_BASE}/GettyImages-72220757.webp",
    "damon_hill": f"{_HOF_BASE}/GettyImages-868558648.webp",
    "villeneuve": f"{_HOF_BASE}/GettyImages-52918273.webp",
    "hakkinen": f"{_HOF_BASE}/GettyImages-647968497.webp",
    "button": f"{_HOF_BASE}/GettyImages-91979303.webp",
    "rosberg": f"{_HOF_BASE}/GettyImages-607523452.webp",
}


_F1_LOGO_BASE = "https://media.formula1.com/image/upload/c_fit,w_180,h_180/q_auto/v1740000001/common/f1"

OFFICIAL_TEAM_LOGOS = {
    "Mercedes": f"{_F1_LOGO_BASE}/2026/mercedes/2026mercedeslogowhite.webp",
    "Ferrari": f"{_F1_LOGO_BASE}/2026/ferrari/2026ferrarilogowhite.webp",
    "Red Bull": f"{_F1_LOGO_BASE}/2026/redbullracing/2026redbullracinglogowhite.webp",
    "Red Bull Racing": f"{_F1_LOGO_BASE}/2026/redbullracing/2026redbullracinglogowhite.webp",
    "McLaren": f"{_F1_LOGO_BASE}/2026/mclaren/2026mclarenlogowhite.webp",
    "Aston Martin": f"{_F1_LOGO_BASE}/2026/astonmartin/2026astonmartinlogowhite.webp",
    "Alpine": f"{_F1_LOGO_BASE}/2026/alpine/2026alpinelogowhite.webp",
    "Alpine F1 Team": f"{_F1_LOGO_BASE}/2026/alpine/2026alpinelogowhite.webp",
    "Williams": f"{_F1_LOGO_BASE}/2026/williams/2026williamslogowhite.webp",
    "Haas F1 Team": f"{_F1_LOGO_BASE}/2026/haasf1team/2026haasf1teamlogowhite.webp",
    "Haas": f"{_F1_LOGO_BASE}/2026/haasf1team/2026haasf1teamlogowhite.webp",
    "Racing Bulls": f"{_F1_LOGO_BASE}/2026/racingbulls/2026racingbullslogowhite.webp",
    "RB F1 Team": f"{_F1_LOGO_BASE}/2026/racingbulls/2026racingbullslogowhite.webp",
    "Audi": f"{_F1_LOGO_BASE}/2026/audi/2026audilogowhite.webp",
    "Cadillac": f"{_F1_LOGO_BASE}/2026/cadillac/2026cadillaclogowhite.webp",
    "Kick Sauber": f"{_F1_LOGO_BASE}/2025/kicksauber/2025kicksauberlogowhite.webp",
    "Sauber": f"{_F1_LOGO_BASE}/2025/kicksauber/2025kicksauberlogowhite.webp",
}


def get_constructor_logo(team_name: str) -> str | None:
    """Returns the official Formula 1 white team emblem URL when available."""
    if not team_name:
        return None
    if team_name in OFFICIAL_TEAM_LOGOS:
        return OFFICIAL_TEAM_LOGOS[team_name]
    low = team_name.lower()
    for key, url in OFFICIAL_TEAM_LOGOS.items():
        if key.lower() in low or low in key.lower():
            return url
    return None


@lru_cache(maxsize=512)
def get_driver_wiki_photo(
    driver_id: str,
    wiki_url: str | None = None,
    driver_name: str | None = None,
) -> str | None:
    """
    Returns an official Formula 1 studio headshot or Hall of Fame racing portrait
    when available, falling back to Wikimedia Commons for other historic drivers.
    """
    if driver_id in OFFICIAL_F1_PORTRAITS:
        return OFFICIAL_F1_PORTRAITS[driver_id]

    title: str | None = None
    if wiki_url and "/wiki/" in wiki_url:
        title = unquote(wiki_url.split("/wiki/")[-1].split("#")[0])
    elif driver_id in DRIVER_WIKI_TITLES:
        title = DRIVER_WIKI_TITLES[driver_id]
    else:
        try:
            data = _request_mrdata(f"{BASE_URL}/drivers/{driver_id}.json", timeout=10)
            drvs = data.get("DriverTable", {}).get("Drivers", [])
            if drvs and drvs[0].get("url") and "/wiki/" in drvs[0]["url"]:
                title = unquote(drvs[0]["url"].split("/wiki/")[-1].split("#")[0])
        except Exception:
            pass
    if not title and driver_name:
        title = driver_name.replace(" ", "_")
    if not title:
        return None

    try:
        resp = _WIKI_SESSION.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "titles": title,
                "prop": "pageimages",
                "pithumbsize": 600,
                "redirects": 1,
                "format": "json",
            },
            timeout=10,
        )
        if resp.status_code != 200:
            return None
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            thumb = page.get("thumbnail", {}).get("source")
            if thumb:
                return thumb
    except Exception:
        return None
    return None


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
    "clark": 2,
    "hill": 2,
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
    "farina": {1950},
    "fangio": {1951, 1954, 1955, 1956, 1957},
    "ascari": {1952, 1953},
    "hawthorn": {1958},
    "brabham": {1959, 1960, 1966},
    "phil_hill": {1961},
    "hill": {1962, 1968},
    "clark": {1963, 1965},
    "surtees": {1964},
    "hulme": {1967},
    "stewart": {1969, 1971, 1973},
    "rindt": {1970},
    "fittipaldi": {1972, 1974},
    "lauda": {1975, 1977, 1984},
    "hunt": {1976},
    "mario_andretti": {1978},
    "scheckter": {1979},
    "jones": {1980},
    "piquet": {1981, 1983, 1987},
    "keke_rosberg": {1982},
    "prost": {1985, 1986, 1989, 1993},
    "senna": {1988, 1990, 1991},
    "mansell": {1992},
    "michael_schumacher": {1994, 1995, 2000, 2001, 2002, 2003, 2004},
    "damon_hill": {1996},
    "villeneuve": {1997},
    "hakkinen": {1998, 1999},
    "alonso": {2005, 2006},
    "raikkonen": {2007},
    "hamilton": {2008, 2014, 2015, 2017, 2018, 2019, 2020},
    "button": {2009},
    "vettel": {2010, 2011, 2012, 2013},
    "rosberg": {2016},
    "max_verstappen": {2021, 2022, 2023, 2024},
    "norris": {2025},
    "antonelli": {2026},
}


def get_driver_championship_years(driver_id: str) -> set[int]:
    """Returns the set of seasons in which the driver won the World Championship."""
    return CHAMPIONSHIP_YEARS.get(driver_id, set())


def summarize_career(career: list[dict], driver_id: str) -> dict:
    """Computes cross-era career KPIs from season-by-season records."""
    if not career:
        return {
            "seasons": 0,
            "world_titles": get_driver_world_titles(driver_id),
            "races": 0,
            "wins": 0,
            "podiums": 0,
            "points": 0.0,
            "win_rate": 0.0,
            "podium_rate": 0.0,
            "pts_per_race": 0.0,
            "first_year": None,
            "last_year": None,
            "teams": [],
        }
    races = sum(int(r.get("races", 0)) for r in career)
    wins = sum(int(r.get("wins", 0)) for r in career)
    podiums = sum(int(r.get("podiums", 0)) for r in career)
    points = sum(float(r.get("points", 0.0)) for r in career)
    teams: list[str] = []
    for r in career:
        t = r.get("team")
        if t and t not in teams:
            teams.append(t)
    return {
        "seasons": len(career),
        "world_titles": get_driver_world_titles(driver_id),
        "races": races,
        "wins": wins,
        "podiums": podiums,
        "points": points,
        "win_rate": (wins / races * 100.0) if races else 0.0,
        "podium_rate": (podiums / races * 100.0) if races else 0.0,
        "pts_per_race": (points / races) if races else 0.0,
        "first_year": int(career[0]["season"]),
        "last_year": int(career[-1]["season"]),
        "teams": teams,
    }


DRIVER_BIOS = {
    "michael_schumacher": (
        "Michael Schumacher redefined Formula 1 fitness, technical precision, and dominance, "
        "winning 7 World Championships (2 with Benetton and 5 consecutive titles with Ferrari from 2000–2004). "
        "His 91 career victories stood as the all-time record for over a decade."
    ),
    "senna": (
        "Ayrton Senna is revered as one of the purest natural talents in motorsport history. "
        "A 3-time World Champion with McLaren (1988, 1990, 1991), he was legendary for his "
        "mesmerizing qualifying speed, wet-weather mastery, and fierce rivalry with Alain Prost."
    ),
    "prost": (
        "Nicknamed 'The Professor', Alain Prost won 4 World Championships (1985, 1986, 1989, 1993) "
        "through cerebral race management, smooth precision, and relentless consistency across "
        "McLaren, Renault, Ferrari, and Williams."
    ),
    "fangio": (
        "Juan Manuel Fangio dominated Formula 1's founding decade, capturing 5 World Championships "
        "with four different constructors (Alfa Romeo, Maserati, Mercedes, and Ferrari) and achieving "
        "an unmatched career win rate of nearly 47%."
    ),
    "lauda": (
        "Niki Lauda won 3 World Championships with Ferrari (1975, 1977) and McLaren (1984). "
        "Famed for his analytical brilliance and extraordinary comeback just six weeks after his "
        "near-fatal 1976 Nürburgring crash, he became one of F1's defining figures."
    ),
    "vettel": (
        "Sebastian Vettel claimed 4 consecutive World Championships with Red Bull Racing (2010–2013), "
        "becoming F1's youngest-ever World Champion in 2010 before leading Ferrari's title challenges "
        "and finishing his career at Aston Martin."
    ),
    "clark": (
        "Jim Clark won 2 World Championships (1963, 1965) with Lotus and was widely regarded by "
        "his peers as the fastest and cleanest driver of his generation, dominating across F1, "
        "Indy 500, and touring cars."
    ),
    "stewart": (
        "Sir Jackie Stewart won 3 World Championships (1969, 1971, 1973) with Matra and Tyrrell. "
        "Beyond his 27 victories in 99 starts, he spearheaded the safety revolution that saved "
        "countless lives in motorsport."
    ),
    "hakkinen": (
        "Mika Häkkinen won back-to-back World Championships for McLaren (1998, 1999) and earned "
        "Michael Schumacher's deepest respect in one of Formula 1's most celebrated title rivalries."
    ),
    "raikkonen": (
        "Known worldwide as 'The Iceman', Kimi Räikkönen won the 2007 World Championship for Ferrari "
        "in dramatic fashion and competed across 19 seasons, becoming beloved for his blistering raw "
        "speed and minimalist radio messages."
    ),
    "mansell": (
        "Nigel Mansell captured the 1992 World Championship in dominant fashion with Williams, "
        "earning 'Il Leone' status among tifosi and British fans for his fearless wheel-to-wheel "
        "overtaking and dramatic late-braking style."
    ),
    "button": (
        "Jenson Button won the fairytale 2009 World Championship with Brawn GP and built a 17-season "
        "career renowned for ultra-smooth tire management and tactical brilliance in changing wet conditions."
    ),
    "rosberg": (
        "Nico Rosberg won the 2016 World Championship with Mercedes after an intense, multi-year "
        "intra-team battle against Lewis Hamilton, retiring five days later at the summit of the sport."
    ),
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


MYSTERY_DRIVERS = [
    {
        "driver_id": "hamilton", "code": "HAM", "name": "Lewis Hamilton",
        "nationality": "GBR · British", "era": "2007 – Present", "titles": 7,
        "wins": 106, "podiums": 209, "teams": ["McLaren", "Mercedes", "Ferrari"],
        "hint": "Won his maiden title in dramatic fashion at Interlagos 2008 before moving to Ferrari in 2025.",
    },
    {
        "driver_id": "michael_schumacher", "code": "MSC", "name": "Michael Schumacher",
        "nationality": "GER · German", "era": "1991 – 2012", "titles": 7,
        "wins": 91, "podiums": 155, "teams": ["Jordan", "Benetton", "Ferrari", "Mercedes"],
        "hint": "Captured 5 consecutive World Championships with Ferrari between 2000 and 2004.",
    },
    {
        "driver_id": "max_verstappen", "code": "VER", "name": "Max Verstappen",
        "nationality": "NED · Dutch", "era": "2015 – Present", "titles": 4,
        "wins": 71, "podiums": 124, "teams": ["Toro Rosso", "Red Bull Racing"],
        "hint": "Became the youngest race winner in F1 history at the 2016 Spanish Grand Prix aged 18.",
    },
    {
        "driver_id": "senna", "code": "SEN", "name": "Ayrton Senna",
        "nationality": "BRA · Brazilian", "era": "1984 – 1994", "titles": 3,
        "wins": 41, "podiums": 80, "teams": ["Toleman", "Team Lotus", "McLaren", "Williams"],
        "hint": "Master of Monaco (6 wins) and famous for his legendary qualifying speed and rivalry with Prost.",
    },
    {
        "driver_id": "prost", "code": "PRO", "name": "Alain Prost",
        "nationality": "FRA · French", "era": "1980 – 1993", "titles": 4,
        "wins": 51, "podiums": 106, "teams": ["McLaren", "Renault", "Ferrari", "Williams"],
        "hint": "Nicknamed 'The Professor' for his smooth, strategic racecraft across four iconic constructors.",
    },
    {
        "driver_id": "vettel", "code": "VET", "name": "Sebastian Vettel",
        "nationality": "GER · German", "era": "2007 – 2022", "titles": 4,
        "wins": 53, "podiums": 122, "teams": ["BMW Sauber", "Toro Rosso", "Red Bull Racing", "Ferrari", "Aston Martin"],
        "hint": "Became Formula 1's youngest-ever World Champion in 2010 and won 9 straight races in 2013.",
    },
    {
        "driver_id": "fangio", "code": "FAN", "name": "Juan Manuel Fangio",
        "nationality": "ARG · Argentine", "era": "1950 – 1958", "titles": 5,
        "wins": 24, "podiums": 35, "teams": ["Alfa Romeo", "Maserati", "Mercedes", "Ferrari"],
        "hint": "Won 5 titles with four different teams and holds F1's highest-ever win percentage (~47%).",
    },
    {
        "driver_id": "lauda", "code": "LAU", "name": "Niki Lauda",
        "nationality": "AUT · Austrian", "era": "1971 – 1985", "titles": 3,
        "wins": 25, "podiums": 54, "teams": ["March", "BRM", "Ferrari", "Brabham", "McLaren"],
        "hint": "Made a miraculous return to racing just six weeks after his fiery 1976 Nürburgring crash.",
    },
    {
        "driver_id": "alonso", "code": "ALO", "name": "Fernando Alonso",
        "nationality": "ESP · Spanish", "era": "2001 – Present", "titles": 2,
        "wins": 32, "podiums": 106, "teams": ["Minardi", "Renault", "McLaren", "Ferrari", "Alpine", "Aston Martin"],
        "hint": "Ended Michael Schumacher's Ferrari title streak in 2005 and holds the record for most GP starts.",
    },
    {
        "driver_id": "clark", "code": "CLA", "name": "Jim Clark",
        "nationality": "GBR · Scottish", "era": "1960 – 1968", "titles": 2,
        "wins": 25, "podiums": 32, "teams": ["Team Lotus"],
        "hint": "Spent his entire F1 career with Lotus and won both the F1 Championship and Indy 500 in 1965.",
    },
    {
        "driver_id": "stewart", "code": "STE", "name": "Jackie Stewart",
        "nationality": "GBR · Scottish", "era": "1965 – 1973", "titles": 3,
        "wins": 27, "podiums": 43, "teams": ["BRM", "Matra", "Tyrrell"],
        "hint": "Known as 'The Flying Scot', he championed motorsport safety while winning 3 world titles.",
    },
    {
        "driver_id": "hakkinen", "code": "HAK", "name": "Mika Häkkinen",
        "nationality": "FIN · Finnish", "era": "1991 – 2001", "titles": 2,
        "wins": 20, "podiums": 51, "teams": ["Team Lotus", "McLaren"],
        "hint": "Pulled off the famous Spa 2000 double-sided overtake past Schumacher and Zonta.",
    },
    {
        "driver_id": "raikkonen", "code": "RAI", "name": "Kimi Räikkönen",
        "nationality": "FIN · Finnish", "era": "2001 – 2021", "titles": 1,
        "wins": 21, "podiums": 103, "teams": ["Sauber", "McLaren", "Ferrari", "Lotus F1", "Alfa Romeo"],
        "hint": "Nicknamed 'The Iceman'; remains Ferrari's most recent Drivers' World Champion (2007).",
    },
    {
        "driver_id": "mansell", "code": "MAN", "name": "Nigel Mansell",
        "nationality": "GBR · British", "era": "1980 – 1995", "titles": 1,
        "wins": 31, "podiums": 59, "teams": ["Team Lotus", "Williams", "Ferrari", "McLaren"],
        "hint": "Known as 'Il Leone' in Italy; dominated 1992 in the active-suspension Williams FW14B.",
    },
    {
        "driver_id": "piquet", "code": "PIQ", "name": "Nelson Piquet",
        "nationality": "BRA · Brazilian", "era": "1978 – 1991", "titles": 3,
        "wins": 23, "podiums": 60, "teams": ["Ensign", "Brabham", "Williams", "Team Lotus", "Benetton"],
        "hint": "Captured two World Championships with Brabham and a third with Williams in 1987.",
    },
    {
        "driver_id": "button", "code": "BUT", "name": "Jenson Button",
        "nationality": "GBR · British", "era": "2000 – 2017", "titles": 1,
        "wins": 15, "podiums": 50, "teams": ["Williams", "Benetton", "Renault", "BAR", "Honda", "Brawn", "McLaren"],
        "hint": "Won the fairytale 2009 title with Brawn GP and triumphed from last place at Canada 2011.",
    },
    {
        "driver_id": "rosberg", "code": "ROS", "name": "Nico Rosberg",
        "nationality": "GER · German", "era": "2006 – 2016", "titles": 1,
        "wins": 23, "podiums": 57, "teams": ["Williams", "Mercedes"],
        "hint": "Matched his father Keke by winning the World Championship in 2016, then retired 5 days later.",
    },
    {
        "driver_id": "leclerc", "code": "LEC", "name": "Charles Leclerc",
        "nationality": "MON · Monégasque", "era": "2018 – Present", "titles": 0,
        "wins": 8, "podiums": 48, "teams": ["Sauber", "Ferrari"],
        "hint": "Achieved a lifelong dream by winning his home Monaco Grand Prix from pole position in 2024.",
    },
    {
        "driver_id": "norris", "code": "NOR", "name": "Lando Norris",
        "nationality": "GBR · British", "era": "2019 – Present", "titles": 1,
        "wins": 11, "podiums": 44, "teams": ["McLaren"],
        "hint": "Graduated from McLaren's junior program to claim his maiden GP win in Miami 2024 and title in 2025.",
    },
    {
        "driver_id": "piastri", "code": "PIA", "name": "Oscar Piastri",
        "nationality": "AUS · Australian", "era": "2023 – Present", "titles": 0,
        "wins": 9, "podiums": 28, "teams": ["McLaren"],
        "hint": "Won F3 and F2 titles in consecutive rookie seasons before scoring his maiden F1 win in Hungary 2024.",
    },
    {
        "driver_id": "russell", "code": "RUS", "name": "George Russell",
        "nationality": "GBR · British", "era": "2019 – Present", "titles": 0,
        "wins": 6, "podiums": 26, "teams": ["Williams", "Mercedes"],
        "hint": "Earned the nickname 'Mr. Saturday' at Williams before taking his first GP victory at São Paulo 2022.",
    },
    {
        "driver_id": "sainz", "code": "SAI", "name": "Carlos Sainz Jr.",
        "nationality": "ESP · Spanish", "era": "2015 – Present", "titles": 0,
        "wins": 4, "podiums": 27, "teams": ["Toro Rosso", "Renault", "McLaren", "Ferrari", "Williams"],
        "hint": "Known as 'Smooth Operator'; won Australia 2024 just two weeks after appendicitis surgery.",
    },
    {
        "driver_id": "ricciardo", "code": "RIC", "name": "Daniel Ricciardo",
        "nationality": "AUS · Australian", "era": "2011 – 2024", "titles": 0,
        "wins": 8, "podiums": 32, "teams": ["HRT", "Toro Rosso", "Red Bull Racing", "Renault", "McLaren", "RB F1 Team"],
        "hint": "Famed for late-braking dives, the 'Shoey' podium celebration, and winning Monza 2021 for McLaren.",
    },
    {
        "driver_id": "bottas", "code": "BOT", "name": "Valtteri Bottas",
        "nationality": "FIN · Finnish", "era": "2013 – Present", "titles": 0,
        "wins": 10, "podiums": 67, "teams": ["Williams", "Mercedes", "Alfa Romeo", "Sauber"],
        "hint": "Helped Mercedes clinch five consecutive Constructors' titles from 2017 to 2021.",
    },
    {
        "driver_id": "perez", "code": "PER", "name": "Sergio Pérez",
        "nationality": "MEX · Mexican", "era": "2011 – Present", "titles": 0,
        "wins": 6, "podiums": 39, "teams": ["Sauber", "McLaren", "Force India", "Racing Point", "Red Bull Racing"],
        "hint": "Won the 2020 Sakhir GP from last place on Lap 1 and earned the nickname 'Minister of Defence'.",
    },
    {
        "driver_id": "hunt", "code": "HUN", "name": "James Hunt",
        "nationality": "GBR · British", "era": "1973 – 1979", "titles": 1,
        "wins": 10, "podiums": 23, "teams": ["Hesketh", "McLaren", "Wolf"],
        "hint": "Won the legendary rain-soaked 1976 title decider at Fuji by a single point over Niki Lauda.",
    },
    {
        "driver_id": "damon_hill", "code": "HIL", "name": "Damon Hill",
        "nationality": "GBR · British", "era": "1992 – 1999", "titles": 1,
        "wins": 22, "podiums": 42, "teams": ["Brabham", "Williams", "Arrows", "Jordan"],
        "hint": "Became the first son of an F1 World Champion to win the title himself in 1996.",
    },
    {
        "driver_id": "antonelli", "code": "ANT", "name": "Andrea Kimi Antonelli",
        "nationality": "ITA · Italian", "era": "2025 – Present", "titles": 1,
        "wins": 10, "podiums": 21, "teams": ["Mercedes"],
        "hint": "Promoted straight from F2 to replace Lewis Hamilton at Mercedes as an 18-year-old prodigy.",
    },
]