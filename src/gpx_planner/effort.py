"""Effort calculation, calorie estimation, and multi-day splitting."""

LBS_TO_KG = 0.453592
BASE_CAL_PER_MILE = 80  # ~80 cal/mile for a 160lb person on flat terrain
REFERENCE_WEIGHT_LBS = 160  # weight the base rate is calibrated to
CAL_PER_100FT_GAIN = 30  # extra calories per 100 ft elevation gain
CAL_PER_100FT_LOSS = 10  # extra calories per 100 ft elevation loss
BMR_CAL_PER_LB_PER_DAY = 13  # ~13 cal/lb/day rough BMR estimate
WATER_LITERS_PER_HOUR = 0.75  # ~0.5-1L/hr, 0.75 is moderate effort average
SODIUM_MG_PER_HOUR = 400  # ~300-500mg sodium/hr lost through sweat
HEAT_BASELINE_F = 60  # temperature at which heat multiplier is 1.0
HEAT_SCALE_PER_DEGREE = 0.02  # +2% water/sodium per degree above baseline


def estimate_bmr_daily(body_weight_lbs: float) -> float:
    """Estimate daily basal metabolic rate from body weight."""
    return body_weight_lbs * BMR_CAL_PER_LB_PER_DAY


def estimate_activity_calories(
    distance_mi: float, gain_ft: float, loss_ft: float,
    body_weight_lbs: float, pack_weight_lbs: float,
) -> float:
    """Estimate activity calories (excluding BMR) for a segment.

    Scales linearly with total carried weight (body + pack) relative to
    a 160lb reference. Adds extra cost for elevation gain and loss.
    """
    total_weight = body_weight_lbs + pack_weight_lbs
    weight_factor = total_weight / REFERENCE_WEIGHT_LBS

    flat_cal = BASE_CAL_PER_MILE * distance_mi * weight_factor
    climb_cal = CAL_PER_100FT_GAIN * (gain_ft / 100) * weight_factor
    descent_cal = CAL_PER_100FT_LOSS * (loss_ft / 100) * weight_factor

    return flat_cal + climb_cal + descent_cal


def _heat_multiplier(temp_f: float | None) -> float:
    """Scaling factor for water/sodium based on ambient temperature."""
    if temp_f is None:
        return 1.0
    return max(1.0, 1.0 + (temp_f - HEAT_BASELINE_F) * HEAT_SCALE_PER_DEGREE)


def add_calories_to_days(
    days: list[dict], body_weight_lbs: float, pack_weight_lbs: float,
    temp_f: float | None = None,
) -> None:
    """Add calorie, hydration, and electrolyte keys to each day dict in-place."""
    bmr = estimate_bmr_daily(body_weight_lbs)
    weight_factor = (body_weight_lbs + pack_weight_lbs) / REFERENCE_WEIGHT_LBS
    heat = _heat_multiplier(temp_f)
    for d in days:
        activity = estimate_activity_calories(
            d["distance_mi"], d["gain_ft"], d["loss_ft"],
            body_weight_lbs, pack_weight_lbs,
        )
        hours = d["effort_hours"]
        d["calories"] = activity + bmr
        d["cal_per_hour"] = activity / hours if hours > 0 else 0
        d["water_liters"] = hours * WATER_LITERS_PER_HOUR * weight_factor * heat
        d["sodium_mg"] = hours * SODIUM_MG_PER_HOUR * weight_factor * heat


