"""Reproducible historical weather analysis. Run python Analysis.py --help."""
from __future__ import annotations

import argparse
import base64
import html
import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

METRICS = {
    "temperature": "temperature.csv",
    "humidity": "humidity.csv",
    "pressure": "pressure.csv",
    "wind_speed": "wind_speed.csv",
    "wind_direction": "wind_direction.csv",
    "weather_description": "weather_description.csv",
}
LABELS = {"temperature": "Temperature (°C)", "humidity": "Humidity (%)",
          "pressure": "Pressure (hPa)", "wind_speed": "Wind speed (source units)",
          "wind_direction": "Wind direction (°)", "weather_description": "Weather description"}
TEAL = "#087f8c"
INK = "#163345"
COLORS = [TEAL, "#f19d55", "#536cc3", "#70b9a9"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "text.color": INK,
                     "axes.edgecolor": "#c9d8dd", "axes.titleweight": "bold"})


def load_data(folder: Path, cities=None, start=None, end=None, sample_rows=None):
    """Outer-align observations by unique timestamp/city; never fill missing values."""
    if sample_rows is not None and sample_rows <= 0:
        raise ValueError("Sample rows must be positive.")
    metadata = pd.read_csv(folder / "city_attributes.csv")
    if "City" not in metadata or metadata["City"].isna().any() or metadata["City"].duplicated().any():
        raise ValueError("city_attributes.csv must contain unique nonempty City values")
    known = metadata["City"].tolist()
    selected = list(dict.fromkeys(cities or known))
    unknown = set(selected) - set(known)
    if unknown:
        raise ValueError("Unknown cities: " + ", ".join(sorted(unknown)))
    start = pd.Timestamp(start) if start else None
    end = pd.Timestamp(end) if end else None
    if start is not None and end is not None and start >= end:
        raise ValueError("End must be later than start (end is exclusive).")
    pieces = []
    for metric, filename in METRICS.items():
        raw = pd.read_csv(folder / filename, usecols=["datetime", *selected], nrows=sample_rows)
        raw["datetime"] = pd.to_datetime(raw["datetime"], errors="raise")
        if raw["datetime"].isna().any() or raw["datetime"].duplicated().any():
            raise ValueError(f"{filename}: invalid or duplicate timestamps")
        raw = raw.set_index("datetime").sort_index()
        if start is not None:
            raw = raw.loc[raw.index >= start]
        if end is not None:
            raw = raw.loc[raw.index < end]
        raw.columns.name = "city"
        if metric != "weather_description":
            raw = raw.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            if metric == "temperature":
                raw = raw.where(raw > 0) - 273.15
            elif metric == "humidity":
                raw = raw.where(raw.ge(0) & raw.le(100))
            elif metric == "pressure":
                raw = raw.where(raw > 0)
            elif metric == "wind_speed":
                raw = raw.where(raw >= 0)
            elif metric == "wind_direction":
                raw = raw.where(raw.ge(0) & raw.le(360))
        else:
            raw = raw.apply(lambda col: col.astype("string").str.strip().str.lower().replace("", pd.NA))
        pieces.append(raw.stack(future_stack=True).rename(metric))
    data = pd.concat(pieces, axis=1, join="outer").sort_index()
    if data.empty:
        raise ValueError("No timestamp/city records match these filters.")
    return data


def summarize(data: pd.DataFrame, min_coverage: float = 0.8):
    if not 0 <= min_coverage <= 1:
        raise ValueError("Coverage threshold must be between 0 and 1.")
    city = data.groupby(level="city", sort=True)
    ranks = city["temperature"].agg(["mean", "count", "size"])
    ranks["coverage"] = ranks["count"] / ranks["size"]
    ranks = ranks.rename(columns={"mean": "mean_c", "count": "observations", "size": "slots"})
    ranks["eligible"] = ranks["coverage"].ge(min_coverage) & ranks["mean_c"].notna()
    ranks = ranks.sort_values("mean_c", ascending=False)
    quality = pd.DataFrame({"observations": data.count(), "slots": len(data)})
    quality["coverage"] = quality["observations"] / quality["slots"]
    return ranks, quality


