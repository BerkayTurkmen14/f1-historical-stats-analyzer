"""
ml_predict.py
-------------
Multi-feature XGBoost Learning-to-Rank F1 race predictor using FastF1:
- 7 leak-free pre-race features:
    1. grid_position       (starting grid)
    2. recent_form_avg     (driver's rolling avg finish over last 3 races)
    3. season_avg_finish   (driver's season-to-date avg finish)
    4. team_form_avg       (constructor's rolling avg finish over last 3 races)
    5. circuit_avg_finish  (driver's historical avg finish at this circuit)
    6. grid_delta_avg      (driver's recent avg positions gained/lost vs grid)
    7. dnf_rate            (driver's historical DNF/non-finish rate)
- Out-of-sample walk-forward (time-series) validation metrics:
    Top-5 Overlap, Podium Overlap, MAE, Spearman Rank Correlation
- Interactive past-race Backtest Simulator (strictly trained on prior races)
"""

import os
from datetime import datetime

import fastf1
import numpy as np
import pandas as pd
from xgboost import XGBRanker

import f1_api

CACHE_DIR = "f1_cache"

FEATURES = [
    "grid_position",
    "recent_form_avg",
    "season_avg_finish",
    "team_form_avg",
    "circuit_avg_finish",
    "grid_delta_avg",
    "dnf_rate",
]

FEATURE_LABELS = {
    "grid_position": "Qualifying / Grid Position",
    "recent_form_avg": "Driver Recent Form (Last 3)",
    "season_avg_finish": "Driver Season Avg Finish",
    "team_form_avg": "Constructor Pace (Last 3)",
    "circuit_avg_finish": "Circuit History Avg",
    "grid_delta_avg": "Racecraft (Grid → Finish)",
    "dnf_rate": "Reliability / DNF Rate",
}


def _init_cache() -> None:
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)
    fastf1.Cache.enable_cache(CACHE_DIR)


def _is_dnf(status: str, classified_pos: str) -> bool:
    s = str(status or "").strip()
    cp = str(classified_pos or "").strip()
    if cp and not cp.isdigit():
        return True
    if s and not (s == "Finished" or s.startswith("+") or "Lap" in s):
        return True
    return False