def compute_hourly_breakdown(
    points: list[dict], start_idx: int, end_idx: int,
    body_weight_lbs: float, pack_weight_lbs: float,
    temp_f: float | None = None,
) -> list[dict]:
    """Split a day's segment into effort-hour windows with fueling stats.

    Walks through the points from start_idx to end_idx, accumulating effort.
    Each time a full effort-hour is reached, a new hourly bucket starts.

    Water and sodium scale with calorie intensity — a steep climbing hour
    produces more sweat than a flat walking hour.
    """
    weight_factor = (body_weight_lbs + pack_weight_lbs) / REFERENCE_WEIGHT_LBS
    heat = _heat_multiplier(temp_f)
    # Baseline cal/hr for flat walking at this weight (2 mi/hr × base rate × weight)
    baseline_cal_per_hour = 2 * BASE_CAL_PER_MILE * weight_factor

    hours = []
    hour_num = 0
    bucket_dist = 0.0
    bucket_gain = 0.0
    bucket_loss = 0.0
    bucket_effort = 0.0

    for i in range(start_idx + 1, end_idx + 1):
        pt = points[i]
        seg_eff = segment_effort(pt["seg_distance_mi"], pt["seg_gain_ft"], pt["seg_loss_ft"])

        bucket_dist += pt["seg_distance_mi"]
        bucket_gain += pt["seg_gain_ft"]
        bucket_loss += pt["seg_loss_ft"]
        bucket_effort += seg_eff

        # When we've accumulated >= 1 effort-hour, flush the bucket
        while bucket_effort >= 1.0:
            hour_num += 1
            activity_cal = estimate_activity_calories(
                bucket_dist, bucket_gain, bucket_loss,
                body_weight_lbs, pack_weight_lbs,
            )
            # Intensity ratio: how hard this hour is vs flat walking
            intensity = activity_cal / baseline_cal_per_hour if baseline_cal_per_hour > 0 else 1.0
            hours.append({
                "hour": hour_num,
                "distance_mi": bucket_dist,
                "gain_ft": bucket_gain,
                "loss_ft": bucket_loss,
                "effort_hours": bucket_effort,
                "calories": activity_cal,
                "water_liters": 1.0 * WATER_LITERS_PER_HOUR * intensity * heat,
                "sodium_mg": 1.0 * SODIUM_MG_PER_HOUR * intensity * heat,
            })
            bucket_effort -= 1.0
            bucket_dist = 0.0
            bucket_gain = 0.0
            bucket_loss = 0.0

    # Flush remaining partial hour
    if bucket_effort > 0.01 or bucket_dist > 0.01:
        hour_num += 1
        activity_cal = estimate_activity_calories(
            bucket_dist, bucket_gain, bucket_loss,
            body_weight_lbs, pack_weight_lbs,
        )
        intensity = activity_cal / baseline_cal_per_hour if baseline_cal_per_hour > 0 else 1.0
        frac = bucket_effort
        hours.append({
            "hour": hour_num,
            "distance_mi": bucket_dist,
            "gain_ft": bucket_gain,
            "loss_ft": bucket_loss,
            "effort_hours": bucket_effort,
            "calories": activity_cal,
            "water_liters": frac * WATER_LITERS_PER_HOUR * intensity * heat,
            "sodium_mg": frac * SODIUM_MG_PER_HOUR * intensity * heat,
        })

    return hours


def segment_effort(distance_mi: float, gain_ft: float, loss_ft: float) -> float:
    """Calculate effort in hours for a single segment.

    Formula: distance_mi / 2 + gain_ft / 1000 * 0.75 + loss_ft / 1000 * 0.1
    """
    return distance_mi / 2 + gain_ft / 1000 * 0.75 + loss_ft / 1000 * 0.1


def compute_cumulative_effort(points: list[dict]) -> list[float]:
    """Return cumulative effort array aligned with points list."""
    cumulative = [0.0]
    for pt in points[1:]:
        effort = segment_effort(pt["seg_distance_mi"], pt["seg_gain_ft"], pt["seg_loss_ft"])
        cumulative.append(cumulative[-1] + effort)
    return cumulative


def split_into_days(points: list[dict], num_days: int) -> list[dict]:
    """Split trail into num_days segments of roughly equal effort.

    Returns list of day dicts with: day, start_idx, end_idx,
    distance_mi, gain_ft, loss_ft, effort_hours, start_elev_ft, end_elev_ft
    """
    cumulative = compute_cumulative_effort(points)
    total_effort = cumulative[-1]
    effort_per_day = total_effort / num_days

    days = []
    start_idx = 0

    for day_num in range(1, num_days + 1):
        if day_num == num_days:
            end_idx = len(points) - 1
        else:
            target = effort_per_day * day_num
            # Find the point closest to this effort threshold
            end_idx = start_idx + 1
            best_idx = end_idx
            best_diff = abs(cumulative[end_idx] - target)
            for j in range(end_idx, len(points)):
                diff = abs(cumulative[j] - target)
                if diff < best_diff:
                    best_diff = diff
                    best_idx = j
            end_idx = best_idx

        # Sum stats for this day's segment
        distance = sum(points[i]["seg_distance_mi"] for i in range(start_idx + 1, end_idx + 1))
        gain = sum(points[i]["seg_gain_ft"] for i in range(start_idx + 1, end_idx + 1))
        loss = sum(points[i]["seg_loss_ft"] for i in range(start_idx + 1, end_idx + 1))
        effort = cumulative[end_idx] - cumulative[start_idx]

        days.append({
            "day": day_num,
            "start_idx": start_idx,
            "end_idx": end_idx,
            "distance_mi": distance,
            "gain_ft": gain,
            "loss_ft": loss,
            "effort_hours": effort,
            "start_elev_ft": points[start_idx]["elevation_ft"],
            "end_elev_ft": points[end_idx]["elevation_ft"],
        })

        start_idx = end_idx

    return days


