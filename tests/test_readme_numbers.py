"""The headline table in README.md must match the stored result tables (fails when a number drifts)."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _line_with(text: str) -> str:
    hits = [ln for ln in README.splitlines() if text in ln]
    assert hits, f"README.md has no line containing {text!r}"
    return hits[0]


def test_headline_scores_match_forecast_scores_csv():
    scores = pd.read_csv(ROOT / "results" / "tables" / "forecast_scores.csv").set_index("label")
    expected = {
        "Yesterday's smile carried forward": scores.loc["yesterday's smile", "test_mean"],
        "Yesterday's smile, time-scaled": scores.loc["time-scaled smile", "test_mean"],
        "Double Heston, no jumps, plus yesterday's misfit": scores.loc["diffusion DH + misfit", "test_mean"],
        "Single Heston, plus yesterday's misfit": scores.loc["Heston + misfit", "test_mean"],
        "Jump model, today's state only": scores.loc["jump model", "test_mean"],
        "Jump model + yesterday's misfit": scores.loc["jump model + misfit", "test_mean"],
    }
    for text, value in expected.items():
        assert f"{value:.3f}" in _line_with(text), f"README line for {text!r} should contain {value:.3f}"


def test_linear_wing_rows_match_benchmark_strong_csv():
    s = pd.read_csv(ROOT / "results" / "benchmark_strong" / "summary.csv")
    s = s[s["quotes"] == "all"].set_index("benchmark")
    ref = s.loc["linear_wing k=3 lam=1 (reference)"]
    tuned = s.loc["(a) linear_wing k=6 lam=1.25"]
    assert f"{ref['benchmark_rmse']:.3f}" in _line_with("with the wings continued linearly")
    assert f"{ref['model_minus_benchmark']:.3f}" in _line_with("Jump model + yesterday's misfit")
    assert f"{tuned['model_minus_benchmark']:+.4f}" in _line_with("Jump model + yesterday's misfit")
    # the tie must be stated: no sentence may claim the stronger benchmarks are untested
    assert "untested" not in README
