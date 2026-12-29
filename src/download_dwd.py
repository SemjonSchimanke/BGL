from pathlib import Path
from urllib.parse import urljoin
import re
import requests

# Alte Daten werden nicht automatisch aktualisiert.
# Sie müssen manuell gelöscht werden.

BASE_URL = (
    "https://opendata.dwd.de/climate_environment/CDC/"
    "observations_germany/climate/daily/more_precip/"
)

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "raw"

STATION_NAMES = ("Loipl", "Marktschellenberg")


def get_text(url):
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return response.content.decode("latin-1")


def find_stations():
    """Find station IDs in the DWD station catalogue."""
    url = urljoin(
        BASE_URL,
        "historical/RR_Tageswerte_Beschreibung_Stationen.txt"
    )
    lines = get_text(url).splitlines()

    stations = {}

    for line in lines:
        for name in STATION_NAMES:
            if re.search(rf"\b{re.escape(name)}\b", line, re.I):
                station_id = line.split()[0]
                if station_id.isdigit():
                    stations[station_id.zfill(5)] = name
                    print(f"Found: {name}, ID {station_id}")

    return stations


def get_archives(period):
    """Get archive filenames from a CDC directory."""
    url = urljoin(BASE_URL, f"{period}/")
    html = get_text(url)

    return sorted(set(re.findall(
        r'tageswerte_RR_\d{5}_[^"/<> ]+\.zip',
        html
    )))


def download_file(url, target):
    """Download a file unless it already exists."""
    if target.exists():
        print(f"Already exists: {target.name}")
        return

    target.parent.mkdir(parents=True, exist_ok=True)

    response = requests.get(url, timeout=120)
    response.raise_for_status()
    target.write_bytes(response.content)

    print(f"Downloaded: {target.name}")


def main():
    stations = find_stations()

    if not stations:
        raise RuntimeError("No matching stations found.")

    for period in ("historical", "recent"):
        archives = get_archives(period)

        for station_id, name in stations.items():
            prefix = f"tageswerte_RR_{station_id}_"

            matches = [
                filename for filename in archives
                if filename.startswith(prefix)
            ]

            if not matches:
                print(f"No {period} archive for {name}")
                continue

            for filename in matches:
                url = urljoin(BASE_URL, f"{period}/{filename}")
                target = DATA_DIR / period / filename
                download_file(url, target)


if __name__ == "__main__":
    main()
