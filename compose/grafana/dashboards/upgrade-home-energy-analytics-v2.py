#!/usr/bin/env python3
import json
import shutil
from copy import deepcopy
from datetime import datetime
from pathlib import Path

PATH = Path("/srv/compose/grafana/dashboards/home-energy-analytics-v2.json")
if not PATH.exists():
    raise SystemExit(f"Dashboard not found: {PATH}")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
backup = PATH.with_name(f"{PATH.stem}.backup-{stamp}.json")
shutil.copy2(PATH, backup)

dashboard = json.loads(PATH.read_text(encoding="utf-8"))
panels = dashboard.get("panels", [])
by_id = {p.get("id"): p for p in panels}

# Remove explanatory/help prose panels and the final prose-only section.
remove_ids = {2, 18, 26, 34, 41, 48, 51, 56, 57, 58}
panels = [p for p in panels if p.get("id") not in remove_ids]
by_id = {p.get("id"): p for p in panels}

def place(pid, x, y, w, h):
    p = by_id[pid]
    p["gridPos"] = {"x": x, "y": y, "w": w, "h": h}

def fixed_color(pid, color):
    p = by_id[pid]
    defaults = p.setdefault("fieldConfig", {}).setdefault("defaults", {})
    defaults["color"] = {"mode": "fixed", "fixedColor": color}
    opts = p.setdefault("options", {})
    if p.get("type") == "stat":
        opts["colorMode"] = "value"

def repair_flux(query):
    replacements = {
        "else\\n        0daily =": "else\\n        0\\n\\ndaily =",
        "else\\n        0array.from": "else\\n        0\\n\\narray.from",
        "else\\n        0cycleTotal =": "else\\n        0\\n\\ncycleTotal =",
        "  }))|> map": "  }))\\n  |> map",
    }
    for old, new in replacements.items():
        query = query.replace(old, new)
    return query

for p in panels:
    for t in p.get("targets", []):
        if isinstance(t.get("query"), str):
            t["query"] = repair_flux(t["query"])

# Dashboard metadata.
dashboard["description"] = (
    "Tall report-style household energy analytics covering executive status, "
    "consumption, billing cycle, grid dependency, energy independence, source mix, "
    "and household load behaviour."
)
dashboard["version"] = int(dashboard.get("version", 0)) + 1
dashboard["editable"] = True
dashboard["refresh"] = "1m"

# 1. Executive summary: 4 rows x 4 cards.
place(1, 0, 0, 24, 1)
by_id[1]["title"] = "1 · Executive Summary"

executive_rows = [
    [3, 4, 5, 6],
    [7, 8, 9, 10],
    [11, 12, 13, 14],
    [15, 16, 29, 30],
]
for row_idx, ids in enumerate(executive_rows):
    y = 1 + row_idx * 4
    for col_idx, pid in enumerate(ids):
        place(pid, col_idx * 6, y, 6, 4)

# Consistent semantic colors.
fixed_color(5, "green")   # PV
fixed_color(6, "yellow")  # Grid
fixed_color(8, "blue")    # Battery

# 2. Household consumption: chart first, cards below.
place(17, 0, 17, 24, 1)
place(19, 0, 18, 24, 9)
consumption_cards = [
    (20, 0, 5),
    (21, 5, 5),
    (22, 10, 5),
    (23, 15, 4),
    (24, 19, 5),
]
for pid, x, w in consumption_cards:
    place(pid, x, 27, w, 5)

# 3. Billing cycle.
place(25, 0, 32, 24, 1)
place(27, 0, 33, 24, 9)
place(28, 0, 42, 24, 9)
place(31, 0, 51, 12, 5)
place(32, 12, 51, 12, 5)

# 4. Grid dependency.
place(33, 0, 56, 24, 1)
place(35, 0, 57, 24, 9)
for idx, pid in enumerate([36, 37, 38, 39]):
    place(pid, idx * 6, 66, 6, 5)

# Replace split grid queries with one continuous series to eliminate uneven gaps.
grid_panel = by_id[35]
grid_panel["targets"] = [{
    "refId": "A",
    "legendFormat": "Grid Supply",
    "query": """import "timezone"

option location = timezone.location(name: "Asia/Manila")

from(bucket: "home_energy")
  |> range(start: -8d)
  |> filter(fn: (r) =>
      r._measurement == "home_energy" and
      r._field == "daily_grid_import_kwh"
  )
  |> aggregateWindow(
      every: 1d,
      fn: last,
      createEmpty: false,
      timeSrc: "_start"
  )
  |> group()
  |> tail(n: 7)
  |> sort(columns: ["_time"])
  |> map(fn: (r) => ({
      _time: r._time,
      _field: "Grid Supply",
      _value: float(v: r._value)
  }))"""
}]
grid_panel["fieldConfig"]["defaults"]["color"] = {"mode": "thresholds"}
grid_panel["fieldConfig"]["defaults"]["thresholds"] = {
    "mode": "absolute",
    "steps": [
        {"color": "green", "value": None},
        {"color": "red", "value": 10}
    ]
}
grid_panel["fieldConfig"]["overrides"] = []
grid_panel["options"]["barWidth"] = 0.62
grid_panel["options"]["groupWidth"] = 0.82
grid_panel["options"]["stacking"] = "none"

# 5. Energy independence.
place(40, 0, 71, 24, 1)
place(42, 0, 72, 24, 9)
for idx, pid in enumerate([43, 44, 45, 46]):
    place(pid, idx * 6, 81, 6, 5)