def _spearman_corr(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3:
        return 0.0
    ra = pd.Series(a).rank().to_numpy(dtype=float)
    rb = pd.Series(b).rank().to_numpy(dtype=float)
    if np.std(ra) == 0 or np.std(rb) == 0:
        return 0.0
    return float(np.corrcoef(ra, rb)[0, 1])


def _make_ranker() -> XGBRanker:
    return XGBRanker(
        objective="rank:ndcg",
        eval_metric="ndcg@5",
        n_estimators=130,
        learning_rate=0.05,
        max_depth=3,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
    )


def get_next_race_fastf1(current_date: datetime | None = None) -> dict | None:
    current_date = current_date or datetime.now()
    current_year = current_date.year
    try:
        nr = f1_api.get_next_race(current_year)
        if nr:
            loc = nr.get("Circuit", {}).get("Location", {})
            return {
                "round": int(nr["round"]),
                "name": nr["raceName"],
                "date": nr["date"],
                "year": current_year,
                "location": loc.get("locality", ""),
                "country": loc.get("country", ""),
            }
    except Exception:
        pass

    try:
        _init_cache()
        schedule = fastf1.get_event_schedule(current_year)
        schedule = schedule[schedule["EventFormat"] != "testing"]
        upcoming = schedule[schedule["EventDate"] > current_date]
        if upcoming.empty:
            return None
        next_race = upcoming.iloc[0]
        return {
            "round": int(next_race["RoundNumber"]),
            "name": next_race["EventName"],
            "date": next_race["EventDate"].strftime("%Y-%m-%d"),
            "year": current_year,
            "location": next_race.get("Location", ""),
            "country": next_race.get("Country", ""),
        }
    except Exception:
        return None


def _build_training_from_raw_races(
    raw_races: list[dict], current_year: int
) -> tuple[pd.DataFrame, dict]:
    """
    Converts a chronological list of race dicts into a strictly leak-free
    point-in-time feature matrix and latest pre-race state dict.
    """
    train_data = []
    race_id_counter = 0

    driver_history: dict[str, list[int]] = {}
    driver_season_history: dict[tuple[int, str], list[int]] = {}
    driver_circuit_history: dict[tuple[str, str], list[int]] = {}
    driver_delta_history: dict[str, list[int]] = {}
    driver_dnf_history: dict[str, list[int]] = {}
    team_history: dict[str, list[float]] = {}

    for race in raw_races:
        year = race["year"]
        rnd_num = race["round"]
        event_name = race["event_name"]
        event_date = race["event_date"]
        entries = race["entries"]

        race_rows = []
        team_finishes_this_race: dict[str, list[int]] = {}

        for entry in entries:
            d_code = entry["driver_code"]
            if not d_code:
                continue
            d_name = entry["driver_name"]
            team_name = entry["team_name"]
            team_color = entry["team_color"]
            grid_pos = entry["grid_position"]
            finish_pos = entry["finishing_position"]
            dnf_flag = entry["dnf"]

            past_all = driver_history.get(d_code, [])
            past_season = driver_season_history.get((year, d_code), [])
            past_circuit = driver_circuit_history.get((d_code, event_name), [])
            past_deltas = driver_delta_history.get(d_code, [])
            past_dnfs = driver_dnf_history.get(d_code, [])
            past_team = team_history.get(team_name, [])

            recent_avg = float(np.mean(past_all[-3:])) if past_all else 11.0
            season_avg = (
                float(np.mean(past_season))
                if past_season
                else (float(np.mean(past_all[-5:])) if past_all else 11.0)
            )
            team_avg = float(np.mean(past_team[-3:])) if past_team else 11.0
            circuit_avg = float(np.mean(past_circuit)) if past_circuit else season_avg
            delta_avg = float(np.mean(past_deltas[-5:])) if past_deltas else 0.0
            dnf_rate = float(np.mean(past_dnfs[-10:])) if past_dnfs else 0.1

            race_rows.append(
                {
                    "race_id": race_id_counter,
                    "year": year,
                    "round": rnd_num,
                    "event_name": event_name,
                    "event_date": event_date,
                    "driver_code": d_code,
                    "driver_name": d_name,
                    "team_name": team_name,
                    "team_color": team_color,
                    "grid_position": grid_pos,
                    "recent_form_avg": round(recent_avg, 2),
                    "season_avg_finish": round(season_avg, 2),
                    "team_form_avg": round(team_avg, 2),
                    "circuit_avg_finish": round(circuit_avg, 2),
                    "grid_delta_avg": round(delta_avg, 2),
                    "dnf_rate": round(dnf_rate, 3),
                    "finishing_position": finish_pos,
                    "dnf": dnf_flag,
                }
            )
            team_finishes_this_race.setdefault(team_name, []).append(finish_pos)

        if len(race_rows) < 10:
            continue

        train_data.extend(race_rows)
        for row in race_rows:
            c = row["driver_code"]
            fp = row["finishing_position"]
            driver_history.setdefault(c, []).append(fp)
            driver_season_history.setdefault((year, c), []).append(fp)
            driver_circuit_history.setdefault((c, event_name), []).append(fp)
            driver_delta_history.setdefault(c, []).append(row["grid_position"] - fp)
            driver_dnf_history.setdefault(c, []).append(row["dnf"])
        for t_name, t_finishes in team_finishes_this_race.items():
            team_history.setdefault(t_name, []).append(float(np.mean(t_finishes)))

        race_id_counter += 1

    df_train = pd.DataFrame(train_data)
    if df_train.empty:
        return df_train, {}

    df_train["relevance"] = (21 - df_train["finishing_position"]).clip(lower=1)

    latest_state = {
        "drivers": {
            code: {
                "recent_form_avg": float(np.mean(vals[-3:])),
                "season_avg_finish": float(
                    np.mean(driver_season_history.get((current_year, code), vals[-5:]))
                ),
                "grid_delta_avg": float(np.mean(driver_delta_history.get(code, [0.0])[-5:])),
                "dnf_rate": float(np.mean(driver_dnf_history.get(code, [0.1])[-10:])),
            }
            for code, vals in driver_history.items()
        },
        "teams": {
            t_name: float(np.mean(vals[-3:]))
            for t_name, vals in team_history.items()
        },
        "circuits": {
            key: float(np.mean(vals))
            for key, vals in driver_circuit_history.items()
        },
    }
    return df_train, latest_state


def _collect_training_data_jolpica(current_year: int, current_date: datetime) -> list[dict]:
    """
    Fast, cloud-reliable race results loader via Jolpica-F1 (~1.5s for 2 full seasons).
    """
    today_iso = current_date.strftime("%Y-%m-%d")
    candidate_years = [current_year - 1, current_year]
    raw_races: list[dict] = []

    def _load_year(yr: int) -> list[dict]:
        out = []
        try:
            races = f1_api.get_season_race_results(yr)
        except Exception:
            return out
        for race in races:
            r_date = str(race.get("date", "") or "")
            if yr == current_year and r_date and r_date > today_iso:
                continue
            entries = []
            for res in race.get("Results", []):
                drv = res.get("Driver", {})
                d_code = str(drv.get("code") or drv.get("familyName", "")[:3].upper()).strip()
                if not d_code:
                    continue
                d_name = f"{drv.get('givenName', '')} {drv.get('familyName', '')}".strip() or d_code
                team_name = str(res.get("Constructor", {}).get("name", "Unknown") or "Unknown").strip()
                raw_grid = str(res.get("grid", "20") or "20")
                grid_pos = int(raw_grid) if raw_grid.isdigit() and int(raw_grid) > 0 else 20
                raw_pos = str(res.get("position", "20") or "20")
                finish_pos = int(raw_pos) if raw_pos.isdigit() and int(raw_pos) > 0 else 20
                pos_text = str(res.get("positionText", "") or "")
                status = str(res.get("status", "") or "")
                dnf_flag = 1 if _is_dnf(status, pos_text) else 0
                entries.append(
                    {
                        "driver_code": d_code,
                        "driver_name": d_name,
                        "team_name": team_name,
                        "team_color": "",
                        "grid_position": grid_pos,
                        "finishing_position": finish_pos,
                        "dnf": dnf_flag,
                    }
                )
            if len(entries) >= 10:
                out.append(
                    {
                        "year": yr,
                        "round": int(race.get("round", 0) or 0),
                        "event_name": str(race.get("raceName", f"Round {race.get('round', '')}")),
                        "event_date": r_date,
                        "entries": entries,
                    }
                )
        return out

    for yr in candidate_years:
        raw_races.extend(_load_year(yr))

    # Early in a new season (< 16 races across last 2 years), include prior season too
    if len(raw_races) < 16:
        earlier = _load_year(current_year - 2)
        raw_races = earlier + raw_races

    return raw_races


def _collect_training_data(current_year: int, current_date: datetime) -> tuple[pd.DataFrame, dict]:
    """
    Collects ~2 seasons of completed race results and computes strictly
    point-in-time (pre-race) features for every driver in every race.
    Uses Jolpica-F1 as the fast, cloud-reliable primary source with FastF1 fallback.
    """
    jolpica_races = _collect_training_data_jolpica(current_year, current_date)
    if len(jolpica_races) >= 6:
        return _build_training_from_raw_races(jolpica_races, current_year)

    # Fallback to FastF1 if Jolpica is temporarily unavailable
    _init_cache()
    training_years = [current_year - 1, current_year]
    fastf1_races: list[dict] = []

    for year in training_years:
        try:
            year_schedule = fastf1.get_event_schedule(year)
        except Exception:
            continue
        year_schedule = year_schedule[year_schedule["EventFormat"] != "testing"]
        for _, event in year_schedule.iterrows():
            if year == current_year and event["EventDate"] >= current_date:
                continue
            event_name = str(event.get("EventName", f"Round {event['RoundNumber']}"))
            event_date = event["EventDate"].strftime("%Y-%m-%d") if pd.notna(event["EventDate"]) else ""
            rnd_num = int(event["RoundNumber"])

            try:
                session = fastf1.get_session(year, rnd_num, "R")
                session.load(laps=False, telemetry=False, weather=False)
                results = session.results
                if results is None or results.empty:
                    continue

                entries = []
                for _, driver in results.iterrows():
                    d_code = str(driver.get("Abbreviation", "") or "").strip()
                    if not d_code:
                        continue
                    first_n = str(driver.get("FirstName", "") or "").strip()
                    last_n = str(driver.get("LastName", "") or "").strip()
                    d_name = f"{first_n} {last_n}".strip() or d_code
                    team_name = str(driver.get("TeamName", "") or "Unknown").strip()
                    team_col = str(driver.get("TeamColor", "") or "").strip().lstrip("#")

                    raw_grid = driver.get("GridPosition", 20)
                    grid_pos = int(raw_grid) if pd.notna(raw_grid) and float(raw_grid) > 0 else 20

                    raw_class = str(driver.get("ClassifiedPosition", "") or "")
                    try:
                        finish_pos = int(raw_class)
                    except ValueError:
                        raw_pos = driver.get("Position", 20)
                        finish_pos = int(raw_pos) if pd.notna(raw_pos) and float(raw_pos) > 0 else 20

                    dnf_flag = 1 if _is_dnf(driver.get("Status", ""), raw_class) else 0
                    entries.append(
                        {
                            "driver_code": d_code,
                            "driver_name": d_name,
                            "team_name": team_name,
                            "team_color": f"#{team_col}" if team_col else "",
                            "grid_position": grid_pos,
                            "finishing_position": finish_pos,
                            "dnf": dnf_flag,
                        }
                    )
                if len(entries) >= 10:
                    fastf1_races.append(
                        {
                            "year": year,
                            "round": rnd_num,
                            "event_name": event_name,
                            "event_date": event_date,
                            "entries": entries,
                        }
                    )
            except Exception:
                continue

    return _build_training_from_raw_races(fastf1_races, current_year)


def _evaluate_walk_forward(df_train: pd.DataFrame, eval_races: int = 10) -> dict:
    """
    Honest out-of-sample walk-forward validation across the most recent completed races.
    For each evaluated race r, trains ONLY on races with race_id < r.
    """
    unique_ids = sorted(df_train["race_id"].unique())
    if len(unique_ids) < 6:
        return {
            "top5_overlap": 0.0,
            "podium_overlap": 0.0,
            "mae": 0.0,
            "spearman": 0.0,
            "races_evaluated": 0,
        }

    test_ids = unique_ids[-min(eval_races, max(1, len(unique_ids) - 5)) :]
    top5_hits, pod_hits, maes, rhos = [], [], [], []

    for test_id in test_ids:
        tr = df_train[df_train["race_id"] < test_id]
        te = df_train[df_train["race_id"] == test_id].copy()
        if tr.empty or len(te) < 5:
            continue

        groups_tr = tr.groupby("race_id", sort=True).size().to_numpy()
        tr_sorted = tr.sort_values("race_id")
        m = _make_ranker()
        m.fit(tr_sorted[FEATURES], tr_sorted["relevance"], group=groups_tr)

        te["pred_score"] = m.predict(te[FEATURES])
        te["pred_pos"] = te["pred_score"].rank(ascending=False, method="first").astype(int)

        actual_top5 = set(te.nsmallest(5, "finishing_position")["driver_code"])
        pred_top5 = set(te.nsmallest(5, "pred_pos")["driver_code"])
        top5_hits.append(len(actual_top5 & pred_top5) / 5.0)

        actual_pod = set(te.nsmallest(3, "finishing_position")["driver_code"])
        pred_pod = set(te.nsmallest(3, "pred_pos")["driver_code"])
        pod_hits.append(len(actual_pod & pred_pod) / 3.0)

        maes.append(float(np.mean(np.abs(te["pred_pos"] - te["finishing_position"]))))
        rhos.append(_spearman_corr(te["pred_pos"].to_numpy(), te["finishing_position"].to_numpy()))

    return {
        "top5_overlap": float(np.mean(top5_hits)) if top5_hits else 0.0,
        "podium_overlap": float(np.mean(pod_hits)) if pod_hits else 0.0,
        "mae": float(np.mean(maes)) if maes else 0.0,
        "spearman": float(np.mean(rhos)) if rhos else 0.0,
        "races_evaluated": len(top5_hits),
    }


def _train_full_model(df_train: pd.DataFrame) -> tuple[XGBRanker, dict[str, float]]:
    df_sorted = df_train.sort_values("race_id")
    X_train = df_sorted[FEATURES]
    y_train = df_sorted["relevance"]
    groups_train = df_sorted.groupby("race_id", sort=True).size().to_numpy()

    model = _make_ranker()
    model.fit(X_train, y_train, group=groups_train)

    raw_imp = getattr(model, "feature_importances_", None)
    if raw_imp is not None and float(np.sum(raw_imp)) > 0:
        norm = raw_imp / float(np.sum(raw_imp))
        importances = {FEATURE_LABELS[f]: round(float(v) * 100.0, 1) for f, v in zip(FEATURES, norm)}
    else:
        importances = {FEATURE_LABELS[f]: round(100.0 / len(FEATURES), 1) for f in FEATURES}

    return model, importances


def get_ml_bundle(current_date: datetime | None = None) -> dict:
    """
    Trains the full XGBoost ranker, runs honest walk-forward validation,
    and returns everything needed for Next Race prediction, Feature Importance,
    and the Past Race Backtest Simulator.
    """
    current_date = current_date or datetime.now()
    _init_cache()
    df_train, latest_state = _collect_training_data(current_date.year, current_date)
    if df_train.empty:
        return {
            "model": None,
            "df_train": df_train,
            "latest_state": {},
            "cv_metrics": {},
            "feature_importances": {},
            "total_races": 0,
        }

    model, importances = _train_full_model(df_train)
    cv_metrics = _evaluate_walk_forward(df_train, eval_races=10)

    return {
        "model": model,
        "df_train": df_train,
        "latest_state": latest_state,
        "cv_metrics": cv_metrics,
        "feature_importances": importances,
        "total_races": int(df_train["race_id"].nunique()),
    }


def get_backtest_race_options(df_train: pd.DataFrame, min_prior_races: int = 5) -> list[dict]:
    """Returns completed races eligible for leak-free backtesting, most recent first."""
    if df_train is None or df_train.empty:
        return []
    races = (
        df_train.groupby(["race_id", "year", "round", "event_name", "event_date"], as_index=False)
        .size()
        .sort_values("race_id", ascending=False)
    )
    options = []
    for _, r in races.iterrows():
        rid = int(r["race_id"])
        if rid < min_prior_races:
            continue
        options.append(
            {
                "race_id": rid,
                "year": int(r["year"]),
                "round": int(r["round"]),
                "event_name": r["event_name"],
                "event_date": r["event_date"],
                "label": f"{int(r['year'])} R{int(r['round']):02d} — {r['event_name']} ({r['event_date']})",
            }
        )
    return options


def run_race_backtest(df_train: pd.DataFrame, target_race_id: int) -> tuple[list[dict], dict]:
    """
    Strictly leak-free backtest: trains a fresh XGBRanker on all races BEFORE
    target_race_id, predicts target_race_id, and compares against actual results.
    """
    tr = df_train[df_train["race_id"] < target_race_id].sort_values("race_id")
    te = df_train[df_train["race_id"] == target_race_id].copy()
    if tr.empty or te.empty:
        return [], {}

    groups_tr = tr.groupby("race_id", sort=True).size().to_numpy()
    model = _make_ranker()
    model.fit(tr[FEATURES], tr["relevance"], group=groups_tr)

    te["predicted_score"] = model.predict(te[FEATURES])
    te["predicted_position"] = te["predicted_score"].rank(ascending=False, method="first").astype(int)
    te["abs_error"] = (te["predicted_position"] - te["finishing_position"]).abs()
    te = te.sort_values("predicted_position")

    actual_top5 = set(te.nsmallest(5, "finishing_position")["driver_code"])
    pred_top5 = set(te.nsmallest(5, "predicted_position")["driver_code"])
    actual_pod = set(te.nsmallest(3, "finishing_position")["driver_code"])
    pred_pod = set(te.nsmallest(3, "predicted_position")["driver_code"])

    metrics = {
        "top5_hits": len(actual_top5 & pred_top5),
        "podium_hits": len(actual_pod & pred_pod),
        "mae": round(float(te["abs_error"].mean()), 2),
        "spearman": round(_spearman_corr(te["predicted_position"].to_numpy(), te["finishing_position"].to_numpy()), 3),
        "exact_hits": int((te["abs_error"] == 0).sum()),
        "prior_races_trained": int(tr["race_id"].nunique()),
    }
    return te.to_dict("records"), metrics


def predict_next_race_ml(
    model: XGBRanker | None, latest_state: dict, current_date: datetime | None = None
) -> tuple[dict | None, list[dict], bool]:
    current_date = current_date or datetime.now()
    _init_cache()
    next_race = get_next_race_fastf1(current_date)
    if next_race is None or model is None:
        return next_race, [], False

    current_year = current_date.year
    next_round = next_race["round"]
    event_name = next_race["name"]
    used_qualifying = False
    predict_rows = []

    driver_state = latest_state.get("drivers", {})
    team_state = latest_state.get("teams", {})
    circuit_state = latest_state.get("circuits", {})

    def _build_row(d_code: str, d_name: str, team_name: str, grid_val: float) -> dict:
        d_form = driver_state.get(
            d_code,
            {"recent_form_avg": 11.0, "season_avg_finish": 11.0, "grid_delta_avg": 0.0, "dnf_rate": 0.1},
        )
        t_avg = team_state.get(team_name, 11.0)
        c_avg = circuit_state.get((d_code, event_name), d_form["season_avg_finish"])
        return {
            "driver_code": d_code,
            "driver_name": d_name,
            "team_name": team_name,
            "grid_position": grid_val,
            "recent_form_avg": round(d_form["recent_form_avg"], 2),
            "season_avg_finish": round(d_form["season_avg_finish"], 2),
            "team_form_avg": round(t_avg, 2),
            "circuit_avg_finish": round(c_avg, 2),
            "grid_delta_avg": round(d_form["grid_delta_avg"], 2),
            "dnf_rate": round(d_form["dnf_rate"], 3),
        }

    try:
        q_session = fastf1.get_session(current_year, next_round, "Q")
        q_session.load(laps=False, telemetry=False, weather=False)
        if q_session.results is not None and not q_session.results.empty and "Position" in q_session.results.columns:
            for _, driver in q_session.results.iterrows():
                d_code = str(driver["Abbreviation"])
                d_name = f"{driver.get('FirstName', '')} {driver.get('LastName', '')}".strip() or d_code
                team_name = str(driver["TeamName"])
                grid_val = int(driver["Position"]) if pd.notna(driver["Position"]) and driver["Position"] > 0 else 20
                predict_rows.append(_build_row(d_code, d_name, team_name, grid_val))
            used_qualifying = True
    except Exception:
        pass

    if not used_qualifying:
        try:
            standings = f1_api.get_driver_standings(current_year) or f1_api.get_driver_standings(current_year - 1)
            for s in standings:
                drv = s.get("Driver", {})
                d_code = str(drv.get("code") or drv.get("familyName", "")[:3].upper()).strip()
                if not d_code:
                    continue
                d_name = f"{drv.get('givenName', '')} {drv.get('familyName', '')}".strip() or d_code
                team_name = s["Constructors"][0]["name"] if s.get("Constructors") else "Unknown"
                d_form = driver_state.get(d_code, {"recent_form_avg": 11.0})
                predict_rows.append(_build_row(d_code, d_name, team_name, d_form["recent_form_avg"]))
        except Exception:
            pass

    if not used_qualifying and not predict_rows:
        try:
            last_round = next_round - 1 if next_round > 1 else 1
            last_session = fastf1.get_session(current_year, last_round, "R")
            last_session.load(laps=False, telemetry=False, weather=False)
            for _, driver in last_session.results.iterrows():
                d_code = str(driver["Abbreviation"])
                d_name = f"{driver.get('FirstName', '')} {driver.get('LastName', '')}".strip() or d_code
                team_name = str(driver["TeamName"])
                d_form = driver_state.get(d_code, {"recent_form_avg": 11.0})
                predict_rows.append(_build_row(d_code, d_name, team_name, d_form["recent_form_avg"]))
        except Exception:
            return next_race, [], False

    if not predict_rows:
        return next_race, [], used_qualifying

    df_predict = pd.DataFrame(predict_rows)
    df_predict["predicted_score"] = model.predict(df_predict[FEATURES])
    df_predict["predicted_position"] = df_predict["predicted_score"].rank(ascending=False, method="first").astype(int)
    df_predict = df_predict.sort_values("predicted_position")
    return next_race, df_predict.to_dict("records"), used_qualifying
