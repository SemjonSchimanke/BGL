from pathlib import Path
from collections import defaultdict
from datetime import date
import calendar
import csv

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "processed"

STATIONS = {
    "00515": "Loipl",
    "03192": "Marktschellenberg",
}

SEASONS = {
    "DJF": (12, 1, 2),
    "MAM": (3, 4, 5),
    "JJA": (6, 7, 8),
    "SON": (9, 10, 11),
}


def season_and_year(day):
    """Return meteorological season and season year."""
    month = day.month

    if month in (12, 1, 2):
        return "DJF", day.year + 1 if month == 12 else day.year
    if month in (3, 4, 5):
        return "MAM", day.year
    if month in (6, 7, 8):
        return "JJA", day.year
    return "SON", day.year


def expected_days(year, season=None):
    """Number of calendar days in a year or season."""
    if season is None:
        return 366 if calendar.isleap(year) else 365

    if season == "DJF":
        return (
            31
            + 31
            + (29 if calendar.isleap(year) else 28)
        )
    if season == "MAM":
        return 92
    if season == "JJA":
        return 92
    if season == "SON":
        return 91

    raise ValueError(f"Unknown season: {season}")


def read_station_csv(path):
    """Read merged daily precipitation data."""
    records = []

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            records.append({
                "date": date.fromisoformat(row["date"]),
                "precipitation_mm": (
                    float(row["precipitation_mm"])
                    if row["precipitation_mm"] else None
                ),
            })

    return records


def calculate_statistics(records, year, season=None):
    """Calculate statistics for one calendar year or season."""
    values = [
        record["precipitation_mm"]
        for record in records
        if record["precipitation_mm"] is not None
    ]

    expected = expected_days(year, season)
    valid = len(values)
    complete = valid == expected

    return {
        "year": year,
        "season": season if season else "ANN",
        "expected_days": expected,
        "valid_days": valid,
        "missing_days": expected - valid,
        "completeness_pct": round(100 * valid / expected, 2),
        "complete": complete,
        "precipitation_mm": round(sum(values), 1) if complete else None,
        "wet_days_ge1mm": (
            sum(value >= 1.0 for value in values)
            if complete else None
        ),
        "max_daily_mm": round(max(values), 1) if complete else None,
    }


def write_csv(path, rows):
    if not rows:
        return

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    annual_results = []
    seasonal_results = []

    for station_id, station_name in STATIONS.items():
        path = DATA_DIR / f"precipitation_{station_id}.csv"
        records = read_station_csv(path)

        annual = defaultdict(list)
        seasonal = defaultdict(list)

        for record in records:
            day = record["date"]

            annual[day.year].append(record)

            season, season_year = season_and_year(day)
            seasonal[(season_year, season)].append(record)

        first_year = min(r["date"].year for r in records)
        last_year = max(r["date"].year for r in records)

        # Include the first winter (possibly incomplete)
        # and the winter after the final December.
        for year in range(first_year, last_year + 1):
            result = calculate_statistics(
                annual[(year)], year
            )
            result.update({
                "station_id": station_id,
                "station_name": station_name,
            })
            annual_results.append(result)

        for year in range(first_year, last_year + 2):
            for season in SEASONS:
                result = calculate_statistics(
                    seasonal[(year, season)], year, season
                )
                result.update({
                    "station_id": station_id,
                    "station_name": station_name,
                })
                seasonal_results.append(result)

        complete_years = sum(
            row["complete"]
            for row in annual_results
            if row["station_id"] == station_id
        )

        print(
            f"{station_name}: {complete_years} "
            f"complete calendar years"
        )

    write_csv(
        DATA_DIR / "annual_statistics.csv",
        annual_results
    )

    write_csv(
        DATA_DIR / "seasonal_statistics.csv",
        seasonal_results
    )

    print("\nSaved annual_statistics.csv")
    print("Saved seasonal_statistics.csv")

    print("\nIncomplete historical years:")

    for row in annual_results:
        if not row["complete"] and row["year"] < 2026:
            print(
                f"{row['station_name']}: "
                f"{row['year']} — "
                f"{row['missing_days']} missing days"
            )

if __name__ == "__main__":
    main()
