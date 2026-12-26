"""Generate data/sample_videos.tsv: a small, fully SYNTHETIC dataset.

Every row is invented. It follows the column layout of the hackathon's
video_features.tsv so the pipeline runs offline, and it is shaped to exercise the
README's example queries. Driver names and camera IDs are placeholders.

Run:  python scripts/make_sample_data.py
"""

from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "sample_videos.tsv"

COLUMNS = [
    "camera_media_id", "event_timestamp", "driver_name", "vehicle_name", "vehicle_year",
    "latitude", "longitude", "city", "state", "street_name", "event_type", "collision_type",
    "objects_seen", "objects_hit", "road_type", "weather", "visibility", "road_surface",
    "road_signs", "road_markings", "vehicles_seen_with_color", "location", "terrain",
    "extra_details",
]

DEFAULTS = {
    "vehicle_name": "FREIGHTLINER M2", "vehicle_year": "2021.0",
    "city": "Springfield", "state": "IL", "street_name": "Oak St",
    "collision_type": "", "objects_seen": "['lane dividers']", "objects_hit": "[]",
    "road_type": "['highway']", "weather": "clear", "visibility": "clear",
    "road_surface": "dry asphalt", "road_signs": "[]", "road_markings": "['lane dividers']",
    "vehicles_seen_with_color": "[]", "location": "highway", "terrain": "open country",
    "extra_details": "[]",
}

ROWS: list[dict[str, str]] = [
    # t-bone collisions (one hits a silver vehicle described by make/model)
    dict(event_type="collision", collision_type="t-bone", vehicle_name="Chevrolet RED SILVERADO",
         vehicle_year="2019.0", objects_hit="['Silver Volkswagen Atlas SUV']",
         vehicles_seen_with_color="['Red pick-up truck', 'Silver Volkswagen Atlas SUV']",
         road_type="['residential', '2-lane']", location="['residential neighborhood', 'intersection']",
         road_signs="['stop sign']", terrain="['city', 'trees']", extra_details="['morning light']"),
    dict(event_type="collision", collision_type="t-bone", objects_hit="['vehicle']",
         vehicles_seen_with_color="['White vehicle']", road_type="rural road", visibility="dark",
         location="intersection", extra_details="['night driving']"),
    dict(event_type="collision", collision_type="t-bone", objects_hit="['Silver SUV']",
         vehicles_seen_with_color="['Silver SUV', 'Black sedan']", weather="rain",
         road_surface="wet asphalt", location="intersection", terrain="city"),
    dict(event_type="collision", collision_type="t-bone", objects_hit="['Blue sedan']",
         vehicles_seen_with_color="['Blue sedan']", location="intersection", terrain="city"),
    # other collisions
    dict(event_type="collision", collision_type="rear-end", objects_hit="['White box truck']",
         vehicles_seen_with_color="['White box truck']", extra_details="['heavy traffic']"),
    dict(event_type="collision", collision_type="off-road", objects_hit="['guardrail']",
         weather="rain", road_surface="wet asphalt", extra_details="['vehicle lost control']"),
    dict(event_type="collision", collision_type="off-road", objects_hit="['deer']",
         road_type="rural road", visibility="dark", terrain="forest", location="rural area"),
    dict(event_type="collision", collision_type="jackknife", objects_hit="['guardrail', 'median barrier']",
         weather="snow", road_surface="ice", extra_details="['reduced traction', 'vehicle lost control']"),
    dict(event_type="collision", collision_type="sideswipe", objects_hit="['Gray pickup truck']",
         vehicles_seen_with_color="['Gray pickup truck']"),
    dict(event_type="collision", collision_type="rear-end", objects_hit="['Silver sedan']",
         vehicles_seen_with_color="['Silver sedan']", terrain="city", location="urban area"),
    dict(event_type="collision", collision_type="head-on", objects_hit="['vehicle']",
         vehicles_seen_with_color="['Silver pickup truck']", visibility="dark"),
    # desert / loss of traction
    dict(event_type="hard braking", terrain="['desert']", state="AZ", city="Yuma",
         extra_details="['vehicle lost control', 'dust']"),
    dict(event_type="lane departure", terrain="desert", state="NV", city="Ely",
         extra_details="['reduced traction', 'sand on road']"),
    dict(event_type="speeding", terrain="desert", state="AZ", city="Gila Bend"),
    # red light violations
    dict(event_type="red light violation", weather="heavy rain", road_surface="wet asphalt",
         road_signs="['traffic signal']", objects_seen="['traffic lights']",
         location="urban area", terrain="city"),
    dict(event_type="red light violation", road_signs="['traffic signal']",
         location="intersection", terrain="city"),
    dict(event_type="red light violation", weather="heavy rain", visibility="dark",
         road_surface="wet asphalt", road_signs="['traffic signal']"),
    # named vehicle models
    dict(event_type="tailgating", vehicle_name="KENWORTH T680", vehicle_year="2022.0"),
    dict(event_type="tailgating", vehicle_name="KENWORTH T680", vehicle_year="2020.0"),
    dict(event_type="tailgating", vehicle_name="FREIGHTLINER CASCADIA", vehicle_year="2021.0"),
    dict(event_type="hard braking", vehicle_name="PETERBILT 579", vehicle_year="2023.0",
         weather="snow", road_surface="snow"),
    dict(event_type="lane departure", vehicle_name="FORD F-150", vehicle_year="2019.0",
         weather="rain", road_surface="wet asphalt"),
    dict(event_type="speeding", vehicle_name="CHEVROLET SILVERADO", vehicle_year="2024.0",
         terrain="city", location="urban area"),
    # streets, signs, traffic
    dict(event_type="rolling stop", street_name="Main Ave", road_signs="['stop sign']",
         road_type="['residential']", location="residential neighborhood"),
    dict(event_type="rolling stop", street_name="Main Avenue", road_signs="['stop sign']",
         road_type="['residential']", location="residential neighborhood"),
    dict(event_type="rolling stop", street_name="Elm St", road_signs="['stop sign']",
         location="residential neighborhood"),
    dict(event_type="harsh acceleration", road_signs="['traffic signal']",
         extra_details="['heavy traffic', 'congestion']", terrain="city", location="urban area"),
    dict(event_type="hard braking", objects_seen="['traffic lights', 'pedestrians']",
         location="urban area", terrain="city"),
    dict(event_type="speeding", road_type="rural road", location="rural area"),
    dict(event_type="distracted driving", weather="fog", visibility="low"),
]

COORDS = [
    (42.34, -88.27), (31.75, -84.78), (39.78, -89.65), (41.88, -87.63), (38.63, -90.20),
    (35.15, -90.05), (44.98, -93.27), (39.10, -94.58), (36.16, -86.78), (33.75, -84.39),
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for i, overrides in enumerate(ROWS, start=1):
            lat, lon = COORDS[i % len(COORDS)]
            row = {
                **DEFAULTS,
                "camera_media_id": str(9100000000 + i),
                "event_timestamp": f"2025-0{1 + i % 9}-{10 + i % 18:02d} {6 + i % 14}:{(i * 7) % 60:02d}:00",
                "driver_name": f"Synthetic Driver {i:02d}",
                "latitude": f"{lat + i * 0.01:.6f}",
                "longitude": f"{lon - i * 0.01:.6f}",
                **overrides,
            }
            writer.writerow(row)
    print(f"Wrote {len(ROWS)} synthetic rows to {OUT}")


if __name__ == "__main__":
    main()
