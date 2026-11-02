from pathlib import Path
from zipfile import ZipFile
from datetime import datetime
import csv
import io

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "raw"

VARIABLES = ("STATIONS_ID", "MESS_DATUM", "RS")


def read_dwd_zip(zip_path):
    """Read daily precipitation from a DWD ZIP archive."""

    with ZipFile(zip_path) as archive:
        product_files = [
            name for name in archive.namelist()
            if name.startswith("produkt_") and name.endswith(".txt")
        ]

        if len(product_files) != 1:
            raise ValueError(
                f"Expected one product file in {zip_path.name}"
            )

        with archive.open(product_files[0]) as file:
            text = io.TextIOWrapper(file, encoding="latin-1")
            reader = csv.DictReader(
                text, delimiter=";", skipinitialspace=True
            )

            records = []

            for row in reader:
                row = {
                    key.strip(): value.strip()
                    for key, value in row.items()
                    if key is not None
                }

                record = {
                    "station_id": int(row["STATIONS_ID"]),
                    "date": datetime.strptime(
                        row["MESS_DATUM"], "%Y%m%d"
                    ).date(),
                    "precipitation_mm": None
                }

                value = float(row["RS"])

                if value != -999:
                    record["precipitation_mm"] = value

                records.append(record)

    return records


def main():
    for zip_path in sorted(DATA_DIR.rglob("*.zip")):
        records = read_dwd_zip(zip_path)

        dates = [r["date"] for r in records]
        values = [
            r["precipitation_mm"]
            for r in records
            if r["precipitation_mm"] is not None
        ]

        print(f"\n{zip_path.name}")
        print(f"Records: {len(records)}")
        print(f"First date: {min(dates)}")
        print(f"Last date:  {max(dates)}")
        print(f"Valid precipitation values: {len(values)}")
        print(f"Missing precipitation values: {len(records) - len(values)}")

        if values:
            print(f"Total precipitation: {sum(values):.1f} mm")
            print(f"Maximum daily precipitation: {max(values):.1f} mm")


if __name__ == "__main__":
    main()
