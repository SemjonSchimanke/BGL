from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "processed"
FIGURE_DIR = PROJECT_DIR / "figures"

FIGURE_DIR.mkdir(parents=True, exist_ok=True)

STATIONS = {
    "00515": "Loipl",
    "03192": "Marktschellenberg",
}

START_YEAR = 1931
END_YEAR = 2025
REFERENCE_START = 1991
REFERENCE_END = 2020
WINDOW = 10


def read_annual_statistics():
    """Read annual precipitation statistics without pandas."""
    data = {}

    path = DATA_DIR / "annual_statistics.csv"

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            station = row["station_id"]
            year = int(row["year"])

            if not START_YEAR <= year <= END_YEAR:
                continue

            complete = row["complete"].lower() == "true"

            value = (
                float(row["precipitation_mm"])
                if complete and row["precipitation_mm"]
                else None
            )

            data.setdefault(station, {})[year] = value

    return data


def running_mean(years, values, window=10):
    """
    Trailing running mean.

    Only calculate when all years in the window
    contain valid precipitation totals.
    """
    result = []

    for i in range(len(values)):
        if i < window - 1:
            result.append(float("nan"))
            continue

        subset = values[i - window + 1:i + 1]

        if any(v is None for v in subset):
            result.append(float("nan"))
        else:
            result.append(sum(subset) / window)

    return result


def reference_mean(station_data):
    """Mean annual precipitation for 1991-2020."""
    values = [
        station_data.get(year)
        for year in range(REFERENCE_START, REFERENCE_END + 1)
    ]

    valid = [v for v in values if v is not None]

    if not valid:
        return None, 0

    return sum(valid) / len(valid), len(valid)


def plot_annual_precipitation(data):
    fig, axes = plt.subplots(
        2, 1,
        figsize=(12, 8),
        sharex=True,
        constrained_layout=True
    )

    years = list(range(START_YEAR, END_YEAR + 1))

    for ax, (station_id, name) in zip(axes, STATIONS.items()):
        station_data = data.get(station_id, {})

        values = [station_data.get(year) for year in years]
        means = running_mean(years, values, WINDOW)
        reference, n_reference = reference_mean(station_data)

        # Annual precipitation
        ax.bar(
            years,
            [v if v is not None else 0 for v in values],
            width=0.85,
            color="steelblue",
            alpha=0.65,
            label="Annual precipitation"
        )

        # 10-year running mean
        ax.plot(
            years,
            means,
            color="darkred",
            linewidth=2,
            label="10-year running mean"
        )

        # Reference climatology
        if reference is not None:
            ax.axhline(
                reference,
                color="black",
                linestyle="--",
                linewidth=1.5,
                label=f"1991-2020 mean ({n_reference} years): "
                      f"{reference:.0f} mm"
            )

        # Mark incomplete years
        incomplete = [
            year for year, value in zip(years, values)
            if value is None
        ]

        for year in incomplete:
            ax.axvspan(
                year - 0.5, year + 0.5,
                color="lightgray", alpha=0.65
            )

        ax.set_title(f"{name} (DWD {station_id})")
        ax.set_ylabel("Precipitation (mm)")
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper left", fontsize=9)

        print(
            f"{name}: 1991-2020 mean = "
            f"{reference:.1f} mm "
            f"({n_reference} complete years)"
            if reference is not None
            else f"{name}: no reference data"
        )

    axes[-1].set_xlabel("Year")
    axes[-1].set_xlim(START_YEAR - 1, END_YEAR + 1)

    fig.suptitle(
        "Annual precipitation in Berchtesgadener Land",
        fontsize=15,
        fontweight="bold"
    )

    png_path = FIGURE_DIR / "annual_precipitation.png"
    pdf_path = FIGURE_DIR / "annual_precipitation.pdf"

    fig.savefig(png_path, dpi=300)
#    fig.savefig(pdf_path)

    print(f"\nSaved: {png_path}")
#    print(f"Saved: {pdf_path}")

    plt.close(fig)


def main():
    data = read_annual_statistics()
    plot_annual_precipitation(data)


if __name__ == "__main__":
    main()
