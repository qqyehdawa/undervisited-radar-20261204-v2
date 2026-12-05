#!/usr/bin/env python3
"""Undervisited Radar entry: deterministic geometric rank aggregation."""

import json
import math
import os
from pathlib import Path


# These constants are selected from leave-one-case-out validation on the kit.
DRIFT_GATE = 0.93
EPSILON = 0.05
LOW_DRIFT_CUTOFF = 1.03
MID_DRIFT_CUTOFF = 1.15


def mean(values):
    return sum(values) / len(values) if values else 0.0


def drift(game):
    series = game.get("daily_visits", [])
    if len(series) < 4:
        return 1.0
    return (mean(series[-3:]) + 3.0) / (mean(series[:-3]) + 3.0)


def median(values):
    values = sorted(values)
    n = len(values)
    if not n:
        return 0.0
    middle = n // 2
    return values[middle] if n % 2 else (values[middle - 1] + values[middle]) / 2.0


def rank_unit(games, signal):
    """Return descending ordinal ranks in [0, 1], with ID as a stable tiebreak."""
    n = len(games)
    ordered = sorted(games, key=lambda game: (-signal(game), str(game.get("id", ""))))
    if n == 1:
        return {str(ordered[0]["id"]): 1.0}
    return {str(game["id"]): 1.0 - position / (n - 1) for position, game in enumerate(ordered)}


def ranked_ids(snapshot):
    games = snapshot.get("games", [])
    overall_drift = median([drift(game) for game in games])
    if overall_drift < DRIFT_GATE:
        return []

    eligible = [game for game in games if float(game.get("visits", 0)) < 25000]
    if not eligible:
        return []

    def level(game):
        return math.log1p(max(0.0, mean(game.get("daily_visits", [])[-3:])))

    def growth(game):
        series = game.get("daily_visits", [])
        return math.log((mean(series[-3:]) + 3.0) / (mean(series[:3]) + 3.0))

    def engagement(game):
        return float(game.get("favorites", 0)) / (float(game.get("visits", 0)) + 1.0)

    def session(game):
        return float(game.get("avg_session_min", 0))

    def recency(game):
        series = game.get("daily_visits", [])
        return (float(series[-1]) / max(series)) if series and max(series) > 0 else 0.0

    ranks = [rank_unit(eligible, signal) for signal in (level, growth, engagement, session, recency)]
    scores = {}
    for game in eligible:
        game_id = str(game["id"])
        product = 1.0
        for signal_ranks in ranks:
            product *= signal_ranks[game_id] + EPSILON
        scores[game_id] = product

    ordered = sorted(eligible, key=lambda game: (-scores[str(game["id"])], str(game["id"])))
    count = 3 if overall_drift < LOW_DRIFT_CUTOFF else 7 if overall_drift < MID_DRIFT_CUTOFF else 10
    return [str(game["id"]) for game in ordered[:count]]


def main():
    input_dir = Path(os.environ.get("INPUT_DIR", "/input"))
    output_dir = Path(os.environ.get("OUTPUT_DIR", "/output"))
    input_files = sorted(path for path in input_dir.iterdir() if path.is_file() and path.suffix == ".in")
    if not input_files:
        return
    input_file = input_files[0]
    with input_file.open(encoding="utf-8") as handle:
        snapshot = json.load(handle)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / (input_file.stem + ".out")
    with output_file.open("w", encoding="utf-8") as handle:
        json.dump({"ranked": ranked_ids(snapshot)}, handle, separators=(",", ":"))
        handle.write("\n")


if __name__ == "__main__":
    main()