# 6. Household energy sources: clustered bars with fixed colors.
place(47, 0, 86, 24, 1)
place(49, 0, 87, 24, 10)
sources = by_id[49]
sources["options"]["stacking"] = "none"
sources["options"]["barWidth"] = 0.58
sources["options"]["groupWidth"] = 0.82
sources["fieldConfig"]["defaults"]["color"] = {"mode": "palette-classic"}
sources["fieldConfig"]["overrides"] = [
    {
        "matcher": {"id": "byName", "options": "PV Direct"},
        "properties": [
            {"id": "color", "value": {"mode": "fixed", "fixedColor": "green"}}
        ],
    },
    {
        "matcher": {"id": "byName", "options": "Battery Supply"},
        "properties": [
            {"id": "color", "value": {"mode": "fixed", "fixedColor": "blue"}}
        ],
    },
    {
        "matcher": {"id": "byName", "options": "Grid Supply"},
        "properties": [
            {"id": "color", "value": {"mode": "fixed", "fixedColor": "yellow"}}
        ],
    },
]

# 7. Household load and behaviour.
place(50, 0, 97, 24, 1)
place(52, 0, 98, 24, 10)
place(53, 0, 108, 8, 5)
place(54, 8, 108, 8, 5)
place(55, 16, 108, 8, 5)

# Peak today: compare with recent daily-peak normal and return percent delta.
by_id[53]["title"] = "Peak vs 7-Day Normal"
by_id[53]["description"] = "Percentage difference between today's peak load and the average daily peak over the prior seven days."
by_id[53]["targets"][0]["query"] = """import "date"
import "timezone"

option location = timezone.location(name: "Asia/Manila")

todayStart = date.truncate(t: now(), unit: 1d, location: location)

todayPeak = from(bucket: "home_energy")
  |> range(start: todayStart)
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "load_power_w")
  |> group()
  |> max()
  |> map(fn: (r) => ({key: "peak", today: float(v: r._value)}))

normalPeak = from(bucket: "home_energy")
  |> range(start: -8d, stop: todayStart)
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "load_power_w")
  |> aggregateWindow(every: 1d, fn: max, createEmpty: false, timeSrc: "_start")
  |> group()
  |> mean()
  |> map(fn: (r) => ({key: "peak", normal: float(v: r._value)}))

join(tables: {today: todayPeak, normal: normalPeak}, on: ["key"])
  |> map(fn: (r) => ({
      _time: now(),
      _field: "Peak vs 7-Day Normal",
      _value: if r.normal <= 0.0 then 0.0 else 100.0 * (r.today - r.normal) / r.normal
  }))"""
by_id[53]["fieldConfig"]["defaults"]["unit"] = "percent"
by_id[53]["fieldConfig"]["defaults"]["decimals"] = 1
by_id[53]["fieldConfig"]["defaults"]["thresholds"] = {
    "mode": "absolute",
    "steps": [
        {"color": "green", "value": None},
        {"color": "red", "value": 0}
    ]
}

# Overnight baseline: compare current overnight baseline with previous six-day normal.
by_id[55]["title"] = "Baseline vs 7-Day Normal"
by_id[55]["description"] = "Percentage difference between the latest overnight baseline and the preceding six-day overnight baseline."
by_id[55]["targets"][0]["query"] = """import "date"
import "timezone"

option location = timezone.location(name: "Asia/Manila")

todayStart = date.truncate(t: now(), unit: 1d, location: location)
latestStart = date.sub(d: 1d, from: todayStart, location: location)

latest = from(bucket: "home_energy")
  |> range(start: latestStart, stop: todayStart)
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "load_power_w")
  |> filter(fn: (r) => {
      hour = date.hour(t: r._time, location: location)
      return hour >= 1 and hour < 5
  })
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> group()
  |> quantile(q: 0.25, method: "estimate_tdigest")
  |> map(fn: (r) => ({key: "baseline", latest: float(v: r._value)}))

normal = from(bucket: "home_energy")
  |> range(start: -8d, stop: latestStart)
  |> filter(fn: (r) => r._measurement == "home_energy" and r._field == "load_power_w")
  |> filter(fn: (r) => {
      hour = date.hour(t: r._time, location: location)
      return hour >= 1 and hour < 5
  })
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> group()
  |> quantile(q: 0.25, method: "estimate_tdigest")
  |> map(fn: (r) => ({key: "baseline", normal: float(v: r._value)}))

join(tables: {latest: latest, normal: normal}, on: ["key"])
  |> map(fn: (r) => ({
      _time: now(),
      _field: "Baseline vs 7-Day Normal",
      _value: if r.normal <= 0.0 then 0.0 else 100.0 * (r.latest - r.normal) / r.normal
  }))"""
by_id[55]["fieldConfig"]["defaults"]["unit"] = "percent"
by_id[55]["fieldConfig"]["defaults"]["decimals"] = 1
by_id[55]["fieldConfig"]["defaults"]["thresholds"] = {
    "mode": "absolute",
    "steps": [
        {"color": "green", "value": None},
        {"color": "red", "value": 0}
    ]
}

# Clean up ordering by vertical position, then horizontal position.
panels.sort(key=lambda p: (
    p.get("gridPos", {}).get("y", 0),
    p.get("gridPos", {}).get("x", 0),
    p.get("id", 0),
))
dashboard["panels"] = panels

# Validate JSON serialization before replacing the live file.
rendered = json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n"
json.loads(rendered)
PATH.write_text(rendered, encoding="utf-8")

print(f"Updated: {PATH}")
print(f"Backup:  {backup}")
print("Restart Grafana with: sudo docker restart grafana")
