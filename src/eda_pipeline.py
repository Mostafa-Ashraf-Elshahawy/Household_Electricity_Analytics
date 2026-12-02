"""Reusable EDA & Visualization pipeline for Household Electric Power Consumption.

Produces:
  1. Validated raw + valid minute-level DataFrames and derived energy features.
  2. Complete statistical audit, outage catalog, STL decomposition, and tests.
  3. Eight publication-grade static charts saved to ``visualizations/``.
  4. Compact multi-dimensional JSON payload used to render the standalone
     interactive dashboard in ``reports/``.

Run directly from project root or ``src/``:
    python src/eda_pipeline.py
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.seasonal import STL

# ---------------------------------------------------------------------------
# Consistent Colorblind-Safe Palette (aligned with Project_Documentation.docx)
# ---------------------------------------------------------------------------
PALETTE = {
    "navy": "#1B365D",       # Primary active power / main structural color
    "blue": "#2B5B84",       # Secondary accent / weekday
    "cobalt": "#0072B2",     # Sub_metering_3 (Water heater & AC) / Winter
    "teal": "#009E73",       # Sub_metering_2 (Laundry & Fridge) / Spring
    "amber": "#E69F00",      # Sub_metering_1 (Kitchen) / Summer
    "vermilion": "#D55E00",  # Peak / Alert / Outage / Weekend
    "purple": "#CC79A7",     # Autumn
    "slate": "#6C757D",      # Unmetered residual / Baseline
    "light_bg": "#F4F7FA",   # Soft tint matching Word doc table callouts
    "grid": "#E2E8F0",       # Subtle gridline
    "text": "#1E293B",       # Dark charcoal text
    "muted": "#64748B",      # Secondary label text
}

SEASON_ORDER = ["Winter", "Spring", "Summer", "Autumn"]
SEASON_MAP = {
    12: "Winter", 1: "Winter", 2: "Winter",
    3: "Spring", 4: "Spring", 5: "Spring",
    6: "Summer", 7: "Summer", 8: "Summer",
    9: "Autumn", 10: "Autumn", 11: "Autumn",
}
SEASON_COLORS = {
    "Winter": PALETTE["cobalt"],
    "Spring": PALETTE["teal"],
    "Summer": PALETTE["amber"],
    "Autumn": PALETTE["purple"],
}
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
NUM_COLS = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3",
]
POWER_BINS = [0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 15.0]
POWER_BIN_LABELS = ["0-0.5 kW", "0.5-1 kW", "1-2 kW", "2-3 kW", "3-4 kW", "4-5 kW", ">5 kW"]


def resolve_project_root(start: Path | None = None) -> Path:
    """Locate the repository root containing ``data/raw``."""
    base = (start or Path(__file__)).resolve()
    for candidate in [base, *base.parents]:
        if (candidate / "data" / "raw").exists():
            return candidate
    raise FileNotFoundError("Could not locate repository root containing data/raw.")


def ensure_raw_txt(project_root: Path) -> Path:
    """Ensure ``household_power_consumption.txt`` exists, unzipping if needed."""
    raw_dir = project_root / "data" / "raw"
    txt_path = raw_dir / "household_power_consumption.txt"
    zip_path = raw_dir / "individual+household+electric+power+consumption.zip"
    if not txt_path.exists():
        if not zip_path.exists():
            raise FileNotFoundError(f"Missing both {txt_path} and {zip_path}.")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(raw_dir)
    return txt_path


def load_household_data(project_root: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load raw UCI electricity data and prepare derived analytical features.

    Returns:
        df_raw: Full 2,075,259-row DataFrame indexed by Datetime (retaining NaN outages).
        df_valid: Valid 2,049,280-row DataFrame with energy, power-factor, and calendar features.
    """
    root = resolve_project_root(project_root)
    txt_path = ensure_raw_txt(root)

    df_raw = pd.read_csv(
        txt_path,
        sep=";",
        na_values=["?", ""],
        low_memory=False,
    )
    df_raw["Datetime"] = pd.to_datetime(
        df_raw["Date"].astype(str) + " " + df_raw["Time"].astype(str),
        format="%d/%m/%Y %H:%M:%S",
    )
    for col in NUM_COLS:
        df_raw[col] = pd.to_numeric(df_raw[col], errors="coerce")

    df_raw = df_raw.set_index("Datetime").sort_index()
    df = df_raw.dropna(subset=NUM_COLS).copy()

    # Derived electrical & energy-balance features
    df["Total_Wh"] = df["Global_active_power"] * 1000.0 / 60.0
    df["Sub_metered_Wh"] = df["Sub_metering_1"] + df["Sub_metering_2"] + df["Sub_metering_3"]
    df["Unmetered_Wh"] = df["Total_Wh"] - df["Sub_metered_Wh"]
    df["Apparent_power_kVA"] = (df["Voltage"] * df["Global_intensity"]) / 1000.0
    calc_s = np.sqrt(df["Global_active_power"] ** 2 + df["Global_reactive_power"] ** 2)
    df["Calc_S_kVA"] = calc_s
    df["Power_factor"] = np.where(calc_s > 0, df["Global_active_power"] / calc_s, np.nan)

    # Calendar features
    df["Year"] = df.index.year
    df["Month"] = df.index.month
    df["YearMonth"] = df.index.to_period("M").astype(str)
    df["DayOfWeek"] = df.index.dayofweek
    df["DayName"] = df.index.day_name()
    df["IsWeekend"] = df["DayOfWeek"] >= 5
    df["Hour"] = df.index.hour
    df["Season"] = df["Month"].map(SEASON_MAP)
    df["Power_Bin"] = pd.cut(
        df["Global_active_power"],
        bins=POWER_BINS,
        labels=POWER_BIN_LABELS,
        right=True,
    )
    return df_raw, df


