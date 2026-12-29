from pathlib import Path
import csv
import math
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

SEASONS = {
    "DJF": "Winter (DJF)",
    "MAM": "Frühling (MAM)",
    "JJA": "Sommer (JJA)",
    "SON": "Herbst (SON)",
}

SEASON_COLORS = {
    "DJF": "#4C78A8",
    "MAM": "#54A24B",
    "JJA": "#ECA82C",
    "SON": "#B279A2",
}

START_YEAR = 1931
END_YEAR = 2026

REFERENCE_START = 1991
REFERENCE_END = 2020

RUNNING_WINDOW = 10


def read_seasonal_statistics():
    """Read seasonal statistics without pandas."""
    data = {}

    path = DATA_DIR / "seasonal_statistics.csv"

    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            station = row["station_id"]
            season = row["season"]
            year = int(row["year"])

            if station not in STATIONS:
                continue

            if season not in SEASONS:
                continue

            if not START_YEAR <= year <= END_YEAR:
                continue

            complete = row["complete"].lower() == "true"

            value = (
                float(row["precipitation_mm"])
                if complete and row["precipitation_mm"]
                else None
            )

            data.setdefault(station, {}).setdefault(
                season, {}
            )[year] = value

    return data


def running_mean(values, window=10):
    """Trailing running mean requiring complete windows."""
    result = []

    for i in range(len(values)):
        if i < window - 1:
            result.append(math.nan)
            continue

        subset = values[i - window + 1:i + 1]

        if any(v is None for v in subset):
            result.append(math.nan)
        else:
            result.append(sum(subset) / window)

    return result


def reference_mean(season_data):
    """Calculate 1991-2020 mean from complete seasons."""
    values = [
        season_data.get(year)
        for year in range(REFERENCE_START, REFERENCE_END + 1)
    ]

    valid = [v for v in values if v is not None]

    if not valid:
        return None, 0

    return sum(valid) / len(valid), len(valid)


def plot_station(station_id, station_name, data):
    """Create four-panel seasonal precipitation figure."""
    years = list(range(START_YEAR, END_YEAR + 1))

    fig, axes = plt.subplots(
        4, 1,
        figsize=(13, 12),
        sharex=True,
        constrained_layout=True
    )

    for ax, (season, label) in zip(axes, SEASONS.items()):
        season_data = data.get(station_id, {}).get(season, {})

        values = [season_data.get(year) for year in years]
        means = running_mean(values, RUNNING_WINDOW)
        reference, n_reference = reference_mean(season_data)

        # Annual values for this meteorological season
        ax.bar(
            years,
            [
                value if value is not None else 0
                for value in values
            ],
            width=0.85,
            color=SEASON_COLORS[season],
            alpha=0.75,
            label="Akkumulierter Niederschlag"
        )

        # Running mean
        ax.plot(
            years,
            means,
            color="#B22222",
            linewidth=2,
            label="10-jähriges gleitendes Mittel"
        )

        # Reference climatology
        if reference is not None:
            ax.axhline(
                reference,
                color="black",
                linestyle="--",
                linewidth=1.5,
                label=(
                    f"Mittlerer Wert 1991-2020: {reference:.0f} mm "
                )
            )

        # Mark missing or incomplete seasons
        for year, value in zip(years, values):
            if value is None:
                ax.axvspan(
                    year - 0.5,
                    year + 0.5,
                    color="lightgray",
                    alpha=0.7
                )

        ax.set_title(label, loc="left", fontweight="bold")
        ax.set_ylabel("Niederschlag (mm)")
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(loc="upper left", fontsize=9)

        if reference is not None:
            print(
                f"{station_name} {season}: "
                f"{reference:.1f} mm "
                f"(n={n_reference})"
            )

    axes[-1].set_xlabel("Jahr")
    axes[-1].set_xlim(START_YEAR - 1, END_YEAR + 1)

    fig.suptitle(
        f"Niederschlag in den Jahreszeiten – {station_name} "
        f"(DWD {station_id})",
        fontsize=16,
        fontweight="bold"
    )

    filename = f"seasonal_precipitation_{station_id}"

    fig.savefig(
        FIGURE_DIR / f"{filename}.png",
        dpi=300
    )
#    fig.savefig(
#        FIGURE_DIR / f"{filename}.pdf"
#    )

    print(f"Saved: {filename}.png / .pdf\n")

    plt.close(fig)


def main():
    data = read_seasonal_statistics()

    for station_id, station_name in STATIONS.items():
        plot_station(station_id, station_name, data)


if __name__ == "__main__":
    main()
