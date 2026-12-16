# Weather Analysis — Historical Weather Intelligence

A reproducible Python project that cleans and aligns historical weather observations, reports data quality, and produces a standalone HTML analytics report with six charts and downloadable CSV summaries. Unlike a live weather service, this project analyzes the records already committed in this repository.

![Six charts generated from the repository's first 72 timestamp rows](docs/chart-preview.jpg)

*Chart preview only: first 72 rows of each source metric, 36 cities, October 2012. The full dataset can be analyzed using the commands below. The preview is not a full-period finding or a browser screenshot.*

## Overview

- Combine six hourly weather tables using timestamp and city as the observation key.
- Convert Kelvin temperature readings to Celsius before computing averages.
- Preserve missing observations instead of forward-filling across cities.
- Validate source timestamps, numeric ranges and city selection.
- Filter by city and a date window, and optionally use a small preview sample.
- Export an offline HTML report, a city temperature summary and a metric completeness table.

## Architecture

```mermaid
flowchart LR
  A[Six weather CSVs] --> B[Validate and reshape]
  C[City metadata] --> B
  B --> D[Outer alignment by timestamp and city]
  D --> E[Observed-only aggregation and coverage]
  E --> F[HTML charts]
  E --> G[CSV summaries]
```

## Run locally

Tested with Python 3.12 and pinned Pandas, NumPy and Matplotlib versions. No API keys or server are needed.

```bash
git clone https://github.com/connectwithsagar/Weather-Analysis.git
cd Weather-Analysis
python -m venv .venv
```

Activate the environment: Windows PowerShell `.venv\Scripts\Activate.ps1`; Linux/macOS `source .venv/bin/activate`.

```bash
pip install -r requirements.txt
python Analysis.py
```

Open `reports/report.html` in your browser. Generated outputs are intentionally excluded from version control.

Quick preview using the first 72 rows of each source metric:

```bash
python Analysis.py --sample-rows 72 --output-dir reports/preview
```

Compare selected cities in a specified time range:

```bash
python Analysis.py --city "New York" --city "Toronto" --start 2015-01-01 --end 2016-01-01
```

Start is inclusive and end is exclusive. Repeat `--city` to compare cities. Set `--data-dir` to use another directory with the same CSV structure. Set `--min-coverage 0.9` to require 90% observed temperature coverage for city ranking.

## Report outputs

| File | Description |
| --- | --- |
| `report.html` | Self-contained, responsive HTML analytics report; no internet required |
| `city_summary.csv` | Observed mean temperature, counts, coverage fraction and eligibility per city |
| `data_quality.csv` | Observed and aligned slot counts, with coverage fraction by metric |

The report includes chronological temperature trends, warmest/coolest eligible cities, Pearson correlations, wind-speed distribution, weather-description frequencies and data completeness. Date ranges of 90 days or less use daily means; longer ranges use calendar-month means.

## Dataset and methodology

The repository contains `temperature.csv`, `humidity.csv`, `pressure.csv`, `wind_speed.csv`, `wind_direction.csv`, `weather_description.csv` and `city_attributes.csv`. Its schema and initial timestamp match the [Historical Hourly Weather Data 2012–2017 dataset on Kaggle](https://www.kaggle.com/datasets/selfishgene/historical-hourly-weather-data). The original repository does not document provenance, so this identification and reuse permissions should be confirmed before redistributing data beyond the existing repository.

Temperature values are treated as Kelvin and converted to Celsius; humidity as percent, pressure as hPa, and wind direction as degrees. The wind-speed unit is not documented in this repository, so its chart retains source units without claiming km/h. Source timestamps are not assigned an assumed timezone.

No imputation is performed. Coverage is calculated against aligned timestamp/city slots from the union of source timestamps; gaps absent from **all** source files are not counted. Means use available observations rather than equal weighting by city, year or month. City ranking uses an 80% minimum temperature coverage threshold by default, but coverage alone cannot eliminate seasonal biases. Correlations are exploratory and use available paired observations with at least three rows.

## Tests

```bash
python -m unittest discover -s tests -v
```

Seven offline regression tests cover conversion, missingness, validity checks, data alignment, coverage ranking, city/date/sample filtering and HTML/CSV exports.

The preview was generated using actual small excerpts of all six repository metric files and the city metadata. The complete dataset still needs an end-to-end run on a local clone; no live weather or forecasting service is implemented.

## Skills demonstrated

Python · Pandas · NumPy · Matplotlib · data reshaping · time-series aggregation · data-quality reporting · reproducible analytics · regression testing
