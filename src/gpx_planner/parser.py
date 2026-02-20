"""GPX file parsing and unit conversions."""

import math

import gpxpy

METERS_TO_MILES = 0.000621371
METERS_TO_FEET = 3.28084


def parse_shelters_gpx(filepath: str, trail_points: list[dict]) -> list[dict]:
    """Parse a shelters GPX file and match each waypoint to the nearest trail point.

    Returns list of shelter dicts with: name, lat, lon, trail_idx (index into trail_points).
    Only shelters within ~0.5 mi of the trail are included.
    """
    with open(filepath, "r") as f:
        gpx = gpxpy.parse(f)

    if not gpx.waypoints:
        raise ValueError("Shelters GPX file contains no waypoints.")

    # Bounding box of trail with ~0.01 degree padding (~0.7 mi)
    lats = [p["lat"] for p in trail_points]
    lons = [p["lon"] for p in trail_points]
    min_lat, max_lat = min(lats) - 0.01, max(lats) + 0.01
    min_lon, max_lon = min(lons) - 0.01, max(lons) + 0.01

    shelters = []
    for wpt in gpx.waypoints:
        # Quick bounding box filter
        if not (min_lat <= wpt.latitude <= max_lat and min_lon <= wpt.longitude <= max_lon):
            continue

        name = wpt.description or wpt.comment or wpt.name or "Unknown"

        # Find nearest trail point
        best_idx = 0
        best_dist = float("inf")
        for i, tp in enumerate(trail_points):
            dist = _haversine_mi(wpt.latitude, wpt.longitude, tp["lat"], tp["lon"])
            if dist < best_dist:
                best_dist = dist
                best_idx = i

        # Only include if within ~0.5 mi of the trail
        if best_dist <= 0.5:
            shelters.append({
                "name": name,
                "lat": wpt.latitude,
                "lon": wpt.longitude,
                "trail_idx": best_idx,
                "distance_from_trail_mi": best_dist,
            })

    # Sort by position along trail
    shelters.sort(key=lambda s: s["trail_idx"])
    return shelters


def _haversine_mi(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in miles between two lat/lon points."""
    R = 3958.8  # Earth radius in miles
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


def parse_gpx(filepath: str) -> dict:
    """Parse a GPX file and return trail data with per-segment stats.

    Returns dict with keys: name, points
    Each point has: lat, lon, elevation_ft, distance_mi (cumulative),
                    seg_distance_mi, seg_gain_ft, seg_loss_ft
    """
    with open(filepath, "r") as f:
        gpx = gpxpy.parse(f)

    name = gpx.tracks[0].name if gpx.tracks and gpx.tracks[0].name else filepath

    # Flatten all tracks/segments into ordered points
    raw_points = []
    for track in gpx.tracks:
        for segment in track.segments:
            raw_points.extend(segment.points)

    if not raw_points:
        raise ValueError("GPX file contains no track points.")

    points = []
    cumulative_distance = 0.0

    for i, pt in enumerate(raw_points):
        elev_ft = (pt.elevation or 0) * METERS_TO_FEET

        if i == 0:
            points.append({
                "lat": pt.latitude,
                "lon": pt.longitude,
                "elevation_ft": elev_ft,
                "distance_mi": 0.0,
                "seg_distance_mi": 0.0,
                "seg_gain_ft": 0.0,
                "seg_loss_ft": 0.0,
            })
            continue

        prev = raw_points[i - 1]
        dist_m = pt.distance_2d(prev)
        dist_mi = dist_m * METERS_TO_MILES
        cumulative_distance += dist_mi

        elev_change_ft = elev_ft - (prev.elevation or 0) * METERS_TO_FEET
        gain = max(0, elev_change_ft)
        loss = abs(min(0, elev_change_ft))

        points.append({
            "lat": pt.latitude,
            "lon": pt.longitude,
            "elevation_ft": elev_ft,
            "distance_mi": cumulative_distance,
            "seg_distance_mi": dist_mi,
            "seg_gain_ft": gain,
            "seg_loss_ft": loss,
        })

    return {"name": name, "points": points}
