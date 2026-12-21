"""
ml_predict.py
-------------
Multi-feature XGBoost Learning-to-Rank predictor using FastF1:
- grid_position
- recent_form_avg (driver's rolling avg finish over last 3 races)
- season_avg_finish (overall historical avg finish)
"""

import os
from datetime import datetime
import fastf1
import numpy as np
import pandas as pd
from xgboost import XGBRanker

CACHE_DIR = "f1_cache"
FEATURES = ["grid_position", "recent_form_avg", "season_avg_finish"]


def _init_cache() -> None:
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)
    fastf1.Cache.enable_cache(CACHE_DIR)


def get_next_race_fastf1(current_date: datetime | None = None) -> dict | None:
    _init_cache()
    current_date = current_date or datetime.now()
    current_year = current_date.year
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


def _collect_training_data(current_year: int, current_date: datetime) -> tuple[pd.DataFrame, dict]:
    training_years = [current_year - 1, current_year]
    train_data = []
    race_id_counter = 0
    history_by_driver: dict[str, list[int]] = {}

    for year in training_years:
        year_schedule = fastf1.get_event_schedule(year)
        year_schedule = year_schedule[year_schedule["EventFormat"] != "testing"]
        for _, event in year_schedule.iterrows():
            if year == current_year and event["EventDate"] >= current_date:
                continue
            try:
                session = fastf1.get_session(year, event["RoundNumber"], "R")
                session.load(laps=False, telemetry=False, weather=False)
                results = session.results
                if results.empty:
                    continue

                for _, driver in results.iterrows():
                    d_code = driver["Abbreviation"]
                    grid_pos = int(driver["GridPosition"]) if driver["GridPosition"] > 0 else 20
                    try:
                        finish_pos = int(driver["ClassifiedPosition"])
                    except ValueError:
                        finish_pos = 20

                    past = history_by_driver.get(d_code, [])
                    recent_avg = float(np.mean(past[-3:])) if past else 10.0
                    season_avg = float(np.mean(past)) if past else 10.0

                    train_data.append({
                        "race_id": race_id_counter,
                        "driver_code": d_code,
                        "grid_position": grid_pos,
                        "recent_form_avg": recent_avg,
                        "season_avg_finish": season_avg,
                        "finishing_position": finish_pos,
                    })
                    history_by_driver.setdefault(d_code, []).append(finish_pos)
                race_id_counter += 1
            except Exception:
                continue

    df_train = pd.DataFrame(train_data)
    if df_train.empty:
        return df_train, {}

    df_train["relevance"] = 21 - df_train["finishing_position"]
    driver_form = {
        code: {
            "recent_form_avg": float(np.mean(vals[-3:])),
            "season_avg_finish": float(np.mean(vals)),
        }
        for code, vals in history_by_driver.items()
    }
    return df_train, driver_form


def _train_model(df_train: pd.DataFrame) -> tuple[XGBRanker, float]:
    X_train = df_train[FEATURES]
    y_train = df_train["relevance"]
    groups_train = df_train.groupby("race_id").size().to_numpy()

    model = XGBRanker(
        objective="rank:ndcg",
        eval_metric="ndcg@5",
        n_estimators=120,
        learning_rate=0.05,
        max_depth=3,
        random_state=42,
    )
    model.fit(X_train, y_train, group=groups_train)

    # Simple in-sample top-5 accuracy indicator (mean NDCG-like overlap)
    preds = model.predict(X_train)
    df_eval = df_train.copy()
    df_eval["pred"] = preds
    hits = []
    for _, grp in df_eval.groupby("race_id"):
        actual_top5 = set(grp.nsmallest(5, "finishing_position")["driver_code"])
        pred_top5 = set(grp.nlargest(5, "pred")["driver_code"])
        hits.append(len(actual_top5 & pred_top5) / 5.0)
    top5_acc = float(np.mean(hits)) if hits else 0.0
    return model, top5_acc


def get_trained_model_and_form(current_date: datetime | None = None) -> tuple[XGBRanker | None, dict, float]:
    current_date = current_date or datetime.now()
    _init_cache()
    df_train, driver_form = _collect_training_data(current_date.year, current_date)
    if df_train.empty:
        return None, {}, 0.0
    model, top5_acc = _train_model(df_train)
    return model, driver_form, top5_acc


def predict_next_race_ml(
    model: XGBRanker | None, driver_form: dict, current_date: datetime | None = None
) -> tuple[dict | None, list[dict], bool]:
    current_date = current_date or datetime.now()
    _init_cache()
    next_race = get_next_race_fastf1(current_date)
    if next_race is None or model is None:
        return next_race, [], False

    current_year = current_date.year
    next_round = next_race["round"]
    used_qualifying = False
    predict_rows = []

    try:
        q_session = fastf1.get_session(current_year, next_round, "Q")
        q_session.load(laps=False, telemetry=False, weather=False)
        if not q_session.results.empty and "Position" in q_session.results.columns:
            for _, driver in q_session.results.iterrows():
                d_code = driver["Abbreviation"]
                form = driver_form.get(d_code, {"recent_form_avg": 10.0, "season_avg_finish": 10.0})
                predict_rows.append({
                    "driver_code": d_code,
                    "driver_name": f"{driver.get('FirstName', '')} {driver.get('LastName', '')}".strip(),
                    "team_name": driver["TeamName"],
                    "grid_position": int(driver["Position"]) if driver["Position"] > 0 else 20,
                    "recent_form_avg": form["recent_form_avg"],
                    "season_avg_finish": form["season_avg_finish"],
                })
            used_qualifying = True
    except Exception:
        pass

    if not used_qualifying:
        try:
            last_round = next_round - 1 if next_round > 1 else 1
            last_session = fastf1.get_session(current_year, last_round, "R")
            last_session.load(laps=False, telemetry=False, weather=False)
            for _, driver in last_session.results.iterrows():
                d_code = driver["Abbreviation"]
                form = driver_form.get(d_code, {"recent_form_avg": 10.0, "season_avg_finish": 10.0})
                predict_rows.append({
                    "driver_code": d_code,
                    "driver_name": f"{driver.get('FirstName', '')} {driver.get('LastName', '')}".strip(),
                    "team_name": driver["TeamName"],
                    "grid_position": form["recent_form_avg"],
                    "recent_form_avg": form["recent_form_avg"],
                    "season_avg_finish": form["season_avg_finish"],
                })
        except Exception:
            return next_race, [], False

    if not predict_rows:
        return next_race, [], used_qualifying

    df_predict = pd.DataFrame(predict_rows)
    df_predict["predicted_score"] = model.predict(df_predict[FEATURES])
    df_predict["predicted_position"] = df_predict["predicted_score"].rank(ascending=False, method="first").astype(int)
    df_predict = df_predict.sort_values("predicted_position")
    return next_race, df_predict.to_dict("records"), used_qualifying