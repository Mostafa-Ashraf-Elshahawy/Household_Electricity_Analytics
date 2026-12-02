"""Generate a self-contained, offline-capable interactive HTML EDA dashboard.

Reads ``reports/eda_dashboard_data.json`` produced by ``src/eda_pipeline.py``
and embeds Plotly.js offline so evaluators and teammates can open
``reports/EDA_Interactive_Dashboard.html`` directly in any browser without a server.
"""

from __future__ import annotations

import json
from pathlib import Path

import plotly.offline as po


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Household Electric Power Consumption — Interactive EDA Dashboard</title>
  <style>
    :root {
      --navy: #1B365D;
      --blue: #2B5B84;
      --cobalt: #0072B2;
      --teal: #009E73;
      --amber: #E69F00;
      --vermilion: #D55E00;
      --purple: #CC79A7;
      --slate: #6C757D;
      --bg: #F4F7FA;
      --card: #FFFFFF;
      --border: #DCE3EC;
      --text: #1E293B;
      --muted: #64748B;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      background: linear-gradient(135deg, #1B365D 0%, #2B5B84 100%);
      color: #FFFFFF;
      padding: 20px 28px;
      border-bottom: 4px solid var(--amber);
    }
    .header-inner {
      max-width: 1440px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .header-title h1 {
      margin: 0;
      font-size: 1.45rem;
      font-weight: 700;
      letter-spacing: -0.01em;
    }
    .header-title p {
      margin: 4px 0 0;
      font-size: 0.88rem;
      color: #DCE7F5;
    }
    .header-badges {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    .badge {
      background: rgba(255,255,255,0.15);
      border: 1px solid rgba(255,255,255,0.28);
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
    }
    .btn-reset {
      background: var(--amber);
      color: #111827;
      border: none;
      padding: 7px 14px;
      border-radius: 6px;
      font-weight: 700;
      font-size: 0.82rem;
      cursor: pointer;
    }
    .btn-reset:hover { filter: brightness(1.06); }

    .container {
      max-width: 1440px;
      margin: 0 auto;
      padding: 18px 24px 40px;
    }

    /* Sticky Filter Bar */
    .filter-bar {
      position: sticky;
      top: 0;
      z-index: 40;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 16px;
      margin-bottom: 16px;
      box-shadow: 0 4px 12px rgba(27,54,93,0.06);
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
      gap: 12px;
      align-items: end;
    }
    .filter-group label {
      display: block;
      font-size: 0.72rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .filter-group select {
      width: 100%;
      padding: 7px 10px;
      border: 1px solid #CBD5E1;
      border-radius: 6px;
      font-size: 0.86rem;
      background: #FFFFFF;
      color: var(--text);
      font-weight: 500;
    }
    .filter-toggle {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 7px 10px;
      background: var(--bg);
      border-radius: 6px;
      border: 1px solid var(--border);
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
    }

    .alert-banner {
      display: none;
      background: #FEF3C7;
      border-left: 4px solid var(--amber);
      color: #78350F;
      padding: 10px 14px;
      border-radius: 6px;
      margin-bottom: 14px;
      font-size: 0.86rem;
      font-weight: 500;
    }

    /* KPI Strip */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .kpi-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-top: 3px solid var(--navy);
      border-radius: 9px;
      padding: 13px 15px;
      box-shadow: 0 2px 6px rgba(27,54,93,0.04);
    }
    .kpi-card.accent-cobalt { border-top-color: var(--cobalt); }
    .kpi-card.accent-teal { border-top-color: var(--teal); }
    .kpi-card.accent-amber { border-top-color: var(--amber); }
    .kpi-card.accent-vermilion { border-top-color: var(--vermilion); }
    .kpi-card.accent-purple { border-top-color: var(--purple); }
    .kpi-label {
      font-size: 0.74rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }
    .kpi-value {
      font-size: 1.48rem;
      font-weight: 800;
      color: var(--navy);
      margin: 4px 0 2px;
    }
    .kpi-sub {
      font-size: 0.78rem;
      color: var(--muted);
    }

    /* Navigation Tabs */
    .tabs {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 14px;
      border-bottom: 2px solid var(--border);
      padding-bottom: 8px;
    }
    .tab-btn {
      background: #FFFFFF;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 9px 16px;
      border-radius: 7px;
      font-size: 0.87rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .tab-btn.active {
      background: var(--navy);
      color: #FFFFFF;
      border-color: var(--navy);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    /* Cards & Grid */
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(490px, 1fr));
      gap: 16px;
      margin-bottom: 16px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 18px;
      margin-bottom: 16px;
      box-shadow: 0 2px 8px rgba(27,54,93,0.04);
    }
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }
    .card-title {
      font-size: 1.02rem;
      font-weight: 700;
      color: var(--navy);
      margin: 0;
    }
    .card-subtitle {
      font-size: 0.81rem;
      color: var(--muted);
      margin: 2px 0 0;
    }
    .takeaway {
      background: var(--bg);
      border-left: 3px solid var(--cobalt);
      padding: 8px 12px;
      border-radius: 4px;
      font-size: 0.83rem;
      color: var(--text);
      margin-top: 8px;
    }
    .drill-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      background: #EEF4FB;
      border: 1px solid #C7DAEE;
      padding: 10px 14px;
      border-radius: 8px;
      margin-bottom: 12px;
    }
    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .chip {
      background: #FFFFFF;
      border: 1px solid #93C5FD;
      color: var(--navy);
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.77rem;
      font-weight: 600;
      cursor: pointer;
    }
    .chip:hover, .chip.active {
      background: var(--cobalt);
      color: #FFFFFF;
      border-color: var(--cobalt);
    }
    .plot-box { width: 100%; height: 370px; }
    .plot-box-tall { width: 100%; height: 420px; }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.82rem;
    }
    th, td {
      padding: 8px 10px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    th {
      background: var(--navy);
      color: #FFFFFF;
      font-weight: 600;
      font-size: 0.77rem;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    tr:nth-child(even) td { background: #F8FAFC; }
    tr.clickable-row { cursor: pointer; }
    tr.clickable-row:hover td { background: #E0F2FE; }
    .pill {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 700;
    }
    .pill-warn { background: #FEE2E2; color: #991B1B; }
    .pill-ok { background: #DCFCE7; color: #166534; }
    footer {
      text-align: center;
      color: var(--muted);
      font-size: 0.79rem;
      margin-top: 24px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
    }
  </style>
</head>
<body>
<header>
  <div class="header-inner">
    <div class="header-title">
      <h1>Household Electric Power Consumption — Interactive EDA Dashboard</h1>
      <p>UCI ML Repository (ID: 235) &middot; Sceaux, France &middot; Dec 2006 – Nov 2010 &middot; 2,075,259 1-Min Records (98.75% Valid)</p>
    </div>
    <div class="header-badges">
      <span class="badge">Req 5: EDA &amp; Visualization (15%)</span>
      <span class="badge">Kareem Alaa</span>
      <button class="btn-reset" onclick="resetFilters()">Reset All Filters</button>
    </div>
  </div>
</header>

<div class="container">
  <!-- Filter Bar -->
  <div class="filter-bar">
    <div class="filter-group">
      <label for="fYear">Year</label>
      <select id="fYear" onchange="onFilterChange()">
        <option value="All">All Years (2006–2010)</option>
        <option value="2007">2007 (Full Year)</option>
        <option value="2008">2008 (Full Year)</option>
        <option value="2009">2009 (Full Year)</option>
        <option value="2010">2010 (Through Nov 26)</option>
        <option value="2006">2006 (Dec 16–31 Only)</option>
      </select>
    </div>
    <div class="filter-group">
      <label for="fSeason">Season</label>
      <select id="fSeason" onchange="onFilterChange()">
        <option value="All">All Seasons</option>
        <option value="Winter">Winter (Dec–Feb)</option>
        <option value="Spring">Spring (Mar–May)</option>
        <option value="Summer">Summer (Jun–Aug)</option>
        <option value="Autumn">Autumn (Sep–Nov)</option>
      </select>
    </div>
    <div class="filter-group">
      <label for="fDayType">Day Type</label>
      <select id="fDayType" onchange="onFilterChange()">
        <option value="All">All Days (Mon–Sun)</option>
        <option value="Weekday">Weekdays (Mon–Fri)</option>
        <option value="Weekend">Weekends (Sat–Sun)</option>
      </select>
    </div>
    <div class="filter-group">
      <label for="fCircuit">Circuit / Metric Focus</label>
      <select id="fCircuit" onchange="onFilterChange()">
        <option value="total">Total Active Power (kW)</option>
        <option value="sm3">SM3: Water Heater &amp; AC</option>
        <option value="sm1">SM1: Kitchen</option>
        <option value="sm2">SM2: Laundry &amp; Fridge</option>
        <option value="unm">Unmetered Residual</option>
      </select>
    </div>
    <label class="filter-toggle">
      <input type="checkbox" id="fAnnotate" checked onchange="onFilterChange()" />
      Highlight Anomalies &amp; Outages
    </label>
  </div>

  <div id="alertBanner" class="alert-banner"></div>

  <!-- KPI Cards -->
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Total Active Energy</div>
      <div class="kpi-value" id="kpiKwh">—</div>
      <div class="kpi-sub" id="kpiKwhSub">—</div>
    </div>
    <div class="kpi-card accent-cobalt">
      <div class="kpi-label">Mean / Median Power</div>
      <div class="kpi-value" id="kpiMeanMed">—</div>
      <div class="kpi-sub" id="kpiSkewSub">—</div>
    </div>
    <div class="kpi-card accent-vermilion">
      <div class="kpi-label">Peak Demand &amp; PAPR</div>
      <div class="kpi-value" id="kpiPeak">—</div>
      <div class="kpi-sub" id="kpiPaprSub">—</div>
    </div>
    <div class="kpi-card accent-teal">
      <div class="kpi-label">Dominant Circuit Share</div>
      <div class="kpi-value" id="kpiCircuit">—</div>
      <div class="kpi-sub" id="kpiCircuitSub">—</div>
    </div>
    <div class="kpi-card accent-amber">
      <div class="kpi-label">Mains Voltage &amp; PF</div>
      <div class="kpi-value" id="kpiVolt">—</div>
      <div class="kpi-sub" id="kpiPfSub">—</div>
    </div>
    <div class="kpi-card accent-purple">
      <div class="kpi-label">Data Completeness</div>
      <div class="kpi-value" id="kpiComp">—</div>
      <div class="kpi-sub" id="kpiCompSub">—</div>
    </div>
  </div>

  <!-- Tabs -->
  <div class="tabs">
    <button class="tab-btn active" onclick="switchTab('trends', this)">1. Trends, Seasonality &amp; Month Drill-Down</button>
    <button class="tab-btn" onclick="switchTab('diurnal', this)">2. Intraday Curves &amp; 7&times;24 Heatmap</button>
    <button class="tab-btn" onclick="switchTab('circuits', this)">3. Circuit Attribution &amp; Peak Anatomy</button>
    <button class="tab-btn" onclick="switchTab('electrical', this)">4. Electrical Diagnostics &amp; Data Quality</button>
  </div>

  <!-- TAB 1: Trends & Month Drill-Down -->
  <div id="tab-trends" class="tab-panel active">
    <div class="card">
      <div class="card-header">
        <div>
          <h2 class="card-title">Monthly Power Trajectory &amp; Completeness (Click Any Month to Drill Down)</h2>
          <p class="card-subtitle">Bars reflect monthly mean power (kW) or selected circuit rate (Wh/min). Red bars mark months with &gt;2% outage missingness.</p>
        </div>
      </div>
      <div id="chartMonthly" class="plot-box"></div>
      <div class="takeaway">
        <strong>Key Takeaway:</strong> Consumption exhibits strong winter seasonality (Winter mean 1.42 kW vs. Summer 0.73 kW). Comparing 2006 (16 December days only, 1.90 kW) or 2010 (ends Nov 26 with Aug/Sep outages) on raw totals without normalization creates misleading year-over-year comparisons.
      </div>
    </div>

    <!-- Drill-down Section -->
    <div class="drill-bar">
      <div>
        <strong>Interactive Drill-Down:</strong>
        <span id="drillBreadcrumb" style="color:var(--navy); font-weight:700;">2008-08 (Summer Vacation Anomaly)</span>
      </div>
      <div class="chip-row">
        <span style="font-size:0.77rem; color:var(--muted); font-weight:600;">Quick Jump:</span>
        <button class="chip" onclick="selectMonth('2006-12')">2006-12 (Christmas Peak)</button>
        <button class="chip active" onclick="selectMonth('2008-08')">2008-08 (Vacation Trough)</button>
        <button class="chip" onclick="selectMonth('2009-02')">2009-02 (11.12 kW Record)</button>
        <button class="chip" onclick="selectMonth('2010-08')">2010-08 (5-Day Outage)</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title" id="drillDailyTitle">Daily Energy Breakdown Within Selected Month</h3>
            <p class="card-subtitle">Daily kWh stacked by SM1, SM2, SM3, and Unmetered circuits (days with gaps shown with lower bar height).</p>
          </div>
        </div>
        <div id="chartDrillDaily" class="plot-box"></div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title" id="drillHourlyTitle">24-Hour Load Profile: Selected Month vs. 4-Year Baseline</h3>
            <p class="card-subtitle">Reveals how morning heating and evening cooking/lighting diverge during the drilled-down month.</p>
          </div>
        </div>
        <div id="chartDrillHourly" class="plot-box"></div>
      </div>
    </div>
  </div>

  <!-- TAB 2: Diurnal & Heatmap -->
  <div id="tab-diurnal" class="tab-panel">
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">24-Hour Diurnal Load Curve: Weekday vs. Weekend</h2>
            <p class="card-subtitle">Filtered by active Year &amp; Season; compares mean hourly demand and 95th percentile envelope.</p>
          </div>
        </div>
        <div id="chartDiurnal" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> Weekdays spike sharply at 07:00 (1.72 vs. 0.96 kW on weekends), while weekends run +62% to +68% higher between 14:00 and 17:00 (Mann-Whitney U test on daily averages: p = 5.2 &times; 10<sup>-14</sup>).
        </div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Day-of-Week &times; Hour Heatmap (Mean Active Power kW)</h2>
            <p class="card-subtitle">Updates dynamically with Year &amp; Season filters. Hover any cell for exact hourly demand.</p>
          </div>
        </div>
        <div id="chartHeatmap" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> Consistent overnight baseload floor (~0.44 kW at 03:00–05:00), evening peak across all days at 19:00–21:00 (~1.8–2.1 kW), and elevated Saturday/Sunday daytime occupancy.
        </div>
      </div>
    </div>
  </div>

  <!-- TAB 3: Circuits & Peaks -->
  <div id="tab-circuits" class="tab-panel">
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Circuit Attribution &amp; 24-Hour Energy Mix (Wh/min)</h2>
            <p class="card-subtitle">Stacked hourly contribution of SM1 (Kitchen), SM2 (Laundry), SM3 (Water Heater/AC), and Unmetered load.</p>
          </div>
        </div>
        <div id="chartCircuitHourly" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> SM3 water-heater/AC load surges at 07:00–10:00 (10.7–12.7 Wh/min), whereas evening peaks (19:00–21:00) are dominated by Unmetered lighting/living loads (17.4–19.1 Wh/min) and SM1 dinner cooking (2.6–2.8 Wh/min).
        </div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Top 15 Distinct Peak Demand Episodes (&gt; 9.3 kW)</h2>
            <p class="card-subtitle">Stacked Wh/min composition at peak minute; click a bar or row to inspect that month's daily profile.</p>
          </div>
        </div>
        <div id="chartPeaks" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> Extreme 1-minute spikes (up to 11.12 kW on 2009-02-22 17:09, PAPR = 10.19&times;) occur when Kitchen (SM1), Laundry (SM2), Water Heater (SM3), and Unmetered appliances run simultaneously.
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Top Peak Events Explorer (Click Any Row to Drill Into That Month)</h3>
        </div>
      </div>
      <div style="overflow-x:auto;">
        <table id="peaksTable">
          <thead>
            <tr>
              <th>#</th><th>Timestamp</th><th>Active Power (kW)</th><th>Current (A)</th><th>Voltage (V)</th>
              <th>SM1 Kitchen (Wh)</th><th>SM2 Laundry (Wh)</th><th>SM3 Heater (Wh)</th><th>Unmetered (Wh)</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- TAB 4: Electrical & Data Quality -->
  <div id="tab-electrical" class="tab-panel">
    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Voltage Sag &amp; Power Factor Across Load Brackets</h2>
            <p class="card-subtitle">Note zoomed voltage scale [231–246 V] explicitly shows mains sag under heavy household current draw.</p>
          </div>
        </div>
        <div id="chartVoltageSag" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> Mean mains voltage drops by 6.69 V from baseload (0–0.5 kW: 241.88 V) to extreme peaks (&gt;5 kW: 235.19 V; r = -0.400). Meanwhile Power Factor rises from 0.935 (inductive fridge/standby motors) to 0.999 (resistive heating).
        </div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Variable Correlation Matrix</h2>
            <p class="card-subtitle">Toggle between linear Pearson (r) and rank-based Spearman (&rho;) for zero-inflated sub-meters.</p>
          </div>
          <select id="corrMethod" onchange="renderElectrical()" style="padding:5px 9px; border:1px solid #CBD5E1; border-radius:6px; font-size:0.82rem;">
            <option value="pearson">Pearson r (Linear)</option>
            <option value="spearman">Spearman &rho; (Rank / Non-linear)</option>
          </select>
        </div>
        <div id="chartCorr" class="plot-box-tall"></div>
        <div class="takeaway">
          <strong>Key Takeaway:</strong> Active Power &amp; Current correlate at r = 0.999. Switching to Spearman exposes the inductive motor relationship between SM2 (Laundry/Fridge) and Reactive Power (&rho; = 0.433 vs. Pearson r = 0.139).
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Contiguous Sensor Outages Audit (Top 15 of 71 Missing Blocks; Total 25,979 Minutes / 1.25%)</h3>
          <p class="card-subtitle">All 7 electrical columns drop out simultaneously during every gap. Plus 1,050 rows (0.051%) show minor negative Unmetered_Wh residuals (min -2.40 Wh) from meter rounding/sync offsets.</p>
        </div>
      </div>
      <div style="overflow-x:auto;">
        <table id="outagesTable">
          <thead>
            <tr><th>Rank</th><th>Outage Start</th><th>Outage End</th><th>Missing Minutes</th><th>Duration (Hours)</th><th>Severity</th></tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>

  <footer>
    Household Electric Power Consumption Analysis &middot; Member 4 Deliverable (Req 5: EDA &amp; Visualization) &middot; Generated reproducibly via <code>src/eda_pipeline.py</code> &amp; <code>src/build_dashboard.py</code>
  </footer>
</div>

<script>
__PLOTLY_JS__
</script>
<script>
const DATA = __DASHBOARD_JSON__;
const COLORS = {
  navy: '#1B365D', blue: '#2B5B84', cobalt: '#0072B2',
  teal: '#009E73', amber: '#E69F00', vermilion: '#D55E00',
  purple: '#CC79A7', slate: '#6C757D'
};
const DAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
const HOURS = Array.from({length: 24}, (_, i) => String(i).padStart(2,'0') + ':00');

let selectedMonth = '2008-08';

function getFilters() {
  return {
    year: document.getElementById('fYear').value,
    season: document.getElementById('fSeason').value,
    dayType: document.getElementById('fDayType').value,
    circuit: document.getElementById('fCircuit').value,
    annotate: document.getElementById('fAnnotate').checked
  };
}

function getSlice(year, season, dayType) {
  return DATA.slices[`${year}|${season}|${dayType}`] || null;
}

function resetFilters() {
  document.getElementById('fYear').value = 'All';
  document.getElementById('fSeason').value = 'All';
  document.getElementById('fDayType').value = 'All';
  document.getElementById('fCircuit').value = 'total';
  document.getElementById('fAnnotate').checked = true;
  selectMonth('2008-08');
  onFilterChange();
}

function switchTab(tabId, btn) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + tabId).classList.add('active');
  btn.classList.add('active');
  setTimeout(() => {
    window.dispatchEvent(new Event('resize'));
  }, 40);
}

function selectMonth(ym) {
  selectedMonth = ym;
  document.querySelectorAll('.chip').forEach(c => {
    c.classList.toggle('active', c.textContent.startsWith(ym));
  });
  renderDrillDown();
}

function updateAlerts(f, slice) {
  const banner = document.getElementById('alertBanner');
  const notes = [];
  if (!slice) {
    notes.push(`No valid observations exist for Year=${f.year} + Season=${f.season} + DayType=${f.dayType}. (Note: 2006 covers Dec 16–31 in Winter only; 2010 ends Nov 26.)`);
  } else {
    if (f.year === '2006' || (f.year === 'All' && f.season === 'All')) {
      notes.push('Coverage Note: 2006 contains only 16 winter days (Dec 16–31, mean 1.90 kW) and 2010 ends Nov 26 — always compare daily/hourly rates alongside total kWh.');
    }
    if (slice.complete_pct < 98) {
      notes.push(`Completeness Alert: The active filter slice has ${slice.complete_pct}% valid rows (${(slice.raw_rows - slice.valid_rows).toLocaleString()} missing minutes due to logger outages).`);
    }
  }
  if (notes.length) {
    banner.style.display = 'block';
    banner.innerHTML = '<strong>Analytical Context:</strong> ' + notes.join(' &nbsp;|&nbsp; ');
  } else {
    banner.style.display = 'none';
  }
}

function updateKPIs(f, slice) {
  if (!slice) {
    ['kpiKwh','kpiMeanMed','kpiPeak','kpiCircuit','kpiVolt','kpiComp'].forEach(id => {
      document.getElementById(id).textContent = 'N/A';
    });
    ['kpiKwhSub','kpiSkewSub','kpiPaprSub','kpiCircuitSub','kpiPfSub','kpiCompSub'].forEach(id => {
      document.getElementById(id).textContent = 'Empty filter combination';
    });
    return;
  }
  document.getElementById('kpiKwh').textContent = slice.total_kwh.toLocaleString(undefined, {maximumFractionDigits: 0}) + ' kWh';
  document.getElementById('kpiKwhSub').textContent = `Valid span: ${slice.valid_rows.toLocaleString()} mins (${(slice.valid_rows/1440).toFixed(1)} eq. days)`;

  const ratio = slice.median_kw > 0 ? (slice.mean_kw / slice.median_kw).toFixed(2) : '—';
  document.getElementById('kpiMeanMed').textContent = `${slice.mean_kw.toFixed(2)} / ${slice.median_kw.toFixed(2)} kW`;
  document.getElementById('kpiSkewSub').textContent = `Mean is ${ratio}× median · P95: ${slice.p95_kw.toFixed(2)} kW`;

  document.getElementById('kpiPeak').textContent = `${slice.max_kw.toFixed(2)} kW`;
  document.getElementById('kpiPaprSub').textContent = `1-Min PAPR: ${slice.papr.toFixed(2)}× (Peak / Mean)`;

  const sm3Pct = (slice.sm3_kwh / slice.total_kwh * 100).toFixed(1);
  const unmPct = (slice.unm_kwh / slice.total_kwh * 100).toFixed(1);
  const sm1Pct = (slice.sm1_kwh / slice.total_kwh * 100).toFixed(1);
  const sm2Pct = (slice.sm2_kwh / slice.total_kwh * 100).toFixed(1);
  document.getElementById('kpiCircuit').textContent = `SM3 ${sm3Pct}% · Unm ${unmPct}%`;
  document.getElementById('kpiCircuitSub').textContent = `SM1 Kitchen: ${sm1Pct}% · SM2 Laundry: ${sm2Pct}%`;

  document.getElementById('kpiVolt').textContent = `${slice.mean_v.toFixed(1)} V`;
  document.getElementById('kpiPfSub').textContent = `Mean Power Factor: ${slice.mean_pf.toFixed(3)}`;

  document.getElementById('kpiComp').textContent = `${slice.complete_pct.toFixed(2)}%`;
  const miss = slice.raw_rows - slice.valid_rows;
  document.getElementById('kpiCompSub').textContent = `${miss.toLocaleString()} missing mins out of ${slice.raw_rows.toLocaleString()}`;
}

function getCircuitValMonth(m, circuit) {
  if (circuit === 'total') return m.mean_kw;
  const hrs = m.valid_rows / 60.0;
  if (circuit === 'sm1') return +(m.sm1_kwh * 1000 / m.valid_rows).toFixed(2);
  if (circuit === 'sm2') return +(m.sm2_kwh * 1000 / m.valid_rows).toFixed(2);
  if (circuit === 'sm3') return +(m.sm3_kwh * 1000 / m.valid_rows).toFixed(2);
  return +(m.unm_kwh * 1000 / m.valid_rows).toFixed(2);
}

function renderMonthly(f) {
  const filtered = DATA.monthly.filter(m =>
    (f.year === 'All' || String(m.year) === f.year) &&
    (f.season === 'All' || m.season === f.season)
  );
  const yLabel = f.circuit === 'total' ? 'Monthly Mean Power (kW)' : 'Mean Circuit Rate (Wh/min)';
  const yVals = filtered.map(m => getCircuitValMonth(m, f.circuit));
  const colors = filtered.map(m => {
    if (m.ym === selectedMonth) return COLORS.amber;
    if (f.annotate && m.complete_pct < 98) return COLORS.vermilion;
    return COLORS.navy;
  });
  const traceBar = {
    x: filtered.map(m => m.ym),
    y: yVals,
    type: 'bar',
    marker: { color: colors },
    customdata: filtered.map(m => [m.total_kwh, m.complete_pct, m.max_kw, m.season]),
    hovertemplate: '<b>%{x}</b> (%{customdata[3]})<br>Value: %{y:.2f}<br>Total: %{customdata[0]:,.0f} kWh<br>Peak: %{customdata[2]:.2f} kW<br>Completeness: %{customdata[1]:.1f}%<extra></extra>'
  };
  const shapes = [];
  const annotations = [];
  if (f.annotate && f.circuit === 'total') {
    const aug08 = filtered.find(m => m.ym === '2008-08');
    if (aug08) {
      annotations.push({
        x: '2008-08', y: aug08.mean_kw + 0.18, text: 'Aug 08 Vacation (0.28 kW)',
        showarrow: true, arrowhead: 2, ax: 0, ay: -28, font: {color: COLORS.vermilion, size: 11}
      });
    }
  }
  Plotly.newPlot('chartMonthly', [traceBar], {
    margin: {t: 18, r: 20, b: 55, l: 55},
    yaxis: { title: yLabel, rangemode: 'tozero', gridcolor: '#E2E8F0' },
    xaxis: { tickangle: -35, type: 'category' },
    plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF',
    annotations
  }, {responsive: true, displayModeBar: false});

  const el = document.getElementById('chartMonthly');
  el.on('plotly_click', function(ev) {
    if (ev && ev.points && ev.points.length) {
      selectMonth(ev.points[0].x);
    }
  });
}

function renderDrillDown() {
  const mObj = DATA.monthly.find(m => m.ym === selectedMonth) || DATA.monthly[0];
  if (!mObj) return;
  document.getElementById('drillBreadcrumb').textContent = `${mObj.ym} (${mObj.season} · ${mObj.complete_pct}% complete · ${mObj.total_kwh.toLocaleString()} kWh)`;
  document.getElementById('drillDailyTitle').textContent = `Daily Energy Breakdown in ${mObj.ym}`;
  document.getElementById('drillHourlyTitle').textContent = `24-Hour Profile: ${mObj.ym} vs. 4-Year Overall Mean`;

  const days = DATA.daily.filter(d => d.ym === mObj.ym);
  const dx = days.map(d => d.date);
  const tracesDaily = [
    { x: dx, y: days.map(d => d.sm3_kwh), name: 'SM3 Heater/AC', type: 'bar', marker: {color: COLORS.cobalt} },
    { x: dx, y: days.map(d => d.sm1_kwh), name: 'SM1 Kitchen', type: 'bar', marker: {color: COLORS.amber} },
    { x: dx, y: days.map(d => d.sm2_kwh), name: 'SM2 Laundry', type: 'bar', marker: {color: COLORS.teal} },
    { x: dx, y: days.map(d => d.unm_kwh), name: 'Unmetered', type: 'bar', marker: {color: COLORS.slate} }
  ];
  Plotly.newPlot('chartDrillDaily', tracesDaily, {
    barmode: 'stack',
    margin: {t: 16, r: 16, b: 52, l: 52},
    yaxis: { title: 'Daily Energy (kWh)', rangemode: 'tozero', gridcolor: '#E2E8F0' },
    xaxis: { tickangle: -35, type: 'category' },
    legend: { orientation: 'h', y: 1.12 },
    plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
  }, {responsive: true, displayModeBar: false});

  const baseAll = getSlice('All', 'All', 'All');
  const tracesHr = [
    { x: HOURS, y: mObj.hr_kw, name: `${mObj.ym} Mean (kW)`, type: 'scatter', mode: 'lines+markers', line: {color: COLORS.vermilion, width: 3} },
    { x: HOURS, y: baseAll.hourly.kw, name: '4-Year Baseline (kW)', type: 'scatter', mode: 'lines', line: {color: COLORS.navy, width: 2, dash: 'dash'} }
  ];
  Plotly.newPlot('chartDrillHourly', tracesHr, {
    margin: {t: 16, r: 16, b: 48, l: 52},
    yaxis: { title: 'Active Power (kW)', rangemode: 'tozero', gridcolor: '#E2E8F0' },
    xaxis: { tickangle: -30 },
    legend: { orientation: 'h', y: 1.12 },
    plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
  }, {responsive: true, displayModeBar: false});
}

function renderDiurnalAndHeatmap(f) {
  const sAll = getSlice(f.year, f.season, f.dayType);
  const sWk = getSlice(f.year, f.season, 'Weekday');
  const sWe = getSlice(f.year, f.season, 'Weekend');
  if (!sAll) {
    Plotly.purge('chartDiurnal');
    Plotly.purge('chartHeatmap');
    return;
  }
  const traces = [];
  if (f.circuit === 'total') {
    if (sWk && (f.dayType === 'All' || f.dayType === 'Weekday')) {
      traces.push({ x: HOURS, y: sWk.hourly.kw, name: 'Weekdays Mean (kW)', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.cobalt, width: 2.8} });
    }
    if (sWe && (f.dayType === 'All' || f.dayType === 'Weekend')) {
      traces.push({ x: HOURS, y: sWe.hourly.kw, name: 'Weekends Mean (kW)', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.vermilion, width: 2.8} });
    }
    traces.push({ x: HOURS, y: sAll.hourly.p95, name: '95th Percentile (kW)', type: 'scatter', mode: 'lines', line: {color: COLORS.slate, width: 1.6, dash: 'dot'} });
  } else {
    const keyMap = {sm1: 'sm1', sm2: 'sm2', sm3: 'sm3', unm: 'unm'};
    const k = keyMap[f.circuit];
    if (sWk && (f.dayType === 'All' || f.dayType === 'Weekday')) {
      traces.push({ x: HOURS, y: sWk.hourly[k], name: 'Weekdays (Wh/min)', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.cobalt, width: 2.8} });
    }
    if (sWe && (f.dayType === 'All' || f.dayType === 'Weekend')) {
      traces.push({ x: HOURS, y: sWe.hourly[k], name: 'Weekends (Wh/min)', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.vermilion, width: 2.8} });
    }
  }
  Plotly.newPlot('chartDiurnal', traces, {
    margin: {t: 18, r: 16, b: 48, l: 55},
    yaxis: { title: f.circuit === 'total' ? 'Active Power (kW)' : 'Circuit Rate (Wh/min)', rangemode: 'tozero', gridcolor: '#E2E8F0' },
    xaxis: { tickangle: -30 },
    legend: { orientation: 'h', y: 1.1 },
    plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
  }, {responsive: true, displayModeBar: false});

  // Heatmap from Year+Season (keep all 7 days visible unless Weekday/Weekend filters restrict)
  const hmSlice = getSlice(f.year, f.season, f.dayType) || sAll;
  Plotly.newPlot('chartHeatmap', [{
    z: hmSlice.heatmap,
    x: HOURS,
    y: DAYS,
    type: 'heatmap',
    colorscale: 'YlGnBu',
    zmin: 0.25,
    zmax: 2.4,
    hovertemplate: '%{y} at %{x}<br>Mean Power: <b>%{z:.2f} kW</b><extra></extra>'
  }], {
    margin: {t: 18, r: 20, b: 48, l: 85},
    yaxis: { autorange: 'reversed' },
    xaxis: { tickangle: -35 }
  }, {responsive: true, displayModeBar: false});
}

