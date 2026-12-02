# Household Electric Power Consumption — EDA & Visual Analytics Report

**Author:** Kareem Alaa (Member 4 — Requirement 5: EDA & Visualization [15%])  
**Dataset:** Individual Household Electric Power Consumption (UCI ML Repository, ID: 235; Sceaux, France)  
**Observation Window:** December 16, 2006 – November 26, 2010 (`2,075,259` raw 1-minute records; `2,049,280` valid records = `98.75%`)  
**Interactive Deliverable:** Open [EDA_Interactive_Dashboard.html](./EDA_Interactive_Dashboard.html) in any browser for live filtering (Year, Season, Day Type, Circuit), KPI cards, and click-to-drill-down exploration.

---

## 1. Executive KPI Scorecard

| Analytical Dimension | Key Performance Indicator (KPI) | Measured Value | Analytical Note |
| :--- | :--- | :--- | :--- |
| **Coverage & Quality** | Valid 1-Min Records | **2,049,280 / 2,075,259 (98.75%)** | `25,979` simultaneous NaNs (`1.25%`) across `71` blocks |
| **Cumulative Energy** | Total Valid Active Energy | **37,283.75 kWh** | Across `1,415` full days (`>=1,400` valid min/day) |
| **Central Tendency & Skew** | Mean / Median Active Power | **1.092 kW / 0.602 kW** | Strong right-skew (`skew = 1.79`); Mean = `1.81×` Median |
| **Peak Demand & PAPR** | Max 1-Min Power / PAPR | **11.122 kW / 10.19×** | Hourly peak `6.561 kW` (`6.01×` PAPR); P95 = `3.264 kW` |
| **Circuit Attribution** | SM1 / SM2 / SM3 / Unmetered | **6.2% / 7.1% / 35.5% / 51.2%** | SM3 Water Heater/AC grew `31.1%` (2007) → `41.0%` (2010) |
| **Seasonality** | Winter vs. Summer Mean | **1.418 kW vs. 0.727 kW** | Winter ~`1.95×` Summer (Kruskal-Wallis `H = 531.76`, `p < 1e-100`) |
| **Calendar Routine** | Weekend vs. Weekday Mean | **1.235 kW vs. 1.035 kW** | Full-day Mann-Whitney U = `150,626`, `p = 5.16e-14` |
| **Power Quality** | Mains Voltage & Sag | **240.84 V (SD 3.24 V)** | `-6.69 V` sag from baseload (`241.88 V`) to `>5 kW` (`235.19 V`) |

---

## 2. Data Issues, Outages & Coverage Biases

![Data Completeness & Outages](../visualizations/01_data_completeness_and_outages.png)

- **Simultaneous Sensor Outages:** All `25,979` missing rows (`1.25%`) affect all 7 electrical columns simultaneously across `71` contiguous blocks. Nine outages last `>= 60` minutes, led by `2010-08-17` (`7,226` min / `5.02` days) and `2010-09-25` (`5,237` min / `3.64` days).
- **Partial Boundary Years (Misleading-Scale Trap):** `2006` contains only `16` winter days (`Dec 16–31`, `mean = 1.901 kW`), and `2010` ends on `Nov 26` with heavy Aug–Sep outages (`96.29%` complete). Annual comparisons must use daily/hourly rates rather than raw yearly kWh totals.
- **Minor Energy-Balance Residuals:** Only `1,050` valid minutes (`0.051%`, min `-2.40 Wh/min`, `33` rows `< -1.0 Wh`) yield slightly negative `Unmetered_Wh`, reflecting meter rounding/synchronization offsets rather than systemic faults.
- **Fixed-Clock Timestamp Continuity:** Every calendar day during France's spring/fall DST transitions (`2007–2008`) retains exactly `1,440` rows (`60` in hour `02`), confirming standard non-DST clock logging.

---

## 3. Distributions, Zero-Inflation & Outlier Behavior

![Distributions and Outliers](../visualizations/02_distributions_and_outliers.png)

- **Bimodal & Right-Skewed Load:** `Global_active_power` peaks near `0.25–0.40 kW` (standby/refrigeration baseload: `46.75%` of all minutes are `< 0.5 kW`), rises again around `1.3–1.6 kW` (thermostat/appliance operation), and extends to `11.122 kW` (`4.63%` exceed the `3.358 kW` IQR upper fence).
- **Zero-Inflated Sub-Meters:** `Sub_metering_1` (Kitchen) is `0` in `91.75%` of minutes (`8.25%` active bursts up to `88 Wh/min`); `Sub_metering_2` (Laundry/Fridge) is `0` in `70.11%`; `Sub_metering_3` (Water Heater/AC) is `0` in `41.58%` and shows a crisp `17–19 Wh/min` active plateau.
- **Power Factor Regime Shift:** At baseload (`<0.5 kW`), mean Power Factor drops to `0.935` due to continuous inductive motor draw (e.g., refrigerator compressor), rising to `0.994–0.999` under heavy resistive loads (`>= 1 kW`).

