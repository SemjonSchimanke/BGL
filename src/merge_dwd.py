from pathlib import Path
from collections import defaultdict
from datetime import timedelta
import csv

from read_dwd import read_dwd_zip, DATA_DIR

PROJECT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

STATIONS = {
    515: "Loipl",
    3192: "Marktschellenberg",
#    3193: "Marktschellenberg_alt",
}

# Prefer historical values over recent values
PRIORITY = {
    "historical": 0,
    "recent": 1,
}


def load_all_data():
    """Read and group observations by station and date."""
    grouped = defaultdict(lambda: defaultdict(list))

    for zip_path in sorted(DATA_DIR.rglob("*.zip")):
        period = zip_path.parent.name

        if period not in PRIORITY:
            continue

        print(f"Reading: {zip_path.name}")

        records = read_dwd_zip(zip_path)

        for record in records:
            station_id = record["station_id"]

            if station_id not in STATIONS:
                continue

            grouped[station_id][record["date"]].append({
                "precipitation_mm": record["precipitation_mm"],
                "source": period,
                "filename": zip_path.name,
            })

    return grouped


def merge_station(observations):
    """Resolve duplicate dates and report disagreements."""
    merged = []
    conflicts = []
    duplicates = 0

    for date in sorted(observations):
        candidates = observations[date]

        candidates.sort(
            key=lambda item: (
                item["precipitation_mm"] is None,
                PRIORITY[item["source"]],
                item["filename"],
            )
        )

        chosen = candidates[0]

        if len(candidates) > 1:
            duplicates += 1

            values = {
                item["precipitation_mm"]
                for item in candidates
                if item["precipitation_mm"] is not None
            }

            if len(values) > 1:
                conflicts.append({
                    "date": date,
                    "chosen_mm": chosen["precipitation_mm"],
                    "chosen_source": chosen["source"],
                    "values": ";".join(
                        str(value) for value in sorted(values)
                    ),
                })

        merged.append({
            "date": date,
            "precipitation_mm": chosen["precipitation_mm"],
            "source": chosen["source"],
        })

    return merged, conflicts, duplicates


def find_missing_dates(records):
    """Find calendar days without an observation."""
    if not records:
        return []

    dates = {record["date"] for record in records}
    current = min(dates)
    end = max(dates)
    missing = []

    while current <= end:
        if current not in dates:
            missing.append(current)
        current += timedelta(days=1)

    return missing


def write_csv(path, records, columns):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)


def main():
    grouped = load_all_data()

    for station_id, name in STATIONS.items():
        observations = grouped.get(station_id)

        if not observations:
            print(f"No data found for {station_id}")
            continue

        merged, conflicts, duplicates = merge_station(
            observations
        )

        missing_dates = find_missing_dates(merged)
        missing_values = sum(
            record["precipitation_mm"] is None
            for record in merged
        )

        station_code = f"{station_id:05d}"

        output_file = (
            OUTPUT_DIR / f"precipitation_{station_code}.csv"
        )

        write_csv(
            output_file,
            merged,
            ["date", "precipitation_mm", "source"],
        )

        conflict_file = (
            OUTPUT_DIR / f"conflicts_{station_code}.csv"
        )

        write_csv(
            conflict_file,
            conflicts,
            ["date", "chosen_mm", "chosen_source", "values"],
        )

        missing_file = (
            OUTPUT_DIR / f"missing_dates_{station_code}.csv"
        )

        write_csv(
            missing_file,
            [{"date": date} for date in missing_dates],
            ["date"],
        )

        print(f"\nStation: {name} ({station_code})")
        print(f"Period: {merged[0]['date']} to {merged[-1]['date']}")
        print(f"Unique days: {len(merged)}")
        print(f"Overlapping days: {duplicates}")
        print(f"Conflicting days: {len(conflicts)}")
        print(f"Missing calendar days: {len(missing_dates)}")
        print(f"Missing precipitation values: {missing_values}")
        print(f"Saved: {output_file.name}\n")


if __name__ == "__main__":
    main()
