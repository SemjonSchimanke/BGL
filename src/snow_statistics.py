
from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict
import csv
import math
import statistics
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
FIGURE_DIR = PROJECT_DIR / "figures"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

STATIONS = {
    "00515": "Loipl",
    "03192": "Marktschellenberg",
}

REFERENCE_START = 1991
REFERENCE_END = 2020
RUNNING_WINDOW = 10
# Plotting period (snow-season ending years)
PLOT_START_YEAR = 1962   # Winter 1961/62
PLOT_END_YEAR = 2026     # Winter 2025/26

# Snow-season definition
SNOW_START_MONTH = 10
SNOW_END_MONTH = 4

# Ranking seasons ending in these years
RANKING_YEARS = [2025, 2026]

# Documented gap treatment:
# Snow cover on 1970-12-31 is inferred from
# 20 cm on 1970-12-30 and 28 cm on 1971-01-01.
INFERRED_SNOW_COVER_DAYS = {
    ("00515", date(1970, 12, 31)),
}


def read_snow_data():
    """
    Read SH_TAG from historical and recent DWD archives.

    Prefer valid observations and, for equal validity,
    historical data over recent data.
    """
    records = defaultdict(dict)

    archives = sorted(
        RAW_DIR.rglob("*.zip"),
        key=lambda p: (
            "recent" in p.parts,
            str(p)
        )
    )

    for archive in archives:
        with zipfile.ZipFile(archive) as zf:
            product_files = [
                name for name in zf.namelist()
                if Path(name).name.startswith("produkt_")
                and name.lower().endswith(".txt")
            ]

            if len(product_files) != 1:
                continue

            with zf.open(product_files[0]) as file:
                import io
                reader = csv.DictReader(
                    io.TextIOWrapper(
                        file, encoding="latin-1"
                    ),
                    delimiter=";",
                    skipinitialspace=True
                )

                for raw in reader:
                    row = {
                        k.strip(): v.strip()
                        for k, v in raw.items()
                        if k is not None and v is not None
                    }

                    station = row.get("STATIONS_ID", "").zfill(5)

                    if station not in STATIONS:
                        continue

                    day = date.fromisoformat(
                        f"{row['MESS_DATUM'][:4]}-"
                        f"{row['MESS_DATUM'][4:6]}-"
                        f"{row['MESS_DATUM'][6:8]}"
                    )

                    raw_depth = row.get("SH_TAG", "")

                    depth = (
                        None if raw_depth in ("", "-999")
                        else float(raw_depth)
                    )

                    existing = records[station].get(day)

                    if existing is None or (
                        existing[0] is None and depth is not None
                    ):
                        records[station][day] = (
                            depth, str(archive)
                        )

    return {
        station: {
            day: value[0]
            for day, value in daily.items()
        }
        for station, daily in records.items()
    }


def season_dates(end_year):
    """
    Return the first and last day of a snow season.

    Example with October-April:
    2025/26 = 2025-10-01 through 2026-04-30.
    """
    start = date(end_year - 1, SNOW_START_MONTH, 1)

    # First day of the month following the final month
    if SNOW_END_MONTH == 12:
        next_month = date(end_year + 1, 1, 1)
    else:
        next_month = date(end_year, SNOW_END_MONTH + 1, 1)

    end = next_month - timedelta(days=1)

    return start, end


def calculate_snow_seasons(daily):
    results = []

    for station, station_name in STATIONS.items():
        observations = daily.get(station, {})

        if not observations:
            continue

        first_year = min(observations).year + 1
        last_year = max(observations).year + 1

        for end_year in range(first_year, last_year + 1):
            start, end = season_dates(end_year)

            current = start
            depths = []
            missing = 0
            inferred_cover_days = 0

            while current <= end:
                depth = observations.get(current)

                if depth is None:
                    if (station, current) in INFERRED_SNOW_COVER_DAYS:
                        inferred_cover_days += 1
                    else:
                        missing += 1
                else:
                    depths.append(depth)

                current += timedelta(days=1)

            expected = (end - start).days + 1
            complete = missing == 0

            results.append({
                "station_id": station,
                "station_name": station_name,
                "season": f"{end_year-1}/{str(end_year)[-2:]}",
                "end_year": end_year,
                "expected_days": expected,
                "valid_days": len(depths),
                "missing_days": missing,
                "complete": complete,
                "snow_cover_days": (
                    sum(d >= 1 for d in depths) + inferred_cover_days
                    if complete else None
                ),
                "maximum_snow_depth_cm": (
                    max(depths) if complete else None
                ),
            })

    return results


def save_statistics(results):
    path = PROCESSED_DIR / (
        f"snow_statistics_{SNOW_START_MONTH:02d}"
        f"-{SNOW_END_MONTH:02d}.csv"
    )

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=list(results[0])
        )
        writer.writeheader()
        writer.writerows(results)

    print(f"Saved: {path}")


