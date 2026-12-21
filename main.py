"""
F1 Historical Stats Analyzer (CLI)
------------------------------------
Fetches real F1 data from the Jolpica-F1 API (official successor to Ergast)
and saves visualizations for a given season as PNG files.

Usage:
    python main.py 2023
    python main.py 2023 --top 5
    python main.py 2021 --output charts

Tip: run `streamlit run app.py` instead for an interactive web version
with a driver-comparison tool.
"""

import argparse
import os

import charts


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze an F1 season and generate charts.")
    parser.add_argument("season", type=int, help="Season to analyze, e.g. 2023")
    parser.add_argument("--top", type=int, default=8, help="Number of drivers to show in charts (default: 8)")
    parser.add_argument("--output", type=str, default="charts", help="Folder to save the charts in")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)
    print(f"[*] Fetching data for the {args.season} season (Jolpica-F1 API)...")

    fig1 = charts.build_driver_standings_fig(args.season, args.top)
    path1 = os.path.join(args.output, f"driver_standings_{args.season}.png")
    fig1.savefig(path1, dpi=150)
    print(f"[+] Saved driver standings: {path1}")

    fig2 = charts.build_points_progression_fig(args.season, args.top)
    path2 = os.path.join(args.output, f"points_progression_{args.season}.png")
    fig2.savefig(path2, dpi=150)
    print(f"[+] Saved points progression: {path2}")

    fig3 = charts.build_constructor_standings_fig(args.season)
    path3 = os.path.join(args.output, f"constructor_standings_{args.season}.png")
    fig3.savefig(path3, dpi=150)
    print(f"[+] Saved constructor standings: {path3}")

    print("\nDone! Check the '" + args.output + "' folder for your charts.")


if __name__ == "__main__":
    main()
