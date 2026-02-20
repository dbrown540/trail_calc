"""CLI entry point for gpx-plan."""

import argparse
import sys
from pathlib import Path

from gpx_planner.parser import parse_gpx, parse_shelters_gpx
from gpx_planner.effort import (
    add_calories_to_days,
    auto_split_by_max_hours,
    compute_cumulative_effort,
    compute_hourly_breakdown,
    split_into_days,
    split_into_days_with_shelters,
)
from gpx_planner.display import (
    print_summary,
    print_day_table,
    print_fueling_table,
    print_hourly_breakdown,
    print_shelters,
)


def main():
    parser = argparse.ArgumentParser(
        prog="gpx-plan",
        description="Split a GPX trail into equal-effort hiking days.",
    )
    parser.add_argument("file", help="Path to GPX file")
    parser.add_argument("--days", type=int, default=None, help="Number of hiking days")
    parser.add_argument(
        "--shelters", type=str, default=None,
        help="Path to shelters GPX file (snap day endpoints to nearest shelter)",
    )
    parser.add_argument(
        "--max-hours", type=float, default=None,
        help="Max effort-hours per day (auto-calculates number of days)",
    )
    parser.add_argument(
        "--body-weight", type=float, default=None,
        help="Body weight in lbs (enables calorie estimation)",
    )
    parser.add_argument(
        "--pack-weight", type=float, default=0,
        help="Pack weight in lbs (default: 0)",
    )
    parser.add_argument(
        "--temp", type=float, default=None,
        help="Average ambient temperature in °F (adjusts water/electrolyte estimates)",
    )
    parser.add_argument(
        "--hourly", action="store_true", default=False,
        help="Show hour-by-hour fueling breakdown per day (requires --body-weight)",
    )
    args = parser.parse_args()

    filepath = Path(args.file)
    if not filepath.exists():
        print(f"Error: file not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    trail = parse_gpx(str(filepath))
    points = trail["points"]
    cumulative = compute_cumulative_effort(points)
    total_effort = cumulative[-1]
    total_distance = points[-1]["distance_mi"]

    # Load shelters if provided
    shelters = None
    if args.shelters:
        shelters_path = Path(args.shelters)
        if not shelters_path.exists():
            print(f"Error: shelters file not found: {shelters_path}", file=sys.stderr)
            sys.exit(1)
        shelters = parse_shelters_gpx(str(shelters_path), points)
        if not shelters:
            print("Warning: no shelters found near the trail.", file=sys.stderr)
            shelters = None

    if args.max_hours:
        days = auto_split_by_max_hours(points, args.max_hours, shelters)
        if args.body_weight:
            add_calories_to_days(days, args.body_weight, args.pack_weight, args.temp)
        total_calories = int(sum(d["calories"] for d in days)) if args.body_weight else None
        print_summary(trail["name"], points, total_effort, total_calories)
        if shelters:
            print_shelters(shelters, points)
        print(f"  Auto-plan: {len(days)} days at ~{args.max_hours}h max effort/day")
        print_day_table(days, total_distance, total_effort)
        if args.body_weight:
            print_fueling_table(days, args.temp)
            if args.hourly:
                for d in days:
                    hourly = compute_hourly_breakdown(
                        points, d["start_idx"], d["end_idx"],
                        args.body_weight, args.pack_weight, args.temp,
                    )
                    print_hourly_breakdown(d["day"], hourly)
        return

    num_days = args.days
    if num_days is None:
        try:
            num_days = int(input("How many days for the trip? "))
        except (ValueError, EOFError):
            print("Error: invalid number of days.", file=sys.stderr)
            sys.exit(1)

    if num_days < 1:
        print("Error: need at least 1 day.", file=sys.stderr)
        sys.exit(1)

    if num_days > len(points) - 1:
        print(f"Error: too many days for {len(points)} track points.", file=sys.stderr)
        sys.exit(1)

    if shelters:
        days = split_into_days_with_shelters(points, num_days, shelters)
    else:
        days = split_into_days(points, num_days)

    if args.body_weight:
        add_calories_to_days(days, args.body_weight, args.pack_weight, args.temp)
    total_calories = int(sum(d["calories"] for d in days)) if args.body_weight else None

    print_summary(trail["name"], points, total_effort, total_calories)
    if shelters:
        print_shelters(shelters, points)
    print_day_table(days, total_distance, total_effort)
    if args.body_weight:
        print_fueling_table(days, args.temp)
        if args.hourly:
            for d in days:
                hourly = compute_hourly_breakdown(
                    points, d["start_idx"], d["end_idx"],
                    args.body_weight, args.pack_weight, args.temp,
                )
                print_hourly_breakdown(d["day"], hourly)


if __name__ == "__main__":
    main()