def running_mean(values, window=10):
    result = []

    for i in range(len(values)):
        subset = values[max(0, i-window+1):i+1]

        if (
            len(subset) != window
            or any(v is None for v in subset)
        ):
            result.append(math.nan)
        else:
            result.append(statistics.mean(subset))

    return result


def plot_station(rows, station, name):
    station_rows = sorted(
        (
            r for r in rows
            if r["station_id"] == station
               and PLOT_START_YEAR <= r["end_year"] <= PLOT_END_YEAR
        ),
        key=lambda r: r["end_year"]
    )

    if not station_rows:
        print(f"No snow data to plot for {name}.")
        return

    metrics = [
        ("snow_cover_days", "Anzahl Tage mit Schneedecke", "Anzahl der Tage"),
        ("maximum_snow_depth_cm", "Maximale Schneehöhe", "cm"),
    ]

    fig, axes = plt.subplots(
        2, 1, figsize=(13, 8),
        sharex=True, constrained_layout=True
    )

    years = [r["end_year"] for r in station_rows]

    for ax, (metric, title, unit) in zip(axes, metrics):
        values = [r[metric] for r in station_rows]

        reference_values = [
            r[metric] for r in station_rows
            if REFERENCE_START <= r["end_year"] <= REFERENCE_END
            and r[metric] is not None
        ]

        reference = (
            statistics.mean(reference_values)
            if reference_values else None
        )

        ax.bar(
            years,
            [v if v is not None else 0 for v in values],
            color="steelblue", alpha=0.7,
            label=title
        )

        ax.plot(
            years, running_mean(values, RUNNING_WINDOW),
            color="darkred", linewidth=2,
            label="10-jähriges gleitendes Mittel"
        )

        if reference is not None:
            ax.axhline(
                reference,
                color="black", linestyle="--",
                label=(
                    f"Mittlerer Wert 1991–2020: {reference:.1f} {unit} "
                )
            )

        for year, value in zip(years, values):
            if value is None:
                ax.axvspan(
                    year - 0.5, year + 0.5,
                    color="lightgray", alpha=0.6
                )

        ax.set_title(title, loc="left")
        ax.set_ylabel(unit)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(loc="lower left")

    axes[-1].set_xlabel("Jahr in dem der Winter endet")
    axes[-1].set_xlim(
        PLOT_START_YEAR - 0.5,
        PLOT_END_YEAR + 0.5
    )

    fig.suptitle(
        f"Schnee – {name} (DWD {station})",
        fontsize=15, fontweight="bold"
    )

    filename = (
        f"snow_statistics_{station}_"
        f"{SNOW_START_MONTH:02d}-{SNOW_END_MONTH:02d}"
    )

    fig.savefig(FIGURE_DIR / f"{filename}.png", dpi=300)
#    fig.savefig(FIGURE_DIR / f"{filename}.pdf")
    plt.close(fig)

    print(f"Saved: {filename}.png / .pdf")


def print_rankings(rows):
    metrics = [
        ("snow_cover_days", "Snow-cover days"),
        ("maximum_snow_depth_cm", "Maximum snow depth"),
    ]

    for station, name in STATIONS.items():
        station_rows = [
            r for r in rows
            if r["station_id"] == station
        ]

        print(f"\n{'=' * 65}")
        print(name)
        print("=" * 65)

        for metric, label in metrics:
            complete = {
                r["end_year"]: r[metric]
                for r in station_rows
                if r[metric] is not None
            }

            reference = [
                value for year, value in complete.items()
                if REFERENCE_START <= year <= REFERENCE_END
            ]

            mean = (
                statistics.mean(reference)
                if reference else None
            )

            print(f"\n{label}")
            print(
                f"1991–2020 mean: "
                f"{mean:.1f} (n={len(reference)})"
                if mean is not None
                else "Reference unavailable"
            )

            for year in RANKING_YEARS:
                if year not in complete:
                    print(f"{year-1}/{year%100:02d}: incomplete")
                    continue

                value = complete[year]
                rank = 1 + sum(
                    v < value for v in complete.values()
                )

                departure = (
                    100 * (value / mean - 1)
                    if mean is not None and mean != 0
                    else None
                )

                departure_text = (
                    f"{departure:+.1f}%"
                    if departure is not None else "n/a"
                )

                print(
                    f"{year-1}/{year%100:02d}: "
                    f"{value:.1f} | "
                    f"rank {rank}/{len(complete)} "
                    f"(lowest first) | "
                    f"departure {departure_text}"
                )


def main():
    daily = read_snow_data()
    results = calculate_snow_seasons(daily)

    print("\nIncomplete snow seasons:")
    for row in results:
        if (
                row["station_id"] == "00515"
                and 1962 <= row["end_year"] <= 2026
                and not row["complete"]
        ):
            print(
                f"{row['season']}: "
                f"{row['missing_days']} missing days"
            )

    if not results:
        raise RuntimeError("No snow observations found.")

    save_statistics(results)
    print_rankings(results)

    for station, name in STATIONS.items():
        plot_station(results, station, name)


if __name__ == "__main__":
    main()
