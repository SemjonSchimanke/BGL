from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict
import csv
import statistics

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "processed"

STATIONS = {
    "00515": "Loipl",
    "03192": "Marktschellenberg",
}

SEASONS = {
    "DJF": "Winter",
    "MAM": "Spring",
    "JJA": "Summer",
    "SON": "Autumn",
}

FIRST_YEAR = 1931
LATEST_YEAR = 2026

REFERENCE_START = 1991
REFERENCE_END = 2020

# Set to the latest date available in BOTH station files.
# Our previous merge ended on 2026-11-01.
AS_OF_DATE = date(2026, 11, 1)


def read_statistics(filename):
    """Read complete annual or seasonal totals."""
    result = defaultdict(dict)

    with (DATA_DIR / filename).open(
        newline="", encoding="utf-8"
    ) as file:
        for row in csv.DictReader(file):
            if row["complete"].strip().lower() != "true":
                continue

            if not row["precipitation_mm"]:
                continue

            station = row["station_id"].zfill(5)
            year = int(row["year"])
            season = (
                row.get("season", "").strip()
                if filename == "seasonal_statistics.csv"
                else ""
            )
            if station not in STATIONS:
                continue

            if not FIRST_YEAR <= year <= LATEST_YEAR:
                continue

            key = (station, season)
            result[key][year] = float(
                row["precipitation_mm"]
            )

    return result


def rank_period(target_year, values):
    """
    Rank from driest to wettest using all complete periods.

    Calculate percentage departure from the 1991-2020 mean,
    using complete reference periods only.
    """
    if target_year not in values:
        return None

    target = values[target_year]
    totals = list(values.values())

    # Historical ranking
    rank = 1 + sum(v < target - 1e-6 for v in totals)

    # 1991-2020 climatological reference
    reference_values = [
        values[year]
        for year in range(REFERENCE_START, REFERENCE_END + 1)
        if year in values
    ]

    if reference_values:
        reference_mean = statistics.mean(reference_values)
        departure = (
            100 * (target / reference_mean - 1)
            if reference_mean != 0 else None
        )
    else:
        reference_mean = None
        departure = None

    return {
        "total": target,
        "rank": rank,
        "n": len(totals),
        "reference_mean": reference_mean,
        "n_reference": len(reference_values),
        "departure_pct": departure,
    }



def print_ranking(label, year, values):
    result = rank_period(year, values)

    if result is None:
        print(f"{label:<24} {year}: incomplete/unavailable")
        return

    departure = result["departure_pct"]
    departure_text = (
        f"{departure:+.1f}%"
        if departure is not None else "n/a"
    )

    mean = result["reference_mean"]
    mean_text = f"{mean:.1f} mm" if mean is not None else "n/a"

    print(
        f"{label:<24} {year}: "
        f"{result['total']:7.1f} mm | "
        f"rank {result['rank']:2d}/{result['n']:2d} "
        f"(driest first) | "
        f"1991-2020 departure {departure_text} | "
        f"reference mean {mean_text} "
        f"(n={result['n_reference']})"
    )


def read_daily(station_id):
    """Read daily precipitation and preserve missing values."""
    path = DATA_DIR / f"precipitation_{station_id}.csv"
    records = {}

    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            day = date.fromisoformat(row["date"])
            raw = row["precipitation_mm"].strip()

            records[day] = float(raw) if raw else None

    return records


def ytd_rankings(station_id, cutoff):
    """
    Compare Jan 1 through the same month/day
    across historical years.

    Exclude years with any missing daily observations.
    """
    records = read_daily(station_id)
    totals = {}

    for year in range(FIRST_YEAR, cutoff.year + 1):
        start = date(year, 1, 1)

        try:
            end = date(year, cutoff.month, cutoff.day)
        except ValueError:
            continue

        current = start
        values = []
        complete = True

        while current <= end:
            value = records.get(current)

            if value is None:
                complete = False
                break

            values.append(value)
            current += timedelta(days=1)

        if complete:
            totals[year] = sum(values)

    return totals


def spring_summer_rankings(seasonal, station_id):
    """
    Combine March-May (MAM) and June-August (JJA).

    Include a year only when both seasons are complete.
    """
    spring = seasonal.get((station_id, "MAM"), {})
    summer = seasonal.get((station_id, "JJA"), {})

    combined = {}

    for year in sorted(set(spring) & set(summer)):
        combined[year] = spring[year] + summer[year]

    return combined


def main():
    annual = read_statistics("annual_statistics.csv")
    seasonal = read_statistics("seasonal_statistics.csv")

    for station_id, station_name in STATIONS.items():
        print("\n" + "=" * 76)
        print(f"{station_name} (DWD {station_id})")
        print("=" * 76)

        print("\nCALENDAR YEAR")
        print_ranking(
            "Annual",
            2025,
            annual.get((station_id, ""), {})
        )

        print("\nMETEOROLOGICAL SEASONS")
        for year in (2025, 2026):
            for season, label in SEASONS.items():
                print_ranking(
                    label,
                    year,
                    seasonal.get((station_id, season), {})
                )

        print("\nSPRING + SUMMER (MARCH–AUGUST)")
        print_ranking(
            "Spring + Summer",
            2026,
            spring_summer_rankings(seasonal, station_id)
        )

        print("\nYEAR TO DATE")
        print(f"Comparison: January 1 – {AS_OF_DATE:%B %d}")
        print_ranking(
            "Year to date",
            AS_OF_DATE.year,
            ytd_rankings(station_id, AS_OF_DATE)
        )


if __name__ == "__main__":
    main()
