# makefun-undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster that ranks undervisited Roblox games by their likelihood of
breaking out (passing 100,000 visits within 30 days). It reads one snapshot
of game records from `/input/<id>.in` and writes a ranked shortlist of at
most 10 game ids to `/output/<id>.out`.

How it works:

- **Robust level**: the median of a game's last 7 daily visits, so a
  one-day spike cannot inflate it.
- **Sustained growth**: the log-linear slope of the last 7 days with the
  single biggest day winsorized, so a spike that fades within days does
  not read as growth.
- **Projection**: a damped exponential extrapolation of level and growth
  over the next 30 days, multiplied by a staying-power factor from the
  favorites share and the average session length.
- **Pick rule**: only games whose projected total reaches 100,000 visits
  are picked, best first.
- **No-breakout gate**: the platform drift and the established games'
  median recent slope are estimated from the snapshot; when both point
  to a dead week, the answer is an empty list (any pick scores 0 then).
- **New launches** (under 7 days of history) are only trusted in buoyant
  weeks, when rising and already at a substantial daily level.

## Run it

```sh
python3 main.py
```

Calibrated on the competition kit's 12 public practice snapshots: it
passes the example and all 12 practice cases at the 0.4 bar (including
all three no-breakout weeks with an empty list).

---

<sub>Entered on [make.fun](https://make.fun/?ref=cwb0tbpy&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