function renderCircuitsAndPeaks(f, slice) {
  if (slice) {
    const h = slice.hourly;
    const traces = [
      { x: HOURS, y: h.sm3, name: 'SM3: Water Heater & AC', stackgroup: 'one', line: {color: COLORS.cobalt}, fillcolor: 'rgba(0,114,178,0.82)' },
      { x: HOURS, y: h.sm1, name: 'SM1: Kitchen', stackgroup: 'one', line: {color: COLORS.amber}, fillcolor: 'rgba(230,159,0,0.85)' },
      { x: HOURS, y: h.sm2, name: 'SM2: Laundry & Fridge', stackgroup: 'one', line: {color: COLORS.teal}, fillcolor: 'rgba(0,158,115,0.85)' },
      { x: HOURS, y: h.unm, name: 'Unmetered Residual', stackgroup: 'one', line: {color: COLORS.slate}, fillcolor: 'rgba(108,117,125,0.78)' }
    ];
    Plotly.newPlot('chartCircuitHourly', traces, {
      margin: {t: 18, r: 16, b: 48, l: 55},
      yaxis: { title: 'Mean Energy Rate (Wh/min)', rangemode: 'tozero', gridcolor: '#E2E8F0' },
      xaxis: { tickangle: -30 },
      legend: { orientation: 'h', y: 1.12 },
      plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
    }, {responsive: true, displayModeBar: false});
  } else {
    Plotly.purge('chartCircuitHourly');
  }

  const peaks = DATA.peaks.slice().reverse();
  const py = peaks.map(p => p.ts);
  Plotly.newPlot('chartPeaks', [
    { y: py, x: peaks.map(p => p.sm1), name: 'SM1 Kitchen', type: 'bar', orientation: 'h', marker: {color: COLORS.amber} },
    { y: py, x: peaks.map(p => p.sm2), name: 'SM2 Laundry', type: 'bar', orientation: 'h', marker: {color: COLORS.teal} },
    { y: py, x: peaks.map(p => p.sm3), name: 'SM3 Heater/AC', type: 'bar', orientation: 'h', marker: {color: COLORS.cobalt} },
    { y: py, x: peaks.map(p => p.unm), name: 'Unmetered', type: 'bar', orientation: 'h', marker: {color: COLORS.slate} }
  ], {
    barmode: 'stack',
    margin: {t: 18, r: 20, b: 45, l: 125},
    xaxis: { title: 'Energy Draw at Peak Minute (Wh/min)', rangemode: 'tozero', gridcolor: '#E2E8F0' },
    legend: { orientation: 'h', y: 1.1 },
    plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
  }, {responsive: true, displayModeBar: false});

  const tbody = document.querySelector('#peaksTable tbody');
  tbody.innerHTML = DATA.peaks.map((p, i) => `
    <tr class="clickable-row" onclick="selectMonth('${p.ym}'); switchTab('trends', document.querySelector('.tab-btn'));">
      <td>${i+1}</td><td><b>${p.ts}</b></td><td>${p.kw.toFixed(3)}</td><td>${p.amps.toFixed(1)}</td><td>${p.volts.toFixed(2)}</td>
      <td>${p.sm1.toFixed(1)}</td><td>${p.sm2.toFixed(1)}</td><td>${p.sm3.toFixed(1)}</td><td>${p.unm.toFixed(1)}</td>
    </tr>
  `).join('');
}