---

## 4. Long-Term Trends, Seasonality & Unusual Observations (Q1)

![Long-Term Trend and STL Anomalies](../visualizations/03_long_term_trend_and_stl_anomalies.png)

![Seasonality and Calendar Patterns](../visualizations/04_seasonality_and_calendar_patterns.png)

- **Stable Structural Trend:** Robust STL decomposition (`period = 365`) shows the underlying baseline slowly drifting from `1.129 kW` (late 2007) to `1.068 kW` (late 2009), demonstrating that seasonal swings—not long-term drift—dominate variability.
- **Strong Winter Peak vs. Summer Trough:** Winter (`1.418 kW` mean) nearly doubles Summer (`0.727 kW` mean; Kruskal-Wallis `H = 531.76`, `p = 6.24e-115`).
- **Unusual Observations:**
  - **August 2008 Vacation Spell:** `25` out of `31` days recorded full-day averages `< 0.30 kW` (`4.17–4.30 kWh/day` on Aug 23–27), cutting August 2008 energy to `205.7 kWh` vs. `568.3 kWh` (Aug 2007) and `484.6 kWh` (Aug 2009).
  - **Extreme Positive & Holiday Anomalies:** Highest full day occurred on `2006-12-23` (`79.56 kWh` / `3.31 kW` mean), whereas `2008-12-25` (`0.737 kW`) and `2008-12-29` (`0.386 kW`, STL residual `-1.212 kW`) reflect holiday absence.

---

## 5. Intraday Routines & Weekday vs. Weekend Patterns (Q1)

![Diurnal Weekday vs Weekend and Heatmap](../visualizations/05_diurnal_weekday_weekend_heatmap.png)

- **Bimodal Daily Load Shape:** Load troughs overnight (`0.444 kW` at `04:00`), surges at `07:00–08:00` (`1.502 kW`), stabilizes midday (`1.00–1.25 kW`), and reaches its primary evening peak at `20:00–21:00` (`1.899–1.878 kW`).
- **Weekday vs. Weekend Divergence:** Weekday mornings spike `78%` higher at `07:00` (`1.715` vs. `0.961 kW`), while weekends consume **+62% to +68% more power** between `14:00` and `17:00` (`1.522` vs. `0.910 kW` at `14:00`).

---

## 6. Peak Demand Profiling & Sub-Meter Energy Attribution (Q2 & Q3)

![Peak Demand and PAPR Analysis](../visualizations/06_peak_demand_and_papr_analysis.png)

![Sub-Meter Energy Attribution](../visualizations/07_submeter_energy_attribution.png)

- **Peak-to-Average Ratio:** Extreme peaks reach `11.122 kW` (`2009-02-22 17:09`, `PAPR = 10.19×`) and `6.561 kW` hourly (`2008-11-23 18:00`, `PAPR = 6.01×`). Top peaks occur when Kitchen (`SM1`), Laundry (`SM2`), Water Heater (`SM3`), and Unmetered circuits overlap.
- **Circuit Attribution:** Across `37,283.75 kWh`, **Unmetered Residual (`51.20%`)** and **SM3 Water Heater/AC (`35.50%`)** account for `86.7%` of electricity, followed by **SM2 (`7.14%`)** and **SM1 (`6.17%`)**. Notably, SM3's annual share climbed steadily from `31.13%` (2007) to `40.97%` (2010) as unmetered draw declined (`9.95 -> 8.35 Wh/min`).

---

## 7. Electrical Relationships & Voltage Diagnostics (Q4)

![Electrical Relationships and Voltage Sag](../visualizations/08_electrical_relationships_and_voltage_sag.png)

- **Near-Deterministic Power–Current Scaling:** `Global_active_power` and `Global_intensity` correlate at Pearson `r = 0.9989` (`slope ≈ 0.238 kW/A`).
- **Measurable Mains Voltage Sag:** `Voltage` correlates negatively with `Global_intensity` (`r = -0.4114`) and `Global_active_power` (`r = -0.3998`), falling by **6.69 V** from baseload (`241.88 V` at `0–0.5 kW`) to peak demand (`235.19 V` at `>5 kW`).
- **Inductive vs. Resistive Appliance Signatures:** Rank-based Spearman correlation exposes a `ρ = 0.4328` link between `Sub_metering_2` (inductive laundry/refrigeration motors) and `Global_reactive_power` (vs. Pearson `r = 0.1392` attenuated by zero-inflation), whereas resistive `Sub_metering_3` water heating aligns positively with `Power_factor` (`r = 0.3857`).
