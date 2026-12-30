# F1 Historical Stats Analyzer

An interactive Formula 1 telemetry, historical analytics, strategy simulation, and machine-learning race prediction platform built with **Python**, **Streamlit**, **Plotly**, **Three.js**, and **XGBoost** — available as both a modern web dashboard and a CLI chart generator.

**Live App:** [f1-stats-analyzer.streamlit.app](https://f1-stats-analyzer.streamlit.app/)

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit%20Cloud-FF1E00?style=flat-square&logo=streamlit&logoColor=white)](https://f1-stats-analyzer.streamlit.app/)
![CI](https://github.com/BerkayTurkmen14/f1-historical-stats-analyzer/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20App-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Interactive%20Charts-3F4F75?style=flat-square&logo=plotly&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-3D%20Track%20Replay-000000?style=flat-square&logo=threedotjs&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-Learning--to--Rank-189FDD?style=flat-square)

![F1 Historical Stats Analyzer — Carbon Theme](docs/screenshots/compare_drivers_carbon.jpg)

---

## Highlights & Features

### 1. Season & Constructor Comparison (`Compare`)
- **Drivers**: Side-by-side driver summary cards with official Formula 1 studio portraits, an animated 60 FPS **Season Head-to-Head Duel** (Qualifying H2H, Race Finish H2H, Avg Grid → Finish delta, Fastest Laps with hover explanations), cumulative points / race position progressions, a 5-axis Performance Radar, and CSV export.
- **Constructors**: Team battle cards with official F1 constructor emblems, 1–2 finish counts, cumulative points progression, and a season Points Share donut chart.

![Constructors Comparison — Official F1 Emblems](docs/screenshots/compare_constructors_carbon.jpg)

### 2. All-Time Career Analytics (`Career`)
- Browse **Current Grid & Legends** or search the **All-Time Database (1950–Present)** across 880+ Formula 1 drivers.
- **Driver Profile**: Official F1 studio / Hall of Fame portraits, world championship stars (`★`), season-by-season points or wins & podiums breakdown, and CSV export.
- **Compare Careers (All-Time H2H)**: Animated 60 FPS Tale of the Tape comparison plus cumulative career trajectories aligned either by **Debut Season #** or **Calendar Year**.

![All-Time Career Head-to-Head — Lewis Hamilton vs. Michael Schumacher](docs/screenshots/career_h2h.jpg)

### 3. Interactive 2D & 3D Track Replay (`Track Replay`)
- Real OpenF1 GPS car location & telemetry replay for any 2023+ Grand Prix session.
- **3D WebGL View** powered by **Three.js** (`Orbit`, `Chase`, and `Top` camera modes) alongside a **2D 60 FPS Canvas View**.
- Speed heatmap ribbon, Ghost Car comparison, live Speed / Gear / Throttle / Brake / DRS HUD, playback speed control (`1x–8x`), and timeline scrubber.

![3D Track Replay — Spa-Francorchamps with Ghost Car & Telemetry HUD](docs/screenshots/track_replay_3d.jpg)

### 4. Telemetry, Race Pace & Pit Strategy (`Telemetry & Strategy`)
- **Lap Telemetry**: 3-channel synchronized telemetry subplot (`Speed`, `Throttle / Brake`, `Gear`), Speed Delta comparison, and sector-by-sector **Track Dominance** map.
- **Tire Strategy & Race Pace**: Stint compound timeline and a Top-10 **Clean Race Pace** box plot (automatically filtering pit-out laps and Safety Car outliers).
- **Pit Stop Simulator**: Real circuit presets (Monza, Monaco, Spa, Silverstone, Bahrain, Yas Marina) with Green Flag, VSC, and Full Safety Car strategy windows compared against a baseline 1-stop strategy.

### 5. Live Championship Standings (`Standings`)
- Up-to-date Driver and Constructor standings via OpenF1 with official portraits, team emblems, race-weekend position deltas (`▲` / `▼`), and latest session track/air weather conditions.

### 6. Machine Learning Race Predictor & Backtest Lab (`Predictor`)
- **7-feature XGBoost Learning-to-Rank (`rank:ndcg`)** model built on FastF1 race data with strictly leak-free point-in-time pre-race features:
  1. `grid_position` — Qualifying / starting grid position
  2. `recent_form_avg` — Rolling 3-race average finish
  3. `season_avg_finish` — Season-to-date average finish
  4. `team_form_avg` — Constructor rolling 3-race pace
  5. `circuit_avg_finish` — Driver's historical average at the circuit
  6. `grid_delta_avg` — Recent racecraft (positions gained/lost vs. grid)
  7. `dnf_rate` — Historical reliability / non-finish rate
- **Honest Out-of-Sample Walk-Forward Validation**: Reports Top-5 Overlap, Podium Overlap, MAE, and Spearman Rank Correlation (always training strictly on prior races).
- **Past Race Backtest Simulator** & **Feature Importance** breakdown.

![XGBoost Race Predictor — Walk-Forward Validation & Past Race Backtest](docs/screenshots/ml_predictor_backtest.jpg)

### 7. F1 Arcade (`Arcade`)
- **Lights Out!**: Reaction-time start-lights game with keyboard (`Space`) and click support.
- **Guess the Circuit**: Real 2023–2025 GPS track silhouettes with `Normal` and `Hard (Rotated / Mirrored)` modes plus spoiler-free technical hints.
- **Guess the Driver**: Instant Mystery Driver Dossier trivia across 28 modern stars and F1 legends with career team trails, extra clues, and official portrait reveals.

### 8. Custom Motorsport UI Engine
- **3 Visual Themes**: `Carbon` (default dark + F1 red), `Midnight` (dark navy + cyan), and `Race Day` (clean light mode) — configured with `.streamlit/config.toml` for zero-flash dark boot.
- **4 Interactive 60 FPS Canvas Background FX Modes**: `Dot Matrix` (magnetic micro-LED telemetry grid + click ripple), `Telemetry Network`, `Aero Wind Tunnel` (CFD streamlines deflecting around the cursor), and `Off`.

---

## Architecture & Data Sources

```text
├── app.py                   # Streamlit web application (7 tabs, theming, caching)
├── charts.py                # Plotly, Matplotlib, 2D/3D Replay, H2H HUD & Canvas FX builders
├── f1_api.py                # Jolpica-F1 API client (1950–Present history, H2H, logos, trivia)
├── openf1_api.py            # OpenF1 API client (standings, weather, GPS traces, car telemetry)
├── ml_predict.py            # FastF1 + XGBoost Learning-to-Rank pipeline & walk-forward backtester
├── main.py                  # Standalone CLI chart generator (saves PNGs to charts/)
├── tests/                   # Offline unit tests (unittest / pytest compatible)
├── .streamlit/config.toml   # Carbon dark boot theme configuration
└── .github/workflows/ci.yml # Automated syntax & test CI on Python 3.11 / 3.12
```

- **[Jolpica-F1 API](https://api.jolpi.ca)** (successor to Ergast) — historical race results, career archives (1950–Present), qualifying, and constructor data.
- **[OpenF1 API](https://openf1.org)** — post-session championship standings, track weather, tire stints, GPS coordinates, and high-frequency car telemetry (2023+).
- **[FastF1](https://docs.fastf1.dev)** — cached race session datasets powering the XGBoost ranker (`f1_cache/`, git-ignored).

---

## Getting Started

### Installation

```bash
git clone https://github.com/BerkayTurkmen14/f1-historical-stats-analyzer.git
cd f1-historical-stats-analyzer
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run the Web App

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501` in **Carbon** mode by default.

### Run the CLI

```bash
python main.py 2024 --top 10 --output charts
```

Generates PNG charts in `charts/`:
- `driver_standings_<season>.png`
- `points_progression_<season>.png`
- `constructor_standings_<season>.png`

### Run Unit Tests

```bash
python -m unittest discover -s tests -v
# or with pytest installed:
pytest -v
```

---

## Deploying to Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and select **New app**.
3. Choose your repository, branch `main`, and main file path `app.py`.
4. Click **Deploy** — `.streamlit/config.toml` and `requirements.txt` are detected automatically (no API keys required).

---

## Author

Built by **İbrahim Berkay Türkmen** (2026).
