# GPX Multi-Day Hiking Trip Planner

A CLI tool that parses GPX files, calculates trail effort using distance + elevation, and splits a trail into multi-day hiking plans. Works with any trail — not just the AT. Optionally snaps day endpoints to real shelter/campsite locations and provides calorie, water, and electrolyte estimates.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

### Basic: split by number of days

```bash
gpx-plan gpx_files/my_trail.gpx --days 3
```

```
============================================================
  Trail: Appalachian Trail: Pen Mar Park to Harpers Ferry
============================================================
  Distance:        39.8 mi
  Elev Gain:       6699 ft
  Elev Loss:       7677 ft
  Est. Time:    25h 43m
============================================================

 Day | Dist (mi) | Gain (ft) | Loss (ft) | Est. Time | Start Elev |   End Elev
------------------------------------------------------------------------------
   1 |      12.0 |      2878 |      2287 |     9h 8m |       1247 |       1838
   2 |      13.4 |      2166 |      2668 |     9h 8m |       1838 |       1335
   3 |      14.4 |      1654 |      2722 |     9h 8m |       1335 |        268
```

Days are split by **equal effort**, not equal distance. Steeper days get fewer miles.

### Snap to shelters

Provide a shelters GPX file (waypoints) to end each day at a real campsite:

```bash
gpx-plan gpx_files/my_trail.gpx --days 4 --shelters shelters/shelters.gpx
```

```
  Shelters along trail (6 found):
    mi   4.7  Raven Rock
    mi   9.3  Ensign Cowall
    mi  17.5  Pine Knob
    mi  25.0  Rocky Run
    mi  29.6  Crampton Gap
    mi  33.6  Ed Garvey

 Day | Dist (mi) | Gain (ft) | Loss (ft) | Est. Time | Start Elev |   End Elev | Off-Trail | Camp At
----------------------------------------------------------------------------------------------------
   1 |       9.3 |      2122 |      1980 |    6h 59m |       1247 |       1389 |   0.01 mi | Ensign Cowall
   2 |       8.2 |      1313 |      1291 |    5h 33m |       1389 |       1411 |   0.13 mi | Pine Knob
   3 |      12.1 |      2209 |      2443 |    8h 29m |       1411 |       1177 |   0.19 mi | Crampton Gap
   4 |      10.2 |      1054 |      1963 |    6h 22m |       1177 |        268 |         — | (end of trail)
```

The **Off-Trail** column shows how far each shelter is from the nearest trail point.

### Auto-plan with max hours per day

Don't know how many days you need? Use `--max-hours` and the tool figures it out:

```bash
gpx-plan gpx_files/The_Appalachian_Trail_Georgia_to_Maine.gpx --max-hours 8 --shelters shelters/shelters.gpx
```

```
  Auto-plan: 237 days at ~8.0h max effort/day

 Day | Dist (mi) | Gain (ft) | Loss (ft) | Est. Time | Start Elev |   End Elev | Off-Trail | Camp At
----------------------------------------------------------------------------------------------------
   1 |       7.4 |      2949 |      2303 |    6h 93m |       3782 |       4410 |   0.07 mi | Hawk Mountain
   2 |       7.2 |      2488 |      2775 |    6h 35m |       4410 |       4123 |   0.04 mi | Gooch Mountain
 ...
 237 |       4.3 |      4207 |        33 |    6h 22m |       1073 |       5246 |         — | (end of trail)
```

Each day stays under the effort cap, ending at the last shelter before exceeding it. If shelters are spaced further apart than the budget allows, the tool pushes to the next available one.

### Calorie and fueling estimates

Add `--body-weight` and `--pack-weight` to get calorie, water, and electrolyte recommendations. Add `--temp` to adjust for heat:

```bash
gpx-plan gpx_files/my_trail.gpx --max-hours 8 --shelters shelters/shelters.gpx \
  --body-weight 180 --pack-weight 30 --temp 85
```

```
  Fueling Guide (at 85°F)

   Day | Est. Time | Total Cal | Cal/hr | Water (L) | Sodium (mg)
  ---------------------------------------------------------------
     1 |    6h 27m |     4,414 |    322 |       9.5 |       5,079
     2 |    5h 14m |     3,890 |    297 |       7.7 |       4,115
     3 |    7h 56m |     4,797 |    310 |      11.7 |       6,246
     4 |     6h 6m |     4,088 |    286 |       9.0 |       4,807

  * Cal/hr = activity calories only (eat this while hiking)
  * Total Cal = activity + BMR (total food needed for the day)
  * Water/sodium scaled by body+pack weight and temperature
```

### Any trail, not just the AT

The tool works with any GPX file. Download tracks from AllTrails, Gaia GPS, CalTopo, or any other source.

**Multi-day backpacking trip (Half Dome, 2 days):**

```bash
gpx-plan gpx_files/half_dome.gpx --days 2 --body-weight 180 --pack-weight 30 --temp 75
```

**Day hike fueling reference (Death Valley):**

```bash
gpx-plan gpx_files/golden_canyon.gpx --days 1 --body-weight 180 --pack-weight 10 --temp 95
```

**Weekend trip with auto-planning (Olympic National Park):**

```bash
gpx-plan gpx_files/enchanted_valley.gpx --max-hours 6 --body-weight 160 --pack-weight 25 --temp 65
```

The `--shelters` flag is optional and works with any GPX file containing `<wpt>` waypoint tags — not just AT shelters. You can create or find campsite waypoint files for any trail system.

## Effort formula

```
effort_hours = distance_mi / 2 + elevation_gain_ft / 1000 * 0.75 + elevation_loss_ft / 1000 * 0.1
```

- 2 mph base hiking pace
- +45 min per 1,000 ft of elevation gain
- +6 min per 1,000 ft of elevation loss (downhill penalty)

## Calorie formula

- **Activity**: 80 cal/mile base (scaled by total weight / 160 lbs) + 30 cal per 100 ft gain + 10 cal per 100 ft loss
- **BMR**: ~13 cal/lb/day added to each day's total
- **Water**: 0.75 L/hr base, scaled by weight and temperature
- **Sodium**: 400 mg/hr base, scaled by weight and temperature
- **Heat multiplier**: +2% per degree above 60°F

## File setup

- Drop GPX trail files in `gpx_files/`
- Drop shelter/campsite GPX waypoint files in `shelters/`
- Shelter GPX files can be downloaded from [tnlandforms.us](https://tnlandforms.us/at/) (full AT shelter dataset)

## Options

| Flag | Description |
|---|---|
| `--days N` | Split into N days of equal effort |
| `--max-hours H` | Auto-plan: cap each day at H effort-hours |
| `--shelters FILE` | Snap day endpoints to shelters from a GPX waypoint file |
| `--body-weight LBS` | Body weight in lbs (enables calorie/fueling estimates) |
| `--pack-weight LBS` | Pack weight in lbs (default: 0) |
| `--temp F` | Average ambient temperature in °F (adjusts water/electrolyte estimates) |

If neither `--days` nor `--max-hours` is provided, you'll be prompted for number of days.
