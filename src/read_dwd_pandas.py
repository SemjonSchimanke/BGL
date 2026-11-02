
from pathlib import Path
from zipfile import ZipFile
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "raw"


def read_precipitation_zip(zip_path):
    """Read daily DWD precipitation observations from a ZIP archive."""
    with ZipFile(zip_path) as archive:
        filenames = [
            name for name in archive.namelist()
            if name.startswith("produkt_")
            and name.endswith(".txt")
        ]

        if len(filenames) != 1:
            raise ValueError(
                f"Expected one product file in {zip_path.name}, "
                f"found {len(filenames)}"
            )

        with archive.open(filenames[0]) as file:
            df = pd.read_csv(
                file,
                sep=";",
                encoding="latin-1",
                na_values=[-999, -999.0],
                skipinitialspace=True,
            )

    df.columns = df.columns.str.strip()

    df["MESS_DATUM"] = pd.to_datetime(
        df["MESS_DATUM"].astype(str),
        format="%Y%m%d"
    )

    return df


def main():
    zip_files = sorted(DATA_DIR.rglob("*.zip"))

    for zip_path in zip_files:
        df = read_precipitation_zip(zip_path)

        print(f"\n{zip_path.name}")
        print(f"Rows: {len(df)}")
        print(f"Columns: {df.columns.tolist()}")

        print("First observation:", df["MESS_DATUM"].min())
        print("Last observation: ", df["MESS_DATUM"].max())

        if "RSK" in df.columns:
            print("Valid precipitation values:", df["RSK"].count())
            print("Missing precipitation values:", df["RSK"].isna().sum())


if __name__ == "__main__":
    main()
