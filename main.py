#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot from /input/<id>.in and writes {"ranked": [...]} to
/output/<id>.out. The program picks the eligible games (visits < 25000)
it expects to reach 100,000 visits within the 30 days after the snapshot.

Method (calibrated on the kit's 12 public practice snapshots):
- A game's recent level is the median of its last 7 daily visits, which
  ignores one-day spikes. Its sustained growth is the smaller of two
  log-linear slopes -- the last 7 days with the single biggest day
  winsorized, and the last 4 days on their own -- so a spike a few days
  old that is already fading does not look like growth either.
- Projected 30-day visits come from a damped exponential extrapolation
  of that level and growth, multiplied by a staying-power factor from
  the favorites share and the average session length (both predict
  breakouts strongly among fast growers).
- Only games whose projected total reaches 100,000 are picked, best
  first, at most 10.
- Week kind is estimated from the established games (visits >= 25000):
  in a week where nothing broke out, the platform drifts down and the
  established games' median recent slope is clearly negative. When the
  drift is down and that median slope is below -0.018, the answer is an
  empty list, because any pick scores 0 on a no-breakout week.
- New launches (under 7 days of history) are only trusted in buoyant
  weeks, and only when their short series is rising and their level is
  already substantial.

Deterministic, no network, no randomness, stdlib only.
"""

import json
import math
import os
import statistics

INPUT_DIR = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
OUTPUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

ELIGIBLE_MAX = 25000
TARGET = 100000
MAX_PICKS = 10
FORECAST_DAYS = 30

# Calibrated constants (see module docstring).
GROWTH_DAMP = 1.0
GROWTH_CAP = 0.12
GROWTH_FLOOR = -0.02
PICK_THRESHOLD = 1.1
FAV_WEIGHT = 9.0
SESS_WEIGHT = 0.03
EMPTY_DRIFT = 1.0
EMPTY_SLOPE = -0.018
NEW_MIN_LEVEL = 400
NEW_MIN_DRIFT = 1.1


def median(values):
    return statistics.median(values) if values else 0.0


def log_slope(values):
    """Log-linear slope of a short daily series (per day)."""
    if len(values) < 3:
        return 0.0
    xs = list(range(len(values)))
    ys = [math.log(v + 1.0) for v in values]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def winsorized_slope(values):
    """Log slope of the last days with the single biggest day tamed.

    A one-day spike that then fades must not read as sustained growth,
    so the biggest day is replaced by the second biggest before fitting.
    """
    if len(values) < 3:
        return 0.0
    w = list(values)
    top = max(w)
    w[w.index(top)] = sorted(w)[-2]
    return log_slope(w)


def recent_slope(values):
    """Log slope of the last 4 days; 0 when fewer than 4 days exist."""
    if len(values) < 4:
        return 0.0
    return log_slope(values[-4:])


def week_signals(games):
    """Platform drift and median recent slope of established games."""
    established = [
        g for g in games
        if g.get("visits", 0) >= ELIGIBLE_MAX and len(g.get("daily_visits") or []) >= 14
    ]
    if not established:
        return 1.0, 0.0
    first = sum(sum(g["daily_visits"][:7]) for g in established)
    last = sum(sum(g["daily_visits"][7:]) for g in established)
    drift = last / first if first > 0 else 1.0
    slopes = [log_slope(g["daily_visits"][-7:]) for g in established]
    return drift, statistics.median(slopes)


def project_ratio(game, drift):
    """Projected (visits + next-30-days visits) / 100000, or None to skip."""
    daily = game.get("daily_visits") or []
    nonzero = [i for i, v in enumerate(daily) if v > 0]
    if not nonzero:
        return None
    seg = daily[nonzero[0]:]
    history = len(seg)
    last7 = seg[-7:]
    level = median(last7)

    if history >= 7:
        # The recent trend must agree with the week-long trend: a spike
        # a few days old shows up in the 7-day slope but is already
        # falling in the last 4 days, so take the smaller of the two.
        growth = min(winsorized_slope(last7), recent_slope(last7))
    else:
        # A brand-new launch: only trust it in a buoyant week, rising,
        # and already at a substantial daily level.
        if level < NEW_MIN_LEVEL or drift < NEW_MIN_DRIFT:
            return None
        if seg[-1] < seg[0] * 0.8:
            return None
        growth = 0.0 if history <= 2 else min(
            winsorized_slope(last7), recent_slope(last7)
        ) * 0.6

    eff = max(GROWTH_FLOOR, min(GROWTH_CAP, growth * GROWTH_DAMP))
    projected = sum(level * math.exp(eff * t) for t in range(FORECAST_DAYS))

    visits = game.get("visits", 0)
    fav_rate = game.get("favorites", 0) / visits if visits > 0 else 0.0
    session = game.get("avg_session_min") or 10.0
    quality = (0.7 + FAV_WEIGHT * fav_rate) * (0.8 + SESS_WEIGHT * min(session, 30.0))
    quality = max(0.5, min(quality, 2.4))
    return (visits + projected * quality) / TARGET


def rank(snapshot):
    games = snapshot.get("games") or []
    drift, med_slope = week_signals(games)
    if drift < EMPTY_DRIFT and med_slope < EMPTY_SLOPE:
        return []
    scored = []
    for game in games:
        if game.get("visits", 0) >= ELIGIBLE_MAX:
            continue
        ratio = project_ratio(game, drift)
        if ratio is None:
            continue
        scored.append((ratio, game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for ratio, gid in scored if ratio >= PICK_THRESHOLD][:MAX_PICKS]


def main():
    inputs = sorted(f for f in os.listdir(INPUT_DIR) if f.endswith(".in"))
    if not inputs:
        raise SystemExit("no .in file in /input")
    name = inputs[0]
    case_id = name[:-3]
    with open(os.path.join(INPUT_DIR, name), "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank(snapshot)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, case_id + ".out"), "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
