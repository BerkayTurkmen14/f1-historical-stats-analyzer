import unittest

import plotly.graph_objects as go

import charts


CARBON_THEME = {
    "bg": "#0D0D0F",
    "card_bg": "#16161A",
    "input_bg": "#1B1B21",
    "row_alt": "#1D1D23",
    "text": "#F2F2F5",
    "accent": "#FF1E00",
    "accent_soft": "rgba(255, 30, 0, 0.14)",
    "accent2": "#C9C9C9",
    "muted": "#8F8F9A",
    "border": "#2B2B34",
    "shadow": "0 6px 24px rgba(0, 0, 0, 0.44)",
    "is_dark": True,
}


class TestChartsBuilders(unittest.TestCase):
    def test_constructor_share_donut_hides_tiny_slice_labels(self):
        standings = [
            {"Constructor": {"name": "Mercedes"}, "points": "500"},
            {"Constructor": {"name": "Ferrari"}, "points": "480"},
            {"Constructor": {"name": "Haas F1 Team"}, "points": "20"},
        ]
        fig = charts.build_constructor_share_plotly(standings, CARBON_THEME, 2026)
        pie = fig.data[0]
        # 20 / 1000 = 2.0% < 4.5% threshold -> empty slice label
        self.assertEqual(pie.text[2], "")
        self.assertTrue(pie.text[0].endswith("%"))

    def test_backtest_scatter_ticks_respect_grid_size(self):
        rows = [
            {
                "driver_code": f"D{i:02d}",
                "driver_name": f"Driver {i}",
                "team_name": "Ferrari",
                "team_color": "#DC0000",
                "grid_position": i,
                "predicted_position": i,
                "finishing_position": i,
            }
            for i in range(1, 21)
        ]
        fig = charts.build_backtest_scatter_plotly(rows, "Monaco GP", CARBON_THEME)
        self.assertEqual(max(fig.layout.yaxis.tickvals), 20)

    def test_animated_plotly_html_includes_card_border(self):
        fig = go.Figure(go.Bar(x=["A", "B"], y=[10, 20]))
        html = charts.build_animated_plotly_html(
            fig,
            bg_color=CARBON_THEME["bg"],
            text_color=CARBON_THEME["text"],
            border_color=CARBON_THEME["border"],
        )
        self.assertIn("border-radius: 12px", html)
        self.assertIn(CARBON_THEME["border"], html)
        self.assertIn("Plotly.newPlot", html)

    def test_ambient_cursor_html_supports_all_modes(self):
        for mode in ("dot_matrix", "constellation", "aero_flow", "off"):
            html = charts.build_ambient_cursor_html(CARBON_THEME["accent"], True, mode=mode)
            self.assertIn(f'"mode": "{mode}"', html)
            self.assertIn("f1-ambient-canvas", html)

    def test_season_duel_html_renders_tooltips(self):
        rows = [
            {"label": "Qualifying H2H", "v1": "12", "v2": "8", "p1": 100.0, "p2": 66.7, "win": 1, "tip": "One-lap pace."}
        ]
        html = charts.build_season_duel_html("ANT", "#00D2BE", "VER", "#3671C6", rows, CARBON_THEME, "2026 Duel")
        self.assertIn("One-lap pace.", html)
        self.assertIn("2026 Duel", html)


if __name__ == "__main__":
    unittest.main()