function renderElectrical() {
  const f = getFilters();
  const slice = getSlice(f.year, f.season, f.dayType);
  if (slice) {
    Plotly.newPlot('chartVoltageSag', [
      { x: DATA.bin_labels, y: slice.load_bins.v, name: 'Mean Voltage (V)', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.cobalt, width: 3}, marker: {size: 8} },
      { x: DATA.bin_labels, y: slice.load_bins.pf, name: 'Mean Power Factor', yaxis: 'y2', type: 'scatter', mode: 'lines+markers', line: {color: COLORS.vermilion, width: 2.5, dash: 'dash'}, marker: {symbol: 'square', size: 7} }
    ], {
      margin: {t: 22, r: 58, b: 52, l: 55},
      yaxis: { title: 'Voltage (V) [Zoomed]', range: [231, 246], gridcolor: '#E2E8F0' },
      yaxis2: { title: 'Power Factor', overlaying: 'y', side: 'right', range: [0.90, 1.01] },
      legend: { orientation: 'h', y: 1.1 },
      plot_bgcolor: '#FFFFFF', paper_bgcolor: '#FFFFFF'
    }, {responsive: true, displayModeBar: false});
  } else {
    Plotly.purge('chartVoltageSag');
  }

  const method = document.getElementById('corrMethod').value;
  const zMat = DATA.corr[method];
  const textMat = zMat.map(r => r.map(v => v.toFixed(2)));
  Plotly.newPlot('chartCorr', [{
    z: zMat, x: DATA.corr.labels, y: DATA.corr.labels,
    type: 'heatmap', colorscale: 'RdBu', reversescale: true, zmin: -1, zmax: 1,
    text: textMat, texttemplate: '%{text}', textfont: {size: 10}
  }], {
    margin: {t: 18, r: 16, b: 85, l: 95},
    yaxis: { autorange: 'reversed' },
    xaxis: { tickangle: -30 }
  }, {responsive: true, displayModeBar: false});

  const otb = document.querySelector('#outagesTable tbody');
  otb.innerHTML = DATA.outages.map((o, i) => `
    <tr>
      <td>${i+1}</td><td>${o.start}</td><td>${o.end}</td><td>${o.minutes.toLocaleString()}</td>
      <td>${o.hours.toFixed(2)} h</td>
      <td><span class="pill ${o.hours >= 24 ? 'pill-warn' : 'pill-ok'}">${o.hours >= 24 ? 'Multi-Day Outage' : (o.hours >= 1 ? 'Short Outage' : 'Brief Glitch')}</span></td>
    </tr>
  `).join('');
}