def compute_outage_blocks(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Identify contiguous logging outages where sensor measurements are NaN."""
    is_na = df_raw["Global_active_power"].isna()
    block_id = (is_na != is_na.shift()).cumsum()
    na_idx = df_raw.index[is_na]
    blocks = (
        pd.DataFrame({"ts": na_idx, "block": block_id[is_na].values})
        .groupby("block")
        .agg(start=("ts", "min"), end=("ts", "max"), minutes=("ts", "count"))
        .sort_values("minutes", ascending=False)
        .reset_index(drop=True)
    )
    blocks["hours"] = blocks["minutes"] / 60.0
    blocks["days"] = blocks["minutes"] / 1440.0
    return blocks


def _safe_q(series: pd.Series, q: float) -> float:
    """Return quantile safely when a resampled or grouped bucket is empty."""
    return float(series.quantile(q)) if len(series) else np.nan


def compute_eda_summaries(df_raw: pd.DataFrame, df: pd.DataFrame) -> dict[str, Any]:
    """Compute statistical audits, aggregations, STL decomposition, and hypothesis tests."""
    outages = compute_outage_blocks(df_raw)

    # Monthly completeness & KPIs
    raw_m = df_raw.groupby(df_raw.index.to_period("M").astype(str))["Global_active_power"].agg(
        raw_rows="size", valid_rows="count"
    )
    monthly = df.groupby("YearMonth").agg(
        mean_kw=("Global_active_power", "mean"),
        median_kw=("Global_active_power", "median"),
        p25_kw=("Global_active_power", lambda s: _safe_q(s, 0.25)),
        p75_kw=("Global_active_power", lambda s: _safe_q(s, 0.75)),
        p95_kw=("Global_active_power", lambda s: _safe_q(s, 0.95)),
        max_kw=("Global_active_power", "max"),
        total_kwh=("Total_Wh", lambda s: s.sum() / 1000.0),
        sm1_kwh=("Sub_metering_1", lambda s: s.sum() / 1000.0),
        sm2_kwh=("Sub_metering_2", lambda s: s.sum() / 1000.0),
        sm3_kwh=("Sub_metering_3", lambda s: s.sum() / 1000.0),
        unm_kwh=("Unmetered_Wh", lambda s: s.sum() / 1000.0),
        mean_v=("Voltage", "mean"),
        mean_rp=("Global_reactive_power", "mean"),
        mean_pf=("Power_factor", "mean"),
    )
    monthly = raw_m.join(monthly)
    monthly["complete_pct"] = monthly["valid_rows"] / monthly["raw_rows"] * 100.0
    monthly["year"] = monthly.index.str[:4].astype(int)
    monthly["month_num"] = monthly.index.str[5:7].astype(int)

    # Daily aggregation + STL decomposition
    daily_raw_cnt = df_raw["Global_active_power"].resample("D").size()
    daily = df.resample("D").agg(
        valid_mins=("Global_active_power", "count"),
        mean_kw=("Global_active_power", "mean"),
        median_kw=("Global_active_power", "median"),
        p95_kw=("Global_active_power", lambda s: _safe_q(s, 0.95)),
        max_kw=("Global_active_power", "max"),
        total_kwh=("Total_Wh", lambda s: s.sum() / 1000.0),
        sm1_kwh=("Sub_metering_1", lambda s: s.sum() / 1000.0),
        sm2_kwh=("Sub_metering_2", lambda s: s.sum() / 1000.0),
        sm3_kwh=("Sub_metering_3", lambda s: s.sum() / 1000.0),
        unm_kwh=("Unmetered_Wh", lambda s: s.sum() / 1000.0),
        mean_v=("Voltage", "mean"),
        mean_rp=("Global_reactive_power", "mean"),
        mean_pf=("Power_factor", "mean"),
    )
    daily["raw_mins"] = daily_raw_cnt
    daily["complete_pct"] = np.where(daily["raw_mins"] > 0, daily["valid_mins"] / daily["raw_mins"] * 100.0, 0.0)

    daily_for_stl = (
        daily["mean_kw"]
        .where(daily["valid_mins"] >= 720)
        .loc["2006-12-17":"2010-11-25"]
        .interpolate(method="time")
    )
    stl = STL(daily_for_stl, period=365, robust=True).fit()
    resid_std = float(stl.resid.std())
    anomalies = stl.resid[stl.resid.abs() > 3.0 * resid_std].sort_values(key=abs, ascending=False)

    # Hypothesis validation on complete days (>= 1400 valid minutes)
    full_days = daily[daily["valid_mins"] >= 1400].copy()
    full_days["IsWeekend"] = full_days.index.dayofweek >= 5
    full_days["Season"] = full_days.index.month.map(SEASON_MAP)

    wkday_kw = full_days[~full_days["IsWeekend"]]["mean_kw"]
    wkend_kw = full_days[full_days["IsWeekend"]]["mean_kw"]
    mw_u, mw_p = stats.mannwhitneyu(wkday_kw, wkend_kw, alternative="two-sided")

    season_groups = [full_days[full_days["Season"] == s]["mean_kw"] for s in SEASON_ORDER]
    kw_h, kw_p = stats.kruskal(*season_groups)

    corr_cols = [
        "Global_active_power", "Global_reactive_power", "Voltage", "Global_intensity",
        "Sub_metering_1", "Sub_metering_2", "Sub_metering_3", "Unmetered_Wh", "Power_factor",
    ]
    corr_pearson = df[corr_cols].corr(method="pearson")
    corr_spearman = df[corr_cols].corr(method="spearman")

    # Top peak events (separated by at least 60 minutes so we capture distinct episodes)
    top_candidates = df.nlargest(2000, "Global_active_power").copy()
    selected_peaks = []
    for ts, row in top_candidates.iterrows():
        if all(abs((ts - prev_ts).total_seconds()) >= 3600 for prev_ts, _ in selected_peaks):
            selected_peaks.append((ts, row))
        if len(selected_peaks) >= 15:
            break
    peak_events = pd.DataFrame(
        [
            {
                "Timestamp": ts,
                "Global_active_power_kW": float(r["Global_active_power"]),
                "Global_intensity_A": float(r["Global_intensity"]),
                "Voltage_V": float(r["Voltage"]),
                "Total_Wh": float(r["Total_Wh"]),
                "SM1_Wh": float(r["Sub_metering_1"]),
                "SM2_Wh": float(r["Sub_metering_2"]),
                "SM3_Wh": float(r["Sub_metering_3"]),
                "Unmetered_Wh": float(r["Unmetered_Wh"]),
            }
            for ts, r in selected_peaks
        ]
    )

    return {
        "outages": outages,
        "monthly": monthly,
        "daily": daily,
        "full_days": full_days,
        "stl": stl,
        "stl_resid_std": resid_std,
        "anomalies": anomalies,
        "tests": {
            "mann_whitney_u": float(mw_u),
            "mann_whitney_p": float(mw_p),
            "weekday_daily_mean": float(wkday_kw.mean()),
            "weekday_daily_median": float(wkday_kw.median()),
            "weekend_daily_mean": float(wkend_kw.mean()),
            "weekend_daily_median": float(wkend_kw.median()),
            "kruskal_h": float(kw_h),
            "kruskal_p": float(kw_p),
        },
        "corr_pearson": corr_pearson,
        "corr_spearman": corr_spearman,
        "peak_events": peak_events,
    }


def _configure_matplotlib() -> None:
    """Apply clean, consistent global Matplotlib styling."""
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.color": PALETTE["grid"],
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
        "grid.alpha": 0.85,
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "axes.labelcolor": PALETTE["text"],
        "xtick.color": PALETTE["muted"],
        "ytick.color": PALETTE["muted"],
        "legend.frameon": True,
        "legend.framealpha": 0.95,
        "legend.facecolor": "white",
        "legend.edgecolor": "#E2E8F0",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })


def _save_fig(fig: plt.Figure, out_dir: Path, filename: str) -> Path:
    """Save figure at 300 DPI and close to free memory."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def generate_all_charts(
    df_raw: pd.DataFrame,
    df: pd.DataFrame,
    summaries: dict[str, Any],
    output_dir: Path,
) -> list[Path]:
    """Generate the 8 publication-grade EDA charts in ``visualizations/``."""
    _configure_matplotlib()
    saved: list[Path] = []
    monthly: pd.DataFrame = summaries["monthly"]
    daily: pd.DataFrame = summaries["daily"]
    outages: pd.DataFrame = summaries["outages"]
    stl = summaries["stl"]

    # -----------------------------------------------------------------------
    # Chart 1: Data Completeness, Major Outages & Energy-Balance Residuals
    # -----------------------------------------------------------------------
    fig = plt.figure(figsize=(14, 8.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.38, wspace=0.26)
    ax1 = fig.add_subplot(gs[0, :])
    ax2 = fig.add_subplot(gs[1, 0])
    ax3 = fig.add_subplot(gs[1, 1])

    x_m = np.arange(len(monthly))
    bar_colors = [
        PALETTE["vermilion"] if p < 98.0 else PALETTE["navy"]
        for p in monthly["complete_pct"]
    ]
    ax1.bar(x_m, monthly["complete_pct"], color=bar_colors, width=0.72, alpha=0.9)
    ax1.axhline(100.0, color=PALETTE["teal"], linestyle=":", linewidth=1.2, label="100% Complete")
    ax1.set_ylim(0, 138)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_ylabel("Valid Records (%)")
    ax1.set_title("Monthly Data Completeness (Dec 2006 – Nov 2010): Five Multi-Day Logger Outages Drive Missingness", loc="left", pad=10)
    tick_idx = np.arange(0, len(monthly), 3)
    ax1.set_xticks(tick_idx)
    ax1.set_xticklabels(monthly.index[tick_idx], rotation=30, ha="right", fontsize=8.5)
    outage_offsets = {
        "2007-04": (2.0, 14),
        "2009-06": (-1.5, 14),
        "2010-01": (-3.6, 14),
        "2010-03": (-0.6, 24),
        "2010-08": (-0.2, 21),
        "2010-09": (1.8, 28),
    }
    for idx, row in enumerate(monthly.itertuples()):
        if row.complete_pct < 98.0:
            dx, dy = outage_offsets.get(row.Index, (0, 12))
            ax1.annotate(
                f"{row.Index} ({row.complete_pct:.1f}%)",
                xy=(idx, row.complete_pct),
                xytext=(idx + dx, row.complete_pct + dy),
                ha="center",
                fontsize=7.8,
                fontweight="bold",
                color=PALETTE["vermilion"],
                arrowprops=dict(arrowstyle="->", color=PALETTE["vermilion"], lw=0.9),
            )
    # Annotate boundary partial months cleanly above outage callouts
    ax1.annotate("Partial start (Dec 16, 2006)", xy=(0, 100), xytext=(1.5, 125),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["muted"], lw=0.9), fontsize=8, color=PALETTE["muted"])
    ax1.annotate("Partial end (Nov 26, 2010)", xy=(len(monthly)-1, 100), xytext=(len(monthly)-11.0, 127),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["muted"], lw=0.9), fontsize=8, color=PALETTE["muted"])

    # Bottom-left: Top 9 Outages >= 60 min
    major_out = outages[outages["minutes"] >= 60].head(9).iloc[::-1]
    labels_out = [f"{r.start.strftime('%Y-%m-%d')} ({r.minutes:,} min)" for r in major_out.itertuples()]
    ax2.barh(labels_out, major_out["hours"], color=PALETTE["vermilion"], alpha=0.88, height=0.62)
    ax2.set_xlabel("Outage Duration (Hours)")
    ax2.set_title("All 9 Contiguous Outages ≥ 1 Hour (Max: 5.02 Days in Aug 2010)", loc="left", fontsize=11)
    ax2.set_xlim(0, major_out["hours"].max() * 1.22)
    for i, hrs in enumerate(major_out["hours"]):
        ax2.text(hrs + 1.8, i, f"{hrs:.1f} h", va="center", fontsize=8.5, color=PALETTE["text"])

    # Bottom-right: Negative Unmetered_Wh residual audit
    neg_unm = df.loc[df["Unmetered_Wh"] < 0, "Unmetered_Wh"]
    ax3.hist(neg_unm, bins=30, color=PALETTE["cobalt"], edgecolor="white", alpha=0.88)
    ax3.axvline(-1.0, color=PALETTE["vermilion"], linestyle="--", linewidth=1.3, label="<-1.0 Wh (33 rows)")
    ax3.set_xlabel("Unmetered Residual (Wh/min)")
    ax3.set_ylabel("Minute Count")
    ax3.set_title(f"Energy-Balance Residual Errors (n={len(neg_unm):,}; 0.051% of valid rows)", loc="left", fontsize=11)
    ax3.legend(loc="upper left", fontsize=8.5)
    ax3.text(
        0.04, 0.72,
        f"Min residual: {neg_unm.min():.2f} Wh\nMinor meter sync/rounding\nartifact (99.95% rows ≥ 0)",
        transform=ax3.transAxes,
        fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.4", facecolor=PALETTE["light_bg"], edgecolor="#CBD5E1"),
    )

    fig.suptitle(
        "Data Quality & Coverage Audit: 25,979 Simultaneous Sensor Dropouts (1.25%) Across 71 Blocks",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=0.98
    )
    saved.append(_save_fig(fig, output_dir, "01_data_completeness_and_outages.png"))

    # -----------------------------------------------------------------------
    # Chart 2: Distributions, Skewness, Zero-Inflation & Outliers
    # -----------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.2))
    fig.subplots_adjust(hspace=0.34, wspace=0.22)

    # (a) Global active power histogram
    ax = axes[0, 0]
    gap = df["Global_active_power"]
    ax.hist(gap, bins=90, range=(0, 8.5), density=True, color=PALETTE["navy"], alpha=0.82, edgecolor="white", linewidth=0.3)
    ax.axvline(gap.mean(), color=PALETTE["vermilion"], linestyle="-", lw=1.8, label=f"Mean: {gap.mean():.2f} kW")
    ax.axvline(gap.median(), color=PALETTE["amber"], linestyle="--", lw=1.8, label=f"Median: {gap.median():.2f} kW")
    ax.axvline(3.358, color=PALETTE["purple"], linestyle=":", lw=1.8, label="IQR Upper Fence: 3.36 kW (4.6%)")
    ax.set_xlim(0, 8.5)
    ax.set_xlabel("Global Active Power (kW)")
    ax.set_ylabel("Probability Density")
    ax.set_title("A. Active Power Distribution (Bimodal + Right-Skewed, skew=1.79)", loc="left", fontsize=11)
    ax.legend(fontsize=8.5)
    ax.annotate("Standby/Baseload\nmode (~0.25–0.4 kW)", xy=(0.35, 1.32), xytext=(1.55, 1.25),
                arrowprops=dict(arrowstyle="->", color=PALETTE["text"], lw=1.0), fontsize=8.5,
                bbox=dict(boxstyle="round,pad=0.3", facecolor=PALETTE["light_bg"], edgecolor="#CBD5E1"))

    # (b) Voltage distribution
    ax = axes[0, 1]
    volt = df["Voltage"]
    ax.hist(volt, bins=75, range=(226, 253), density=True, color=PALETTE["cobalt"], alpha=0.80, edgecolor="white", linewidth=0.3)
    ax.axvline(volt.mean(), color=PALETTE["navy"], lw=1.8, label=f"Mean: {volt.mean():.2f} V (SD: {volt.std():.2f} V)")
    ax.axvline(233.14, color=PALETTE["vermilion"], ls="--", lw=1.4, label="IQR Fences: 233.1 – 248.7 V")
    ax.axvline(248.74, color=PALETTE["vermilion"], ls="--", lw=1.4)
    ax.axvline(230.0, color=PALETTE["muted"], ls=":", lw=1.3, label="EU Nominal 230 V")
    ax.set_xlabel("Voltage (V) — Zoomed [226–253 V]")
    ax.set_ylabel("Probability Density")
    ax.set_title("B. Mains Voltage Distribution (Near-Symmetric, Mild Left Skew = -0.33)", loc="left", fontsize=11)
    ax.legend(loc="upper left", fontsize=8.2)

    # (c) Sub-meter active-state distributions (non-zero intervals) with zero% callout
    ax = axes[1, 0]
    sm_names = ["Sub_metering_1\n(Kitchen)", "Sub_metering_2\n(Laundry/Fridge)", "Sub_metering_3\n(Water Heater/AC)"]
    sm_cols = ["Sub_metering_1", "Sub_metering_2", "Sub_metering_3"]
    sm_colors = [PALETTE["amber"], PALETTE["teal"], PALETTE["cobalt"]]
    active_samples = [df.loc[df[c] > 0, c].sample(n=min(120_000, int((df[c] > 0).sum())), random_state=42) for c in sm_cols]
    bp = ax.boxplot(active_samples, orientation="horizontal", patch_artist=True, showfliers=False, widths=0.52,
                    medianprops=dict(color=PALETTE["navy"], linewidth=2.0))
    for patch, col in zip(bp["boxes"], sm_colors):
        patch.set_facecolor(col)
        patch.set_alpha(0.85)
    ax.set_yticks([1, 2, 3])
    ax.set_yticklabels(sm_names, fontsize=9.5)
    ax.set_xlabel("Active Energy Rate When > 0 (Wh/min)")
    ax.set_xlim(0, 74)
    ax.set_title("C. Sub-Meter Active-State Ranges (Excluding Zero-Draw Minutes)", loc="left", fontsize=11)
    for idx, c in enumerate(sm_cols, start=1):
        zero_pct = (df[c] == 0).mean() * 100
        p99_nz = df.loc[df[c] > 0, c].quantile(0.99)
        ax.text(58.5, idx, f"Zero min: {zero_pct:.1f}%\nActive P99: {p99_nz:.0f} Wh",
                va="center", fontsize=8.2,
                bbox=dict(boxstyle="round,pad=0.3", facecolor=PALETTE["light_bg"], edgecolor="#CBD5E1"))

    # (d) Reactive power & Power factor by load state
    ax = axes[1, 1]
    pf_low = df.loc[df["Global_active_power"] < 0.5, "Power_factor"].sample(n=100_000, random_state=42)
    pf_mid = df.loc[(df["Global_active_power"] >= 0.5) & (df["Global_active_power"] < 2.0), "Power_factor"].sample(n=100_000, random_state=42)
    pf_high = df.loc[df["Global_active_power"] >= 2.0, "Power_factor"].sample(n=100_000, random_state=42)
    ax.hist([pf_low, pf_mid, pf_high], bins=35, range=(0.65, 1.0), density=True,
            color=[PALETTE["slate"], PALETTE["teal"], PALETTE["navy"]],
            alpha=0.65, histtype="stepfilled",
            label=["Baseload (<0.5 kW): mean PF=0.935", "Moderate (0.5–2 kW): mean PF=0.986", "High Load (≥2 kW): mean PF=0.997"])
    ax.set_xlabel("Estimated Power Factor (P / S)")
    ax.set_ylabel("Density")
    ax.set_title("D. Power Factor Shifts From Inductive Baseload to Resistive Peaks", loc="left", fontsize=11)
    ax.legend(loc="upper left", fontsize=8.2)

    fig.suptitle(
        "Variable Distributions & Outliers: Strong Right-Skew, Zero-Inflation & Bimodal Regimes",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=0.97
    )
    saved.append(_save_fig(fig, output_dir, "02_distributions_and_outliers.png"))

    # -----------------------------------------------------------------------
    # Chart 3: Long-Term Daily Trend, STL Trend & Outage/Holiday Anomalies
    # -----------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8.5), gridspec_kw={"height_ratios": [1.35, 1.0]})
    fig.subplots_adjust(hspace=0.36)

    valid_d = daily[daily["valid_mins"] >= 720]
    roll30 = valid_d["mean_kw"].rolling(30, min_periods=15).mean()
    ax1.plot(valid_d.index, valid_d["mean_kw"], color="#94A3B8", lw=0.75, alpha=0.65, label="Daily Mean Active Power")
    ax1.plot(roll30.index, roll30.values, color=PALETTE["cobalt"], lw=1.6, label="30-Day Rolling Mean")
    ax1.plot(stl.trend.index, stl.trend.values, color=PALETTE["vermilion"], lw=2.3, label="STL Long-Term Trend (1.13 → 1.07 kW)")
    # Highlight major outages
    for r in outages[outages["hours"] >= 24].itertuples():
        ax1.axvspan(r.start, r.end, color=PALETTE["vermilion"], alpha=0.14)
    ax1.axvspan(pd.Timestamp("2008-08-01"), pd.Timestamp("2008-08-31"), color=PALETTE["amber"], alpha=0.18, label="Aug 2008 Vacation Spell (0.28 kW avg)")
    ax1.annotate("Christmas Peak\n2006-12-23 (3.31 kW avg / 79.6 kWh)",
                 xy=(pd.Timestamp("2006-12-23"), 3.31), xytext=(pd.Timestamp("2007-03-10"), 3.15),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["navy"], lw=1.0), fontsize=8.5, fontweight="bold", color=PALETTE["navy"])
    ax1.annotate("Aug 2008 Vacation\n(25 days < 0.30 kW)",
                 xy=(pd.Timestamp("2008-08-18"), 0.22), xytext=(pd.Timestamp("2008-01-05"), 0.12),
                 arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.2), fontsize=8.5, fontweight="bold", color="#9A6700",
                 bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#FDE68A", alpha=0.92))
    ax1.set_ylim(0, 3.65)
    ax1.set_ylabel("Daily Mean Power (kW)")
    ax1.set_title("A. 4-Year Daily Power Trajectory, STL Trend & Anomalous Spells (Shaded Red = ≥24h Sensor Outages)", loc="left")
    ax1.legend(loc="upper right", ncol=2, fontsize=8.5)
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

    # Bottom: Monthly mean + IQR ribbon + partial coverage note
    m_dates = pd.to_datetime(monthly.index + "-01")
    ax2.fill_between(m_dates, monthly["p25_kw"], monthly["p75_kw"], color=PALETTE["cobalt"], alpha=0.18, label="Monthly IQR (25th–75th pct)")
    ax2.plot(m_dates, monthly["mean_kw"], marker="o", ms=4.2, color=PALETTE["navy"], lw=2.0, label="Monthly Mean (kW)")
    ax2.plot(m_dates, monthly["median_kw"], linestyle="--", color=PALETTE["teal"], lw=1.5, label="Monthly Median (kW)")
    ax2.set_ylim(0, 2.75)
    ax2.set_ylabel("Active Power (kW)")
    ax2.set_title("B. Monthly Mean vs. Median & Interquartile Range (2006-12 Reflects Only 16 Winter Days)", loc="left")
    ax2.legend(loc="upper right", ncol=3, fontsize=8.5)
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

    fig.suptitle(
        "Long-Term Trend & Seasonality: Stable ~1.09 kW Baseline With Strong Winter Peaks & Aug 2008 Dip",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=0.97
    )
    saved.append(_save_fig(fig, output_dir, "03_long_term_trend_and_stl_anomalies.png"))

    # -----------------------------------------------------------------------
    # Chart 4: Seasonal Distribution & Year-over-Year Monthly Profile
    # -----------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 6.0), gridspec_kw={"width_ratios": [1.0, 1.32]})
    fig.subplots_adjust(wspace=0.26)

    full_days = summaries["full_days"]
    seas_data = [full_days.loc[full_days["Season"] == s, "mean_kw"].values for s in SEASON_ORDER]
    vp = ax1.violinplot(seas_data, showmeans=False, showmedians=False, widths=0.72)
    for body, s in zip(vp["bodies"], SEASON_ORDER):
        body.set_facecolor(SEASON_COLORS[s])
        body.set_alpha(0.32)
        body.set_edgecolor(SEASON_COLORS[s])
    bp = ax1.boxplot(seas_data, widths=0.28, patch_artist=True, showfliers=True,
                     flierprops=dict(marker="o", markersize=3.5, alpha=0.5, markerfacecolor=PALETTE["muted"]),
                     medianprops=dict(color=PALETTE["navy"], linewidth=2.0))
    for box, s in zip(bp["boxes"], SEASON_ORDER):
        box.set_facecolor(SEASON_COLORS[s])
        box.set_alpha(0.82)
    means_s = [np.mean(d) for d in seas_data]
    ax1.scatter([1, 2, 3, 4], means_s, color=PALETTE["vermilion"], zorder=5, s=42, label="Seasonal Mean")
    for i, mval in enumerate(means_s, start=1):
        ax1.text(i + 0.18, mval, f"{mval:.2f} kW", va="center", fontsize=8.5, fontweight="bold", color=PALETTE["navy"])
    ax1.set_xticks([1, 2, 3, 4])
    ax1.set_xticklabels(SEASON_ORDER, fontsize=10)
    ax1.set_ylim(0, 3.6)
    ax1.set_ylabel("Daily Mean Active Power (kW)")
    kw_h = summaries["tests"]["kruskal_h"]
    ax1.set_title(f"A. Seasonal Load (Kruskal H={kw_h:.1f}, p<1e-100)", loc="left", fontsize=11)
    ax1.legend(loc="upper right", fontsize=8.5)

    # Right: Year-over-Year Monthly Overlay
    yr_colors = {2007: PALETTE["cobalt"], 2008: PALETTE["vermilion"], 2009: PALETTE["teal"], 2010: PALETTE["navy"]}
    for yr, col in yr_colors.items():
        sub = monthly[monthly["year"] == yr].sort_values("month_num")
        ax2.plot(sub["month_num"], sub["mean_kw"], marker="o", ms=5, lw=2.0, color=col, label=f"{yr}" + (" (through Nov 26)" if yr == 2010 else ""))
    dec06 = monthly.loc["2006-12", "mean_kw"]
    ax2.scatter([12], [dec06], color=PALETTE["amber"], s=95, zorder=6, marker="D", edgecolor=PALETTE["navy"], label="2006 (Dec 16–31 only)")
    ax2.annotate("Aug 2008 Vacation\n(0.28 kW vs 0.66–0.76 kW)", xy=(8, 0.28), xytext=(3.6, 0.14),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["vermilion"], lw=1.2), fontsize=8.5, fontweight="bold", color=PALETTE["vermilion"])
    ax2.set_xticks(range(1, 13))
    ax2.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax2.set_ylim(0, 2.2)
    ax2.set_ylabel("Monthly Mean Active Power (kW)")
    ax2.set_title("B. Year-over-Year Monthly Profile (Winter ~2× Summer)", loc="left", fontsize=11)
    ax2.legend(loc="upper center", ncol=2, fontsize=8.3)

    fig.suptitle(
        "Seasonal & Calendar Patterns: Consistent Winter Heating Peak & Summer Holiday Trough",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=1.01
    )
    saved.append(_save_fig(fig, output_dir, "04_seasonality_and_calendar_patterns.png"))

    # -----------------------------------------------------------------------
    # Chart 5: Diurnal Weekday vs Weekend Curves & 7x24 Heatmap
    # -----------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 5.9), gridspec_kw={"width_ratios": [1.05, 1.25]})
    fig.subplots_adjust(wspace=0.28)

    wk_hr = df.groupby(["IsWeekend", "Hour"])["Global_active_power"].agg(
        mean="mean",
        p25=lambda s: _safe_q(s, 0.25),
        p75=lambda s: _safe_q(s, 0.75),
    ).unstack(0)
    hrs = np.arange(24)
    ax1.fill_between(hrs, wk_hr[("p25", False)], wk_hr[("p75", False)], color=PALETTE["cobalt"], alpha=0.14)
    ax1.fill_between(hrs, wk_hr[("p25", True)], wk_hr[("p75", True)], color=PALETTE["vermilion"], alpha=0.12)
    ax1.plot(hrs, wk_hr[("mean", False)], marker="o", ms=4, lw=2.3, color=PALETTE["cobalt"], label="Weekdays (Mon–Fri Mean ± IQR)")
    ax1.plot(hrs, wk_hr[("mean", True)], marker="s", ms=4, lw=2.3, color=PALETTE["vermilion"], label="Weekends (Sat–Sun Mean ± IQR)")
    ax1.annotate("07:00 Weekday Surge\n(1.72 vs 0.96 kW)", xy=(7, 1.715), xytext=(1.0, 2.22),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["cobalt"], lw=1.1), fontsize=8.5, fontweight="bold", color=PALETTE["cobalt"])
    ax1.annotate("Weekend Afternoon\n+62–68% Higher (14–17h)", xy=(14, 1.522), xytext=(10.5, 2.48),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["vermilion"], lw=1.1), fontsize=8.5, fontweight="bold", color=PALETTE["vermilion"])
    ax1.set_xticks(range(0, 24, 2))
    ax1.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)], rotation=30, ha="right", fontsize=8.5)
    ax1.set_ylim(0, 3.05)
    ax1.set_ylabel("Active Power (kW)")
    ax1.set_xlabel("Hour of Day")
    ax1.set_title(f"A. 24-Hour Load: Weekday vs. Weekend (p={summaries['tests']['mann_whitney_p']:.1e})", loc="left", fontsize=10.8)
    ax1.legend(loc="upper left", fontsize=8.3)

    # Heatmap: DayOfWeek x Hour
    piv = df.groupby(["DayOfWeek", "Hour"])["Global_active_power"].mean().unstack(1)
    im = ax2.imshow(piv.values, aspect="auto", cmap="YlGnBu", vmin=0.35, vmax=2.20)
    ax2.set_yticks(range(7))
    ax2.set_yticklabels(DAY_ORDER, fontsize=9.5)
    ax2.set_xticks(range(0, 24, 2))
    ax2.set_xticklabels([f"{h:02d}" for h in range(0, 24, 2)], fontsize=8.5)
    ax2.set_xlabel("Hour of Day (00–23)")
    ax2.set_title("B. Day-of-Week × Hour Heatmap of Mean Active Power (kW)", loc="left", fontsize=10.8)
    ax2.grid(False)
    cbar = fig.colorbar(im, ax=ax2, pad=0.02)
    cbar.set_label("Mean Power (kW)", fontsize=9.5)
    # Subtle numeric values for key cells or clean visual
    for d_i in range(7):
        for h_i in range(0, 24, 3):
            val = piv.iloc[d_i, h_i]
            txt_col = "white" if val > 1.45 else PALETTE["text"]
            ax2.text(h_i, d_i, f"{val:.1f}", ha="center", va="center", fontsize=7.2, color=txt_col)

    fig.suptitle(
        "Intraday & Weekly Routines: Bimodal Morning/Evening Peaks & Weekend Midday Shift",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=1.01
    )
    saved.append(_save_fig(fig, output_dir, "05_diurnal_weekday_weekend_heatmap.png"))

    # -----------------------------------------------------------------------
    # Chart 6: Peak Demand, Load Duration Curve & Peak Anatomy
    # -----------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.0, 6.1), gridspec_kw={"width_ratios": [1.05, 1.2]})
    fig.subplots_adjust(wspace=0.35)

    pcts = np.linspace(0, 100, 501)
    ldc_vals = np.percentile(df["Global_active_power"].values, pcts)
    # Reverse to classic Load Duration Curve (% of time >= Power)
    exceed_pct = 100.0 - pcts
    ax1.plot(exceed_pct, ldc_vals, color=PALETTE["navy"], lw=2.3, label="1-Min Load Duration Curve")
    ax1.fill_between(exceed_pct, 0, ldc_vals, color=PALETTE["cobalt"], alpha=0.14)
    mean_kw = df["Global_active_power"].mean()
    ax1.axhline(mean_kw, color=PALETTE["teal"], ls="--", lw=1.6, label=f"Mean Demand: {mean_kw:.2f} kW")
    ax1.axhline(3.264, color=PALETTE["amber"], ls=":", lw=1.6, label="Top 5% Threshold (P95): 3.26 kW")
    ax1.axhline(11.122, color=PALETTE["vermilion"], ls="-.", lw=1.4, label="1-Min Peak: 11.12 kW (PAPR = 10.19×)")
    ax1.set_xlim(0, 100)
    ax1.set_ylim(0, 11.8)
    ax1.set_xlabel("% of Valid Minutes Exceeding Power Level")
    ax1.set_ylabel("Global Active Power (kW)")
    ax1.set_title("A. Load Duration Curve (46.7% < 0.5 kW)", loc="left", fontsize=11)
    ax1.legend(loc="upper right", fontsize=8.3)

    # Right: Top 6 distinct Peak Episodes stacked by Wh/min attribution
    top6 = summaries["peak_events"].head(6).iloc[::-1]
    y_lbls = [ts.strftime("%Y-%m-%d %H:%M") for ts in top6["Timestamp"]]
    y_pos = np.arange(len(top6))
    sm1_w = top6["SM1_Wh"].values
    sm2_w = top6["SM2_Wh"].values
    sm3_w = top6["SM3_Wh"].values
    unm_w = top6["Unmetered_Wh"].values
    ax2.barh(y_pos, sm1_w, color=PALETTE["amber"], label="SM1: Kitchen", height=0.56)
    ax2.barh(y_pos, sm2_w, left=sm1_w, color=PALETTE["teal"], label="SM2: Laundry", height=0.56)
    ax2.barh(y_pos, sm3_w, left=sm1_w + sm2_w, color=PALETTE["cobalt"], label="SM3: Heater/AC", height=0.56)
    ax2.barh(y_pos, unm_w, left=sm1_w + sm2_w + sm3_w, color=PALETTE["slate"], label="Unmetered", height=0.56)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(y_lbls, fontsize=9)
    ax2.set_xlabel("Minute Energy Draw (Wh/min)")
    ax2.set_xlim(0, 224)
    ax2.set_ylim(-0.6, 6.2)
    ax2.set_title("B. Top 6 Peak Episodes (>9.6 kW) by Circuit", loc="left", fontsize=11)
    for i, r in enumerate(top6.itertuples()):
        ax2.text(r.Total_Wh + 2.5, i, f"{r.Global_active_power_kW:.2f} kW", va="center", fontsize=8.5, fontweight="bold", color=PALETTE["navy"])
    ax2.legend(loc="upper center", bbox_to_anchor=(0.48, 1.01), ncol=4, fontsize=7.8)

    fig.suptitle(
        "Peak Demand & Capacity Profiling: Rare Simultaneous Multi-Circuit Spikes Drive 10.19× PAPR",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=1.01
    )
    saved.append(_save_fig(fig, output_dir, "06_peak_demand_and_papr_analysis.png"))

    # -----------------------------------------------------------------------
    # Chart 7: Sub-Meter Energy Attribution (Overall, Yearly Shift & 24h)
    # -----------------------------------------------------------------------
    fig = plt.figure(figsize=(14.5, 8.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.15], hspace=0.38, wspace=0.25)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[1, :])

    # Top-left: Overall 4-year Energy Share (clean horizontal bar instead of cluttered pie)
    tot_kwh = df["Total_Wh"].sum() / 1000.0
    shares = pd.Series({
        "Unmetered Residual": df["Unmetered_Wh"].sum() / 1000.0,
        "Sub_metering_3 (Water Heater/AC)": df["Sub_metering_3"].sum() / 1000.0,
        "Sub_metering_2 (Laundry/Fridge)": df["Sub_metering_2"].sum() / 1000.0,
        "Sub_metering_1 (Kitchen)": df["Sub_metering_1"].sum() / 1000.0,
    }).iloc[::-1]
    sh_cols = [PALETTE["amber"], PALETTE["teal"], PALETTE["cobalt"], PALETTE["slate"]]
    ax1.barh(shares.index, shares.values, color=sh_cols, height=0.58)
    ax1.set_xlim(0, shares.max() * 1.32)
    ax1.set_xlabel("Cumulative Active Energy (kWh)")
    ax1.set_title(f"A. 4-Year Total Energy Attribution ({tot_kwh:,.0f} kWh)", loc="left", fontsize=11)
    for i, (lbl, val) in enumerate(shares.items()):
        ax1.text(val + 350, i, f"{val:,.0f} kWh ({val/tot_kwh*100:.1f}%)", va="center", fontsize=8.8, fontweight="bold", color=PALETTE["text"])

    # Top-right: Annual Structural Shift (2007-2010 full/near-full years)
    yr_sub = df[df["Year"] >= 2007].groupby("Year")[["Sub_metering_1", "Sub_metering_2", "Sub_metering_3", "Unmetered_Wh"]].sum()
    yr_pct = yr_sub.div(yr_sub.sum(axis=1), axis=0) * 100.0
    x_y = np.arange(len(yr_pct))
    b1 = yr_pct["Sub_metering_1"].values
    b2 = yr_pct["Sub_metering_2"].values
    b3 = yr_pct["Sub_metering_3"].values
    bu = yr_pct["Unmetered_Wh"].values
    ax2.bar(x_y, b1, color=PALETTE["amber"], label="SM1 (Kitchen)", width=0.56)
    ax2.bar(x_y, b2, bottom=b1, color=PALETTE["teal"], label="SM2 (Laundry/Fridge)", width=0.56)
    ax2.bar(x_y, b3, bottom=b1 + b2, color=PALETTE["cobalt"], label="SM3 (Water Heater/AC)", width=0.56)
    ax2.bar(x_y, bu, bottom=b1 + b2 + b3, color=PALETTE["slate"], label="Unmetered", width=0.56)
    for i in range(len(yr_pct)):
        ax2.text(i, b1[i] + b2[i] + b3[i] / 2, f"{b3[i]:.1f}%", ha="center", va="center", color="white", fontweight="bold", fontsize=9)
        ax2.text(i, b1[i] + b2[i] + b3[i] + bu[i] / 2, f"{bu[i]:.1f}%", ha="center", va="center", color="white", fontweight="bold", fontsize=9)
    ax2.set_xticks(x_y)
    ax2.set_xticklabels(["2007", "2008", "2009", "2010*"], fontsize=9.5)
    ax2.set_ylim(0, 122)
    ax2.set_yticks([0, 25, 50, 75, 100])
    ax2.set_ylabel("Share of Annual Energy (%)")
    ax2.set_title("B. Annual Circuit Mix Shift: SM3 Rose 31.1% → 41.0% (*2010 ends Nov 26)", loc="left", fontsize=10.5)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, 1.01), fontsize=8.0, ncol=2)

    # Bottom: 24-Hour Circuit Decomposition (Wh/min stacked area)
    hr_sub = df.groupby("Hour")[["Sub_metering_1", "Sub_metering_2", "Sub_metering_3", "Unmetered_Wh"]].mean()
    hrs = np.arange(24)
    ax3.stackplot(
        hrs,
        hr_sub["Sub_metering_3"],
        hr_sub["Sub_metering_1"],
        hr_sub["Sub_metering_2"],
        hr_sub["Unmetered_Wh"],
        labels=[
            "SM3: Water Heater & AC (peaks 07–10h morning heating)",
            "SM1: Kitchen (peaks 19–21h dinner + weekend lunch)",
            "SM2: Laundry & Fridge (peaks 12–14h)",
            "Unmetered Residual (lighting, plug loads, evening peak)",
        ],
        colors=[PALETTE["cobalt"], PALETTE["amber"], PALETTE["teal"], PALETTE["slate"]],
        alpha=0.88,
    )
    ax3.set_xticks(hrs)
    ax3.set_xticklabels([f"{h:02d}:00" for h in hrs], rotation=25, ha="right", fontsize=8.5)
    ax3.set_xlim(0, 23)
    ax3.set_ylim(0, 35)
    ax3.set_ylabel("Mean Energy Rate (Wh/min)")
    ax3.set_xlabel("Hour of Day")
    ax3.set_title("C. 24-Hour Circuit Attribution: Morning Water Heating vs. Evening Unmetered & Cooking Peak", loc="left", fontsize=11)
    ax3.legend(loc="upper left", ncol=2, fontsize=8.5)

    fig.suptitle(
        "Sub-Meter Energy Decomposition: Half of Electricity Is Unmetered; SM3 Dominates Metered Circuits",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=0.98
    )
    saved.append(_save_fig(fig, output_dir, "07_submeter_energy_attribution.png"))

    # -----------------------------------------------------------------------
    # Chart 8: Electrical Relationships, Voltage Sag & Power Factor
    # -----------------------------------------------------------------------
    fig = plt.figure(figsize=(14.5, 6.2))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1.0, 1.05], wspace=0.30)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])

    # Panel A: Pearson Correlation Heatmap (lower triangle)
    short_cols = {
        "Global_active_power": "Active Power",
        "Global_reactive_power": "Reactive Pwr",
        "Voltage": "Voltage",
        "Global_intensity": "Intensity",
        "Sub_metering_1": "SM1 Kitchen",
        "Sub_metering_2": "SM2 Laundry",
        "Sub_metering_3": "SM3 Heater",
        "Unmetered_Wh": "Unmetered",
        "Power_factor": "Power Factor",
    }
    corr = summaries["corr_pearson"].rename(index=short_cols, columns=short_cols)
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    masked_corr = np.ma.masked_where(mask, corr.values)
    im = ax1.imshow(masked_corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax1.set_xticks(range(len(corr)))
    ax1.set_yticks(range(len(corr)))
    ax1.set_xticklabels(corr.columns, rotation=38, ha="right", fontsize=8.3)
    ax1.set_yticklabels(corr.index, fontsize=8.3)
    ax1.grid(False)
    for i in range(len(corr)):
        for j in range(i + 1):
            v = corr.iloc[i, j]
            tc = "white" if abs(v) > 0.55 else PALETTE["text"]
            ax1.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.3, color=tc)
    ax1.set_title("A. Pearson Correlation Matrix\n(Note: Spearman SM2–Reactive ρ=0.43)", loc="left", fontsize=10.5)
    cbar1 = fig.colorbar(im, ax=ax1, fraction=0.046, pad=0.04)
    cbar1.ax.tick_params(labelsize=8)

    # Panel B: Active Power vs Intensity hexbin (200k stratified sample for crispness)
    samp = df.sample(n=200_000, random_state=42)
    hb = ax2.hexbin(samp["Global_intensity"], samp["Global_active_power"], gridsize=45, cmap="Blues", mincnt=1, bins="log")
    x_line = np.linspace(0, 48, 100)
    # Linear fit
    slope, intercept = np.polyfit(samp["Global_intensity"], samp["Global_active_power"], 1)
    ax2.plot(x_line, slope * x_line + intercept, color=PALETTE["vermilion"], lw=1.8, ls="--",
             label=f"Linear fit: P = {slope:.3f}·I {intercept:+.3f}\n(r = 0.9989)")
    ax2.set_xlim(0, 48)
    ax2.set_ylim(0, 11.5)
    ax2.set_xlabel("Global Intensity (A)")
    ax2.set_ylabel("Global Active Power (kW)")
    ax2.set_title("B. Active Power vs. Current\n(Near-Deterministic Ohm/AC Scaling)", loc="left", fontsize=10.5)
    ax2.legend(loc="upper left", fontsize=8.2)

    # Panel C: Voltage Sag & Power Factor across Load Brackets
    vbin = df.groupby("Power_Bin", observed=False).agg(
        mean_v=("Voltage", "mean"),
        p10_v=("Voltage", lambda s: np.percentile(s, 10)),
        p90_v=("Voltage", lambda s: np.percentile(s, 90)),
        mean_pf=("Power_factor", "mean"),
    )
    xb = np.arange(len(vbin))
    ax3.fill_between(xb, vbin["p10_v"], vbin["p90_v"], color=PALETTE["cobalt"], alpha=0.16, label="Voltage 10th–90th pct")
    ax3.plot(xb, vbin["mean_v"], marker="o", ms=5, lw=2.2, color=PALETTE["cobalt"], label="Mean Voltage (V)")
    ax3.set_ylim(229.0, 248.5)
    ax3.set_xticks(xb)
    ax3.set_xticklabels(POWER_BIN_LABELS, rotation=30, ha="right", fontsize=8.2)
    ax3.set_ylabel("Voltage (V) — Zoomed [229–248 V]", color=PALETTE["cobalt"])
    ax3.tick_params(axis="y", labelcolor=PALETTE["cobalt"])
    ax3.annotate("-6.69 V Sag\n(241.9 → 235.2 V)", xy=(6, 235.19), xytext=(4.05, 231.0),
                 arrowprops=dict(arrowstyle="->", color=PALETTE["vermilion"], lw=1.2),
                 fontsize=8.1, fontweight="bold", color=PALETTE["vermilion"],
                 bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#FED7AA", alpha=0.95))

    ax3_r = ax3.twinx()
    ax3_r.spines["top"].set_visible(False)
    ax3_r.plot(xb, vbin["mean_pf"], marker="s", ms=4.5, lw=2.0, ls="--", color=PALETTE["vermilion"], label="Mean Power Factor")
    ax3_r.set_ylim(0.90, 1.022)
    ax3_r.set_ylabel("Mean Power Factor", color=PALETTE["vermilion"])
    ax3_r.tick_params(axis="y", labelcolor=PALETTE["vermilion"])
    ax3_r.grid(False)
    ax3.set_title("C. Voltage Sag & Power Factor\nAcross Active Load Brackets", loc="left", fontsize=10.5)
    lines1, labels1 = ax3.get_legend_handles_labels()
    lines2, labels2 = ax3_r.get_legend_handles_labels()
    ax3.legend(lines1 + lines2, labels1 + labels2, loc="lower left", fontsize=7.4)

    fig.suptitle(
        "Electrical Diagnostics: Current Proportionality, -6.7 V Load Sag & Baseload Inductive Drag",
        fontsize=14, fontweight="bold", color=PALETTE["navy"], y=1.02
    )
    saved.append(_save_fig(fig, output_dir, "08_electrical_relationships_and_voltage_sag.png"))

    return saved


def build_dashboard_payload(df_raw: pd.DataFrame, df: pd.DataFrame, summaries: dict[str, Any]) -> dict[str, Any]:
    """Build compact pre-aggregated multi-dimensional JSON payload for the interactive dashboard."""
    monthly = summaries["monthly"]
    daily = summaries["daily"]
    outages = summaries["outages"]

    # 1. Pre-computed exact 1-minute KPI slices for every (Year, Season, DayType) filter combination
    years = ["All", "2006", "2007", "2008", "2009", "2010"]
    seasons = ["All", "Winter", "Spring", "Summer", "Autumn"]
    day_types = ["All", "Weekday", "Weekend"]

    slices: dict[str, Any] = {}
    for yr in years:
        m_yr_raw = pd.Series(True, index=df_raw.index) if yr == "All" else (df_raw.index.year == int(yr))
        m_yr_val = pd.Series(True, index=df.index) if yr == "All" else (df["Year"] == int(yr))
        for se in seasons:
            m_se_raw = pd.Series(True, index=df_raw.index) if se == "All" else (df_raw.index.month.map(SEASON_MAP) == se)
            m_se_val = pd.Series(True, index=df.index) if se == "All" else (df["Season"] == se)
            for dt in day_types:
                if dt == "All":
                    m_dt_raw = pd.Series(True, index=df_raw.index)
                    m_dt_val = pd.Series(True, index=df.index)
                elif dt == "Weekday":
                    m_dt_raw = df_raw.index.dayofweek < 5
                    m_dt_val = ~df["IsWeekend"]
                else:
                    m_dt_raw = df_raw.index.dayofweek >= 5
                    m_dt_val = df["IsWeekend"]

                sub_val = df[m_yr_val & m_se_val & m_dt_val]
                if len(sub_val) == 0:
                    continue
                raw_cnt = int((m_yr_raw & m_se_raw & m_dt_raw).sum())
                val_cnt = int(len(sub_val))

                tot_wh = float(sub_val["Total_Wh"].sum())
                sm1_wh = float(sub_val["Sub_metering_1"].sum())
                sm2_wh = float(sub_val["Sub_metering_2"].sum())
                sm3_wh = float(sub_val["Sub_metering_3"].sum())
                unm_wh = float(sub_val["Unmetered_Wh"].sum())

                mean_kw = float(sub_val["Global_active_power"].mean())
                max_kw = float(sub_val["Global_active_power"].max())

                # Hourly profile (for total + weekday/weekend comparison within Year+Season)
                hr_grp = sub_val.groupby("Hour").agg(
                    kw=("Global_active_power", "mean"),
                    p95=("Global_active_power", lambda s: _safe_q(s, 0.95)),
                    sm1=("Sub_metering_1", "mean"),
                    sm2=("Sub_metering_2", "mean"),
                    sm3=("Sub_metering_3", "mean"),
                    unm=("Unmetered_Wh", "mean"),
                    v=("Voltage", "mean"),
                ).reindex(range(24)).fillna(0.0)

                # Load-bin voltage sag & power factor
                vb = sub_val.groupby("Power_Bin", observed=False).agg(
                    cnt=("Voltage", "count"),
                    v=("Voltage", "mean"),
                    pf=("Power_factor", "mean"),
                ).reindex(POWER_BIN_LABELS)

                # 7x24 heatmap
                hm = (
                    sub_val.groupby(["DayOfWeek", "Hour"])["Global_active_power"]
                    .mean()
                    .unstack(1)
                    .reindex(index=range(7), columns=range(24))
                )

                slices[f"{yr}|{se}|{dt}"] = {
                    "raw_rows": raw_cnt,
                    "valid_rows": val_cnt,
                    "complete_pct": round(val_cnt / raw_cnt * 100.0, 2) if raw_cnt else 0.0,
                    "total_kwh": round(tot_wh / 1000.0, 2),
                    "sm1_kwh": round(sm1_wh / 1000.0, 2),
                    "sm2_kwh": round(sm2_wh / 1000.0, 2),
                    "sm3_kwh": round(sm3_wh / 1000.0, 2),
                    "unm_kwh": round(unm_wh / 1000.0, 2),
                    "mean_kw": round(mean_kw, 3),
                    "median_kw": round(float(sub_val["Global_active_power"].median()), 3),
                    "p95_kw": round(float(np.percentile(sub_val["Global_active_power"], 95)), 3),
                    "max_kw": round(max_kw, 3),
                    "papr": round(max_kw / mean_kw, 2) if mean_kw > 0 else 0.0,
                    "mean_v": round(float(sub_val["Voltage"].mean()), 2),
                    "mean_pf": round(float(sub_val["Power_factor"].mean()), 3),
                    "hourly": {
                        "kw": [round(float(x), 3) for x in hr_grp["kw"]],
                        "p95": [round(float(x), 3) for x in hr_grp["p95"]],
                        "sm1": [round(float(x), 2) for x in hr_grp["sm1"]],
                        "sm2": [round(float(x), 2) for x in hr_grp["sm2"]],
                        "sm3": [round(float(x), 2) for x in hr_grp["sm3"]],
                        "unm": [round(float(x), 2) for x in hr_grp["unm"]],
                        "v": [round(float(x), 2) for x in hr_grp["v"]],
                    },
                    "load_bins": {
                        "pct": [round(float(x) / val_cnt * 100.0, 2) if val_cnt else 0.0 for x in vb["cnt"].fillna(0)],
                        "v": [round(float(x), 2) if pd.notna(x) else None for x in vb["v"]],
                        "pf": [round(float(x), 3) if pd.notna(x) else None for x in vb["pf"]],
                    },
                    "heatmap": [[round(float(x), 3) if pd.notna(x) else None for x in row] for row in hm.values],
                }

    # 2. Monthly records (48 months) + per-month 24h diurnal curve for drill-down
    month_hr = df.groupby(["YearMonth", "Hour"])[["Global_active_power", "Sub_metering_1", "Sub_metering_2", "Sub_metering_3", "Unmetered_Wh"]].mean()
    monthly_list = []
    for ym, row in monthly.iterrows():
        m_hr = month_hr.loc[ym].reindex(range(24)).fillna(0.0)
        monthly_list.append({
            "ym": ym,
            "year": int(row["year"]),
            "month": int(row["month_num"]),
            "season": SEASON_MAP[int(row["month_num"])],
            "raw_rows": int(row["raw_rows"]),
            "valid_rows": int(row["valid_rows"]),
            "complete_pct": round(float(row["complete_pct"]), 2),
            "mean_kw": round(float(row["mean_kw"]), 3),
            "median_kw": round(float(row["median_kw"]), 3),
            "p95_kw": round(float(row["p95_kw"]), 3),
            "max_kw": round(float(row["max_kw"]), 3),
            "total_kwh": round(float(row["total_kwh"]), 2),
            "sm1_kwh": round(float(row["sm1_kwh"]), 2),
            "sm2_kwh": round(float(row["sm2_kwh"]), 2),
            "sm3_kwh": round(float(row["sm3_kwh"]), 2),
            "unm_kwh": round(float(row["unm_kwh"]), 2),
            "mean_v": round(float(row["mean_v"]), 2),
            "mean_pf": round(float(row["mean_pf"]), 3),
            "hr_kw": [round(float(x), 3) for x in m_hr["Global_active_power"]],
            "hr_sm1": [round(float(x), 2) for x in m_hr["Sub_metering_1"]],
            "hr_sm2": [round(float(x), 2) for x in m_hr["Sub_metering_2"]],
            "hr_sm3": [round(float(x), 2) for x in m_hr["Sub_metering_3"]],
            "hr_unm": [round(float(x), 2) for x in m_hr["Unmetered_Wh"]],
        })

    # 3. Daily records (1,442 days) for month-to-day drill-down and time series
    stl_trend = summaries["stl"].trend
    daily_list = []
    for dt_idx, row in daily.iterrows():
        dt_str = dt_idx.strftime("%Y-%m-%d")
        t_val = float(stl_trend.loc[dt_idx]) if dt_idx in stl_trend.index else None
        daily_list.append({
            "date": dt_str,
            "ym": dt_str[:7],
            "year": int(dt_idx.year),
            "month": int(dt_idx.month),
            "season": SEASON_MAP[int(dt_idx.month)],
            "is_wknd": bool(dt_idx.dayofweek >= 5),
            "complete_pct": round(float(row["complete_pct"]), 1),
            "mean_kw": round(float(row["mean_kw"]), 3) if pd.notna(row["mean_kw"]) else None,
            "total_kwh": round(float(row["total_kwh"]), 2) if pd.notna(row["total_kwh"]) else 0.0,
            "sm1_kwh": round(float(row["sm1_kwh"]), 2) if pd.notna(row["sm1_kwh"]) else 0.0,
            "sm2_kwh": round(float(row["sm2_kwh"]), 2) if pd.notna(row["sm2_kwh"]) else 0.0,
            "sm3_kwh": round(float(row["sm3_kwh"]), 2) if pd.notna(row["sm3_kwh"]) else 0.0,
            "unm_kwh": round(float(row["unm_kwh"]), 2) if pd.notna(row["unm_kwh"]) else 0.0,
            "max_kw": round(float(row["max_kw"]), 2) if pd.notna(row["max_kw"]) else None,
            "mean_v": round(float(row["mean_v"]), 2) if pd.notna(row["mean_v"]) else None,
            "stl_trend": round(t_val, 3) if t_val is not None else None,
        })

    # 4. Outages, Peak Events, and Correlation Matrix
    outage_list = [
        {
            "start": r.start.strftime("%Y-%m-%d %H:%M"),
            "end": r.end.strftime("%Y-%m-%d %H:%M"),
            "minutes": int(r.minutes),
            "hours": round(float(r.hours), 2),
        }
        for r in outages.head(15).itertuples()
    ]
    peak_list = [
        {
            "ts": r.Timestamp.strftime("%Y-%m-%d %H:%M"),
            "ym": r.Timestamp.strftime("%Y-%m"),
            "kw": round(float(r.Global_active_power_kW), 3),
            "amps": round(float(r.Global_intensity_A), 1),
            "volts": round(float(r.Voltage_V), 2),
            "sm1": round(float(r.SM1_Wh), 1),
            "sm2": round(float(r.SM2_Wh), 1),
            "sm3": round(float(r.SM3_Wh), 1),
            "unm": round(float(r.Unmetered_Wh), 1),
        }
        for r in summaries["peak_events"].itertuples()
    ]
    corr_p = summaries["corr_pearson"]
    corr_s = summaries["corr_spearman"]

    return {
        "meta": {
            "raw_rows": int(len(df_raw)),
            "valid_rows": int(len(df)),
            "missing_rows": int(len(df_raw) - len(df)),
            "outage_blocks": int(len(outages)),
            "neg_unmetered_rows": int((df["Unmetered_Wh"] < 0).sum()),
            "start": str(df_raw.index.min()),
            "end": str(df_raw.index.max()),
            "tests": summaries["tests"],
        },
        "slices": slices,
        "monthly": monthly_list,
        "daily": daily_list,
        "outages": outage_list,
        "peaks": peak_list,
        "corr": {
            "labels": ["Active Power", "Reactive Power", "Voltage", "Intensity", "SM1 Kitchen", "SM2 Laundry", "SM3 Heater", "Unmetered", "Power Factor"],
            "pearson": [[round(float(v), 3) for v in row] for row in corr_p.values],
            "spearman": [[round(float(v), 3) for v in row] for row in corr_s.values],
        },
        "bin_labels": POWER_BIN_LABELS,
    }


def main() -> None:
    """Execute full EDA pipeline: generate 8 static charts and export dashboard JSON."""
    root = resolve_project_root()
    df_raw, df = load_household_data(root)
    summaries = compute_eda_summaries(df_raw, df)
    charts = generate_all_charts(df_raw, df, summaries, root / "visualizations")
    payload = build_dashboard_payload(df_raw, df, summaries)
    payload_path = root / "reports" / "eda_dashboard_data.json"
    payload_path.parent.mkdir(parents=True, exist_ok=True)
    payload_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"Generated {len(charts)} charts in {root / 'visualizations'}")
    print(f"Exported dashboard JSON ({payload_path.stat().st_size / 1024:.1f} KB) to {payload_path}")


if __name__ == "__main__":
    main()