def figure(title, xlabel=None, ylabel=None):
    fig, ax = plt.subplots(figsize=(8.5, 3.8), layout="constrained")
    ax.set_title(title, loc="left", fontsize=13, pad=14)
    if xlabel: ax.set_xlabel(xlabel)
    if ylabel: ax.set_ylabel(ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.16)
    return fig, ax


def embed(fig, alt):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return f'<img alt="{html.escape(alt, quote=True)}" src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def charts(data, ranks, quality):
    results = []
    dates = data.index.get_level_values("datetime")
    short = dates.max() - dates.min() <= pd.Timedelta(days=90)
    freq = "D" if short else "MS"
    trend = data["temperature"].groupby(pd.Grouper(level="datetime", freq=freq)).mean()
    fig, ax = figure("Observed temperature over time", ylabel="Mean temperature (°C)")
    ax.plot(trend.index, trend, color=TEAL, lw=2, marker="o", markersize=3)
    fig.autofmt_xdate()
    results.append((embed(fig, "Chronological mean temperature"), "Daily means for windows of 90 days or less; otherwise calendar-month means. Each available reading contributes equally."))
    eligible = ranks.loc[ranks["eligible"]]
    extremes = pd.concat([eligible.head(5), eligible.tail(5)]).loc[lambda d: ~d.index.duplicated()].sort_values("mean_c")
    fig, ax = figure("Warmest and coolest eligible cities", xlabel="Mean temperature (°C)")
    if extremes.empty:
        ax.text(.5, .5, "No cities meet the coverage threshold", ha="center", transform=ax.transAxes)
    else:
        ax.barh(extremes.index, extremes["mean_c"], color=[TEAL if n < extremes["mean_c"].median() else "#f19d55" for n in extremes["mean_c"]])
        ax.axvline(0, color="#a3b8be", lw=.8)
    results.append((embed(fig, "Warmest and coolest cities"), "Ranks use observed mean temperature only, filtered by coverage. Unequal seasonal coverage can still bias comparisons."))
    cols = ["temperature", "humidity", "pressure", "wind_speed"]
    corr = data[cols].corr(min_periods=3)
    fig, ax = figure("Correlation between observed metrics")
    m = ax.imshow(corr.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1)
    names = ["Temp.", "Humidity", "Pressure", "Wind"]
    ax.set_xticks(range(4), names); ax.set_yticks(range(4), names)
    ax.grid(False)
    for i in range(4):
        for j in range(4):
            v = corr.iloc[i,j]
            ax.text(j,i,f"{v:.2f}" if pd.notna(v) else "—",ha="center",va="center",color="white" if abs(v)>.65 else INK)
    fig.colorbar(m,ax=ax,shrink=.8)
    results.append((embed(fig, "Correlation matrix"), "Pearson correlation, using available paired records with at least three observations. Correlation does not imply causation."))
    fig, ax = figure("Wind speed distribution", xlabel="Wind speed (source units)", ylabel="Observations")
    ax.hist(data["wind_speed"].dropna(), bins=25, color=TEAL, edgecolor="white")
    results.append((embed(fig, "Wind speed frequency distribution"), "Source wind-speed units are not documented in the repository; no km/h conversion is assumed."))
    fig, ax = figure("Most frequent weather descriptions", xlabel="Observed records")
    counts = data["weather_description"].value_counts().head(10).sort_values()
    ax.barh(counts.index, counts, color="#536cc3")
    results.append((embed(fig, "Most frequent weather descriptions"), "Recorded category counts, excluding missing values."))
    fig, ax = figure("Data coverage by metric", xlabel="Nonmissing timestamp / city slots (%)")
    ax.barh([LABELS[k].split(" (")[0] for k in quality.index], quality["coverage"]*100, color=TEAL)
    ax.set_xlim(0,100)
    results.append((embed(fig, "Completeness percentage by metric"), "Coverage uses the union of source timestamps, not an assumed uninterrupted hourly schedule."))
    return results


