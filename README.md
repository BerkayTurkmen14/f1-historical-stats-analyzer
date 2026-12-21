# 🏎️ F1 Historical Stats Analyzer

A small Python tool that analyzes any Formula 1 season and lets you compare
drivers head-to-head — available both as a CLI and an interactive web app.
Data is fetched live from two sources:
- [Jolpica-F1 API](https://github.com/jolpica/jolpica-f1) — the official successor to the
  Ergast API (free, no API key needed, covers every season from 1950 to today). Updated
  roughly once a week, after each race weekend.
- [OpenF1 API](https://openf1.org) — used only for the **Current Standings** tab, since it
  publishes results within minutes of a race finishing (including brand-new/rookie drivers
  Jolpica hasn't synced yet). Free and unauthenticated for historical/completed-session data;
  true live streaming telemetry is a separate paid tier not used here.

## Features

- **3 visual themes** — Race Day (light), Midnight (dark), Carbon (dark + red) — pick from the dropdown at the top
- **Driver Comparison** — pick any 2+ drivers from a season, see them as photo cards (team-colored, with
  wins/podiums/points/races) plus a points-progression chart. Photos are available for 2023+ seasons.
- **Track Map Replay** — pick any Grand Prix weekend since 2023, see the circuit image and flag, then
  watch an animated fastest-lap replay (thick track ribbon, fading trail behind the car, play/pause and
  scrub controls) powered by OpenF1's car location data — plus a one-click "Watch on YouTube" search link
- **Current Standings** — driver **and constructor** championship standings as of the
  most recent race, sourced from OpenF1 for freshness. Includes driver photos,
  position-change arrows (vs. the start of that race), and current weather/track conditions.
- **Next Race Predictor** — a real (deliberately simple) ML model: an XGBoost Learning-to-Rank
  ranker (via [FastF1](https://docs.fastf1.dev)) trained on ~2 seasons of grid-position →
  finishing-position data, predicting the next race's order using the actual qualifying grid
  when available, or historical average form otherwise. Clearly labeled as a fun, single-feature
  model — not a serious forecasting tool.

## Installation

```bash
git clone <this-repo>
cd f1-stats-analyzer
pip install -r requirements.txt
```

## Web App (recommended)

```bash
streamlit run app.py
```

Opens in your browser. Switch between the **Compare Drivers**, **Track Map Replay**,
and **Current Standings** tabs — each has its own controls (season, Grand Prix, etc.).

## CLI

```bash
python main.py 2023
```

Options:

| Argument   | Description                                  | Default  |
|------------|-----------------------------------------------|----------|
| `season`   | Season to analyze (required), e.g. `2021`      | -        |
| `--top`    | Number of drivers to show in charts            | `8`      |
| `--output` | Folder to save the charts in                   | `charts` |

Output is saved as PNG files in `charts/`:
- `driver_standings_2021.png`
- `points_progression_2021.png`
- `constructor_standings_2021.png`

## Project Structure

- `f1_api.py` → wrapper around the Jolpica-F1 API (standings, race results, points progression, per-driver summary)
- `openf1_api.py` → wrapper around the OpenF1 API, used for current standings and track map replay
- `ml_predict.py` → FastF1 + XGBoost race predictor (data collection, model training, prediction)
- `charts.py` → matplotlib figure builders, used by the CLI (`main.py`) and the driver comparison tab
- `main.py` → CLI entry point, saves season charts as PNG (driver standings, points progression, constructor standings)
- `app.py` → Streamlit web app, with driver comparison, track map replay, current standings, and the race predictor

## Notes on the Predictor

The first time you open the **Next Race Predictor** tab, it downloads and processes roughly
two seasons of race sessions via FastF1 — this can take a few minutes. Results are cached
to disk (`f1_cache/`, git-ignored) and in-memory for the app's session, so it's fast after that.

## Source

- Jolpica-F1: https://api.jolpi.ca/ergast/f1 · https://github.com/jolpica/jolpica-f1
- OpenF1: https://api.openf1.org/v1 · https://openf1.org

## Possible Improvements

- [ ] Deploy the app on Streamlit Community Cloud for a live demo link
- [ ] Career-long stats for a single driver across all seasons
- [ ] Telemetry analysis using pit stop / lap time data (via the OpenF1 API)
- [ ] A simple prediction model based on historical results