function onFilterChange() {
  const f = getFilters();
  const slice = getSlice(f.year, f.season, f.dayType);
  updateAlerts(f, slice);
  updateKPIs(f, slice);
  renderMonthly(f);
  renderDrillDown();
  renderDiurnalAndHeatmap(f);
  renderCircuitsAndPeaks(f, slice);
  renderElectrical();
}

onFilterChange();
</script>
</body>
</html>
"""


def build_dashboard(project_root: Path | None = None) -> Path:
    """Compile ``reports/eda_dashboard_data.json`` into standalone HTML."""
    root = (project_root or Path(__file__).resolve().parents[1]).resolve()
    json_path = root / "reports" / "eda_dashboard_data.json"
    if not json_path.exists():
        raise FileNotFoundError(f"Run src/eda_pipeline.py first to create {json_path}.")

    payload_str = json_path.read_text(encoding="utf-8")
    # Validate JSON structure cleanly
    json.loads(payload_str)
    plotly_js = po.get_plotlyjs()

    html = HTML_TEMPLATE.replace("__PLOTLY_JS__", plotly_js).replace("__DASHBOARD_JSON__", payload_str)
    out_path = root / "reports" / "EDA_Interactive_Dashboard.html"
    out_path.write_text(html, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    out = build_dashboard()
    print(f"Built standalone interactive dashboard ({out.stat().st_size / (1024*1024):.2f} MB) at {out}")