def write_report(data, out: Path, min_coverage=.8, sample_rows=None):
    out.mkdir(parents=True, exist_ok=True)
    ranks, quality = summarize(data, min_coverage)
    ranks.to_csv(out/"city_summary.csv", index_label="city")
    quality.to_csv(out/"data_quality.csv", index_label="metric")
    dates = data.index.get_level_values("datetime")
    n_cities = data.index.get_level_values("city").nunique()
    avg = data.temperature.mean()
    avg_label = f"{avg:.1f} °C" if pd.notna(avg) else "—"
    cards = [("Cities", f"{n_cities:,}"), ("Timestamp / city slots", f"{len(data):,}"),
             ("Observed mean", avg_label), ("Temperature coverage", f"{quality.loc['temperature','coverage']:.1%}")]
    card_html = "".join(f'<div class="stat"><span>{k}</span><strong>{v}</strong></div>' for k,v in cards)
    chart_html = "".join(f'<section>{img}<p>{html.escape(note)}</p></section>' for img,note in charts(data,ranks,quality))
    table = ranks.rename(columns={"mean_c":"Mean °C", "observations":"Observed", "slots":"Slots", "coverage":"Coverage", "eligible":"Eligible"}).to_html(float_format=lambda v:f"{v:.2f}", escape=True, border=0)
    sample_label = f'<div class="note"><b>Preview only:</b> this report uses at most the first {sample_rows:,} timestamp rows from each source CSV, not the full dataset.</div>' if sample_rows is not None else ""
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Weather Analysis | Historical Report</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#edf3f5;color:#163345;font:15px/1.55 system-ui,sans-serif}}main{{max-width:1310px;margin:auto;padding:38px 24px 50px}}header{{background:#163345;color:white;border-radius:20px;padding:32px}}h1{{font-size:clamp(32px,5vw,52px);letter-spacing:-.055em;margin:0 0 8px;line-height:1.15}}header p{{color:#c2dce2;margin:0}}.note{{background:#fff1db;border:1px solid #eac98c;border-radius:12px;padding:14px;margin:18px 0}}.stats,.plots{{display:grid;gap:16px;margin:20px 0}}.stats{{grid-template-columns:repeat(4,1fr)}}.plots{{grid-template-columns:repeat(2,minmax(0,1fr))}}.stat,section{{background:#fff;border:1px solid #d5e3e7;border-radius:15px;padding:18px}}.stat span{{display:block;color:#446873;font-size:13px}}.stat strong{{font-size:clamp(23px,3vw,34px);letter-spacing:-.045em;display:block;margin-top:6px}}section img{{width:100%;height:auto;display:block}}section p{{color:#446873;font-size:13px;margin:12px 0 0}}h2{{font-size:22px;margin:26px 0 12px}}.table{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap}}th,td{{padding:9px 12px;border-bottom:1px solid #e6eef0}}thead{{background:#e8f2f2}}th:first-child{{text-align:left}}footer{{color:#446873;font-size:13px;margin-top:22px}}@media(max-width:800px){{.stats{{grid-template-columns:repeat(2,1fr)}}.plots{{grid-template-columns:1fr}}main{{padding:18px 12px}}header{{padding:22px}}}}
</style></head><body><main><header><h1>Historical weather analysis</h1><p>{dates.min():%Y-%m-%d %H:%M} – {dates.max():%Y-%m-%d %H:%M} · Observed records, not live forecasts</p></header>{sample_label}<div class="stats">{card_html}</div><h2>Weather patterns and completeness</h2><div class="plots">{chart_html}</div><section><h2>City temperature summary</h2><p>Eligibility threshold: {min_coverage:.0%} coverage. Coverage is represented as a fraction in this table.</p><div class="table">{table}</div></section><footer>Source: repository CSVs. Kelvin converted to Celsius. Missing and invalid readings remain missing; timestamps use the source time convention. No forecasts or imputed weather are included.</footer></main></body></html>"""
    (out/"report.html").write_text(page, encoding="utf-8")
    return out/"report.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    parser.add_argument("--city", action="append", help="Exact city name (repeat for multiple cities)")
    parser.add_argument("--start", help="Inclusive source timestamp, e.g. 2015-01-01")
    parser.add_argument("--end", help="Exclusive source timestamp, e.g. 2016-01-01")
    parser.add_argument("--min-coverage", type=float, default=.8)
    parser.add_argument("--sample-rows", type=int, help="Read only the first N rows of each metric file; clearly label the preview.")
    args = parser.parse_args()
    try:
        data = load_data(args.data_dir, args.city, args.start, args.end, args.sample_rows)
        report = write_report(data, args.output_dir, args.min_coverage, args.sample_rows)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Analysis error: {exc}\n")
    print(f"Report: {report.resolve()}")


if __name__ == "__main__":
    main()
