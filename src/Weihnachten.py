import pandas as pd
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "processed"

STATIONS = {
    "00515": "Loipl",
    "03192": "Marktschellenberg",
}

df_ms = pd.read_csv(DATA_DIR / f"precipitation_03192.csv", parse_dates=["date"])
df_loipl = pd.read_csv(DATA_DIR / f"precipitation_00515.csv", parse_dates=["date"])

# Zeit als Index
df_ms = df_ms.set_index("date").sort_index()
df_loipl = df_loipl.set_index("date").sort_index()


def christmas_precipitation(df, start="12-24", end="12-26"):
    years = sorted(df.index.year.unique())
    results = []

    for year in years:
        period = df.loc[f"{year}-{start}":f"{year}-{end}"]
        if len(period) == 3 and period["precipitation_mm"].notna().all():
            results.append({
                "year": year,
                "precipitation_mm": period["precipitation_mm"].sum()
            })

    return pd.DataFrame(results).set_index("year")

christmas_ms = christmas_precipitation(df_ms)
christmas_loipl = christmas_precipitation(df_loipl)

def christmas_ranking(christmas):
    return christmas.sort_values(
        "precipitation_mm",
        ascending=False
    )

print(christmas_ranking(christmas_ms).head(10))
print(christmas_ranking(christmas_loipl).head(10))


def december_precipitation(df):
    december = df[df.index.month == 12]
    # Monatssummen je Jahr
    monthly_sum = december["precipitation_mm"].resample("YE").sum(min_count=31)

    # Nur vollständige Dezember berücksichtigen
    monthly_sum.index = monthly_sum.index.year

    return monthly_sum


dec_ms = december_precipitation(df_ms)
dec_loipl = december_precipitation(df_loipl)

print("Marktschellenberg:")
print(f"Mittlerer Dezemberniederschlag: {dec_ms.mean():.1f} mm")

print("\nLoipl:")
print(f"Mittlerer Dezemberniederschlag: {dec_loipl.mean():.1f} mm")


def find_2day_events(df, threshold=140):

    precip = df["precipitation_mm"]

    rolling_sum = precip.rolling(
        window=2,
        min_periods=2
    ).sum()

    consecutive = df.index.to_series().diff().dt.days.eq(1)

    hits = (rolling_sum >= threshold) & consecutive

    # Treffer zusammenfassen, wenn ihre Enddaten aufeinanderfolgen
    groups = (hits != hits.shift()).cumsum()

    events = []

    for _, group in hits[hits].groupby(groups[hits]):

        end_dates = group.index

        # Erster Starttag und letzter Endtag
        start_date = end_dates[0] - pd.Timedelta(days=1)
        end_date = end_dates[-1]

        period = df.loc[start_date:end_date, "precipitation_mm"]

        events.append({
            "start_date": start_date,
            "end_date": end_date,
            "duration_days": len(period),
            "total_precipitation_mm": period.sum(),
            "max_2day_precipitation_mm": rolling_sum.loc[end_dates].max()
        })

    return pd.DataFrame(events)

events_ms = find_2day_events(df_ms, threshold=140)
events_loipl = find_2day_events(df_loipl, threshold=140)

print("Marktschellenberg")
print(events_ms.to_string(index=False))

print("\nLoipl")
print(events_loipl.to_string(index=False))


for name, events, df in [
    ("Marktschellenberg", events_ms, df_ms),
    ("Loipl", events_loipl, df_loipl)
]:
    years = (df.index.max() - df.index.min()).days / 365.25

    print(f"\n{name}")
    print(f"Anzahl Ereignisse: {len(events)}")
    print(f"Beobachtungsdauer: {years:.1f} Jahre")
    print(f"Häufigkeit: 1 Ereignis alle {years / len(events):.1f} Jahre"
          if len(events) > 0 else "Keine Ereignisse")