def split_into_days_with_shelters(
    points: list[dict], num_days: int, shelters: list[dict]
) -> list[dict]:
    """Split trail into num_days, snapping each day's end to the nearest shelter.

    The last day always ends at the trail end (no shelter needed).
    """
    cumulative = compute_cumulative_effort(points)
    total_effort = cumulative[-1]
    effort_per_day = total_effort / num_days

    shelter_indices = [s["trail_idx"] for s in shelters]

    days = []
    start_idx = 0

    for day_num in range(1, num_days + 1):
        if day_num == num_days:
            end_idx = len(points) - 1
            shelter_name = None
        else:
            target = effort_per_day * day_num
            # Find the shelter closest to the effort target
            best_idx = None
            best_diff = float("inf")
            for si, s in enumerate(shelters):
                idx = s["trail_idx"]
                if idx <= start_idx:
                    continue
                diff = abs(cumulative[idx] - target)
                if diff < best_diff:
                    best_diff = diff
                    best_idx = si
            if best_idx is None:
                # No shelter found ahead; fall back to raw effort split
                end_idx = start_idx + 1
                for j in range(start_idx + 1, len(points)):
                    if abs(cumulative[j] - target) < abs(cumulative[end_idx] - target):
                        end_idx = j
                shelter_name = None
            else:
                end_idx = shelters[best_idx]["trail_idx"]
                shelter_name = shelters[best_idx]["name"]
                shelter_off_trail = shelters[best_idx]["distance_from_trail_mi"]

        distance = sum(points[i]["seg_distance_mi"] for i in range(start_idx + 1, end_idx + 1))
        gain = sum(points[i]["seg_gain_ft"] for i in range(start_idx + 1, end_idx + 1))
        loss = sum(points[i]["seg_loss_ft"] for i in range(start_idx + 1, end_idx + 1))
        effort = cumulative[end_idx] - cumulative[start_idx]

        days.append({
            "day": day_num,
            "start_idx": start_idx,
            "end_idx": end_idx,
            "distance_mi": distance,
            "gain_ft": gain,
            "loss_ft": loss,
            "effort_hours": effort,
            "start_elev_ft": points[start_idx]["elevation_ft"],
            "end_elev_ft": points[end_idx]["elevation_ft"],
            "shelter": shelter_name,
            "shelter_off_trail_mi": shelter_off_trail if shelter_name else None,
        })

        start_idx = end_idx

    return days


def auto_split_by_max_hours(
    points: list[dict], max_hours: float, shelters: list[dict] | None = None
) -> list[dict]:
    """Automatically determine number of days by capping each day at max_hours effort.

    If shelters are provided, each day ends at the last shelter before exceeding
    the effort cap. Otherwise, splits at the nearest track point.
    """
    cumulative = compute_cumulative_effort(points)

    days = []
    start_idx = 0
    day_num = 0

    while start_idx < len(points) - 1:
        day_num += 1
        budget = cumulative[start_idx] + max_hours

        # Find the furthest point within the effort budget
        furthest_in_budget = start_idx + 1
        for j in range(start_idx + 1, len(points)):
            if cumulative[j] <= budget:
                furthest_in_budget = j
            else:
                break

        # If we can reach the end, this is the last day
        if furthest_in_budget >= len(points) - 1:
            end_idx = len(points) - 1
            shelter_name = None
            shelter_off_trail = None
        elif shelters:
            # Find the last shelter at or before furthest_in_budget
            best_shelter = None
            for s in shelters:
                idx = s["trail_idx"]
                if start_idx < idx <= furthest_in_budget:
                    best_shelter = s

            if best_shelter is not None:
                end_idx = best_shelter["trail_idx"]
                shelter_name = best_shelter["name"]
                shelter_off_trail = best_shelter["distance_from_trail_mi"]
            else:
                # No shelter in range — push to the next available shelter
                next_shelter = None
                for s in shelters:
                    if s["trail_idx"] > start_idx:
                        next_shelter = s
                        break
                if next_shelter is not None:
                    end_idx = next_shelter["trail_idx"]
                    shelter_name = next_shelter["name"]
                    shelter_off_trail = next_shelter["distance_from_trail_mi"]
                else:
                    end_idx = len(points) - 1
                    shelter_name = None
                    shelter_off_trail = None
        else:
            end_idx = furthest_in_budget
            shelter_name = None
            shelter_off_trail = None

        distance = sum(points[i]["seg_distance_mi"] for i in range(start_idx + 1, end_idx + 1))
        gain = sum(points[i]["seg_gain_ft"] for i in range(start_idx + 1, end_idx + 1))
        loss = sum(points[i]["seg_loss_ft"] for i in range(start_idx + 1, end_idx + 1))
        effort = cumulative[end_idx] - cumulative[start_idx]

        days.append({
            "day": day_num,
            "start_idx": start_idx,
            "end_idx": end_idx,
            "distance_mi": distance,
            "gain_ft": gain,
            "loss_ft": loss,
            "effort_hours": effort,
            "start_elev_ft": points[start_idx]["elevation_ft"],
            "end_elev_ft": points[end_idx]["elevation_ft"],
            "shelter": shelter_name,
            "shelter_off_trail_mi": shelter_off_trail,
        })

        start_idx = end_idx

    return days
