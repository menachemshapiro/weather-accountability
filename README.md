# Weather Accountability — Tzfat

Public timestamped forecasts and reproducible accuracy comparisons. [Dashboard after deployment](https://menachemshapiro.github.io/weather-accountability/).

## Setup
In Settings → Pages → Build and deployment → Source select GitHub Actions. In Actions → Record and verify weather → Run workflow, collect live forecasts only. Collection runs every two hours at minute 17 UTC and commits snapshots before building the dashboard. A separate workflow, Import historical weather and repair reference gaps, runs daily at 03:43 UTC and can also be run manually. It fetches missing or incomplete recent reference days and processes up to three unfinished historical months by default. Completed months are skipped; the next live workflow incorporates new historical records into the dashboard. Missed live snapshots cannot be recreated exactly from historical model archives. GitHub schedules can be delayed or disabled after inactivity.

Local use: Python 3.11+, standard library only.
```sh
python3 -m unittest discover -s tests -v
python3 tracker.py daily
python3 tracker.py backfill --days 30
python3 -m http.server 8000 --directory docs
```

## Polling efficiency
The dashboard compares the overlapping future daily values of successive snapshots 1.5–3 hours apart. A rolling date window alone is not a forecast revision. It reports comparable checks, changes, unchanged checks, and median observed change gaps over the last 28 days. Review after at least 14 observed days, 100 comparisons and 10 gaps. These are detection times, not exact model issue times; verify against [official model update metadata](https://open-meteo.com/en/docs/model-updates) before tuning. All models retain the two-hour schedule for now. The optional per-model `poll_interval_hours` setting supports reviewed longer intervals, without deleting past snapshots. Compare AM/PM coverage and update availability before changing it; a planned skip is not a source failure.

## Methods
Seven configured Open-Meteo forecast products, not seven independent consumer services. Raw timestamped snapshots are never overwritten. Local calendar-day lead and AM/PM slot; earliest snapshot per model/date/lead/slot scored. Forecast API failures and missing values are not treated as zero. Historical fixed hourly lead offsets are aggregated into complete local days and kept separate from live snapshots. ERA5 reanalysis is a modeled reference, not measured weather; available with a delay. Station data may be imported as data/station.csv with header date,source,high,low,precip,wind (°C, mm, km/h). Use consistent local days; station and ERA5 scores remain separate. The dashboard uses matched cases for comparisons and shows counts, mean absolute errors, signed high bias and wet-day CSI (hits / hits + misses + false alarms) with a 1 mm threshold. No probabilities are scored. Small samples are not conclusive.

Apple Weather, AccuWeather, Google Weather, IMS forecast and automatic Har Knaan station observations are not integrated. Access and licensing must be verified first. No personal address is used. Noncommercial personal research; review upstream terms before wider redistribution.

Sources: [Open-Meteo forecast](https://open-meteo.com/en/docs), [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api), [ERA5](https://open-meteo.com/en/docs/historical-weather-api), [IMS](https://ims.gov.il/en).
