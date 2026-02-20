"""Output formatting for trail summary and day-by-day breakdown."""


def format_time(hours: float) -> str:
    """Format decimal hours as 'Xh Ym'."""
    h = int(hours)
    m = round((hours - h) * 60)
    if h == 0:
        return f"{m}m"
    return f"{h}h {m}m"


def print_summary(
    trail_name: str, points: list[dict], total_effort: float,
    total_calories: int | None = None,
) -> None:
    """Print overall trail summary."""
    total_dist = points[-1]["distance_mi"]
    total_gain = sum(p["seg_gain_ft"] for p in points)
    total_loss = sum(p["seg_loss_ft"] for p in points)

    print(f"\n{'=' * 60}")
    print(f"  Trail: {trail_name}")
    print(f"{'=' * 60}")
    print(f"  Distance:    {total_dist:>8.1f} mi")
    print(f"  Elev Gain:   {total_gain:>8.0f} ft")
    print(f"  Elev Loss:   {total_loss:>8.0f} ft")
    print(f"  Est. Time:   {format_time(total_effort):>8s}")
    if total_calories is not None:
        print(f"  Calories:    {total_calories:>8,}")
    print(f"{'=' * 60}")


def print_day_table(days: list[dict], total_distance: float, total_effort: float) -> None:
    """Print per-day breakdown as a formatted table."""
    has_shelters = any(d.get("shelter") for d in days)
    has_calories = any(d.get("calories") for d in days)

    header = (
        f"{'Day':>4} | {'Dist (mi)':>9} | {'Gain (ft)':>9} | {'Loss (ft)':>9} | "
        f"{'Est. Time':>9} | {'Dist %':>6} | {'Effort %':>8}"
    )
    if has_calories:
        header += f" | {'Calories':>8}"
    header += f" | {'Start Elev':>10} | {'End Elev':>10}"
    if has_shelters:
        header += f" | {'Off-Trail':>9} | {'Camp At'}"
    print(f"\n{header}")
    print("-" * len(header))

    cum_dist = 0.0
    cum_effort = 0.0
    for d in days:
        cum_dist += d["distance_mi"]
        cum_effort += d["effort_hours"]
        dist_pct = cum_dist / total_distance * 100 if total_distance else 0
        effort_pct = cum_effort / total_effort * 100 if total_effort else 0

        row = (
            f"{d['day']:>4} | {d['distance_mi']:>9.1f} | {d['gain_ft']:>9.0f} | "
            f"{d['loss_ft']:>9.0f} | {format_time(d['effort_hours']):>9s} | "
            f"{dist_pct:>5.1f}% | {effort_pct:>7.1f}%"
        )
        if has_calories:
            row += f" | {d['calories']:>8,.0f}"
        row += f" | {d['start_elev_ft']:>10.0f} | {d['end_elev_ft']:>10.0f}"
        if has_shelters:
            off_trail = d.get("shelter_off_trail_mi")
            off_str = f"{off_trail:.2f} mi" if off_trail is not None else "—"
            shelter = d.get("shelter") or "(end of trail)"
            row += f" | {off_str:>9} | {shelter}"
        print(row)

    print()


def print_fueling_table(days: list[dict], temp_f: float | None = None) -> None:
    """Print per-day fueling recommendations."""
    header = (
        f"{'Day':>4} | {'Est. Time':>9} | {'Total Cal':>9} | "
        f"{'Cal/hr':>6} | {'Water (L)':>9} | {'Sodium (mg)':>11}"
    )
    title = "Fueling Guide"
    if temp_f is not None:
        title += f" (at {temp_f:.0f}°F)"
    print(f"  {title}\n")
    print(f"  {header}")
    print(f"  {'-' * len(header)}")

    for d in days:
        row = (
            f"{d['day']:>4} | {format_time(d['effort_hours']):>9s} | "
            f"{d['calories']:>9,.0f} | "
            f"{d['cal_per_hour']:>6.0f} | {d['water_liters']:>9.1f} | "
            f"{d['sodium_mg']:>11,.0f}"
        )
        print(f"  {row}")

    print()
    print("  * Cal/hr = activity calories only (eat this while hiking)")
    print("  * Total Cal = activity + BMR (total food needed for the day)")
    print("  * Water/sodium scaled by body+pack weight and temperature")
    print()


def print_hourly_breakdown(day_num: int, hourly: list[dict]) -> None:
    """Print hour-by-hour fueling breakdown for a single day."""
    header = (
        f"{'Hour':>5} | {'Dist (mi)':>9} | {'Gain (ft)':>9} | {'Loss (ft)':>9} | "
        f"{'Calories':>8} | {'Water (L)':>9} | {'Sodium (mg)':>11}"
    )
    print(f"  Day {day_num} — Hourly Breakdown\n")
    print(f"  {header}")
    print(f"  {'-' * len(header)}")

    for h in hourly:
        row = (
            f"{h['hour']:>5} | {h['distance_mi']:>9.1f} | {h['gain_ft']:>9.0f} | "
            f"{h['loss_ft']:>9.0f} | {h['calories']:>8,.0f} | "
            f"{h['water_liters']:>9.1f} | {h['sodium_mg']:>11,.0f}"
        )
        print(f"  {row}")

    print()


def print_shelters(shelters: list[dict], points: list[dict]) -> None:
    """Print list of shelters found along the trail."""
    print(f"\n  Shelters along trail ({len(shelters)} found):")
    for s in shelters:
        mile = points[s["trail_idx"]]["distance_mi"]
        print(f"    mi {mile:>5.1f}  {s['name']}")
    print()
