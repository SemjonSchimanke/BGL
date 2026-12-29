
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
import snow_statistics


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
FIGURE_DIR = PROJECT_DIR / "figures"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
FIGURE_DIR.mkdir(parents=True, exist_ok=True)

STATIONS = {
    "00515": "Loipl",
#    "03192": "Marktschellenberg",
}

REFERENCE_START = 1991
REFERENCE_END = 2020
RUNNING_WINDOW = 10
# Plotting period (snow-season ending years)
PLOT_START_YEAR = 1962   # Winter 1961/62
PLOT_END_YEAR = 2026     # Winter 2025/26

# Snow-season definition
SNOW_START_MONTH = 9
SNOW_END_MONTH = 5

# Ranking seasons ending in these years
RANKING_YEARS = [2025, 2026]

# Documented gap treatment:
# Snow cover on 1970-12-31 is inferred from
# 20 cm on 1970-12-30 and 28 cm on 1971-01-01.
INFERRED_SNOW_COVER_DAYS = {
    ("00515", date(1970, 12, 31)),
}


def linear_trend(years, values):
    valid = [
        (x, y) for x, y in zip(years, values)
        if y is not None
    ]

    if len(valid) < 2:
        return [math.nan] * len(years), math.nan

    x = [p[0] for p in valid]
    y = [p[1] for p in valid]

    x_mean = statistics.mean(x)
    y_mean = statistics.mean(y)

    slope = sum(
        (xi - x_mean) * (yi - y_mean)
        for xi, yi in valid
    ) / sum((xi - x_mean) ** 2 for xi in x)

    intercept = y_mean - slope * x_mean

    trend = [
        intercept + slope * year
        for year in years
    ]

    return trend, slope


def loess_trend(years, values, window=42):
    valid = [
        (float(x), float(y))
        for x, y in zip(years, values)
        if y is not None
    ]

    if len(valid) < 2:
        return [math.nan] * len(years)

    result = []

    for target in years:
        # Select the nearest observations
        neighbours = sorted(
            valid,
            key=lambda p: abs(p[0] - target)
        )[:window]

        h = max(abs(x - target) for x, y in neighbours)

        if h == 0:
            result.append(neighbours[0][1])
            continue

        # Tricubic weights
        weighted = []

        for x, y in neighbours:
            u = abs(x - target) / h
            w = (1 - u**3)**3

            if w > 0:
                weighted.append((x - target, y, w))

        # Weighted local linear regression
        s0 = sum(w for x, y, w in weighted)
        s1 = sum(x * w for x, y, w in weighted)
        s2 = sum(x**2 * w for x, y, w in weighted)

        t0 = sum(y * w for x, y, w in weighted)
        t1 = sum(x * y * w for x, y, w in weighted)

        determinant = s0 * s2 - s1**2

        if determinant == 0:
            result.append(t0 / s0)
        else:
            fitted = (t0 * s2 - t1 * s1) / determinant
            result.append(fitted)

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
        ("snow_cover_days", "Number of days with snow cover", "number of days"),
        ("maximum_snow_depth_cm", "Maximum snow height", "cm"),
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
            years, snow_statistics.running_mean(values, RUNNING_WINDOW),
            color="darkred", linewidth=2,
            label="10-year running mean"
        )

        # Linear trend
        linear_values, slope = linear_trend(years, values)

        if not math.isnan(slope):
            ax.plot(
                years, linear_values,
                color="darkgreen",
                linestyle="--",
                linewidth=1.8,
                label=f"Linear trend ({slope * 10:+.1f} {unit}/decade)"
            )

        # LOESS trend
        loess_values = loess_trend(years, values, window=42)

        ax.plot(
            years, loess_values,
            color="darkorange",
            linewidth=2.2,
            label="LOESS (42 years)"
        )


        if reference is not None:
            ax.axhline(
                reference,
                color="black", linestyle="--",
                label=(
                    f"Mean value 1991–2020: {reference:.1f} {unit} "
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

    axes[-1].set_xlabel("Year when the winter ends")
    axes[-1].set_xlim(
        PLOT_START_YEAR - 0.5,
        PLOT_END_YEAR + 0.5
    )

    fig.suptitle(
        f"Snow analysis for {name}",
        fontsize=15, fontweight="bold"
    )

    filename = (
        f"CSC_snow_{station}_"
        f"{SNOW_START_MONTH:02d}-{SNOW_END_MONTH:02d}"
    )

    fig.savefig(FIGURE_DIR / f"{filename}.png", dpi=300)
#    fig.savefig(FIGURE_DIR / f"{filename}.pdf")
    plt.close(fig)

    print(f"Saved: {filename}.png")



def main():
    daily = snow_statistics.read_snow_data()
    results = snow_statistics.calculate_snow_seasons(daily)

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

    for station, name in STATIONS.items():
        plot_station(results, station, name)


if __name__ == "__main__":
    main()
