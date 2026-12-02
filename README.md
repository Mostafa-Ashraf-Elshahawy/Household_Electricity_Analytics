# Household Electric Power Consumption Analysis

A university Data Analytics team project (4 members) analyzing minute-level residential electricity usage from the UCI **Individual Household Electric Power Consumption** dataset (December 2006 – November 2010).

---

## Dataset Source & Setup

- **Dataset:** Individual Household Electric Power Consumption (Dataset ID: 235)
- **Authors:** Georges Hébrail & Alice Bérard (EDF R&D, France)
- **Source URL:** https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption
- **Important Git Note:** `data/raw/household_power_consumption.txt` (~126.8 MB) exceeds GitHub's 100 MB file limit and is ignored in `.gitignore`. The compressed archive `data/raw/individual+household+electric+power+consumption.zip` (~19.7 MB) is included in the repository.

After cloning this repository, extract the raw text file into `data/raw/`:

```bash
# Windows PowerShell
Expand-Archive -Path "data/raw/individual+household+electric+power+consumption.zip" -DestinationPath "data/raw/"

# macOS / Linux
unzip data/raw/individual+household+electric+power+consumption.zip -d data/raw/
```

---

## Folder Structure

```text
├── data/
│   ├── raw/                  # Immutable original UCI dataset (.zip tracked, .txt git-ignored)
│   └── processed/            # Cleaned and transformed datasets (Requirement 3)
├── notebooks/
│   ├── Data_Understanding.ipynb  # Requirement 2 starter notebook
│   └── EDA_Visualization.ipynb   # Requirement 5 EDA & visualization notebook
├── documentation/
│   ├── Project_Documentation.docx  # Editable academic Word report (Cover, TOC, Part 1 + Part 2 template, Part 5 added)
│   ├── Team_Task_Distribution.pdf  # 4-member task split & workflow guide
│   └── references/           # Official assessment PDF and reference materials
├── reports/                  # Final analytical reports, dashboards, or slides
│   ├── EDA_Interactive_Dashboard.html  # Requirement 5 standalone interactive dashboard (filters, KPIs, drill-down)
│   ├── EDA_Visual_Report.md            # Requirement 5 organized visual summary report
│   └── eda_dashboard_data.json         # Pre-aggregated multi-dimensional dashboard dataset
├── visualizations/           # Exported diagnostic and EDA figures
│   └── 01–08_*.png           # Requirement 5 publication-grade EDA charts (300 DPI)
├── src/                      # Reusable Python helper scripts/modules
│   ├── eda_pipeline.py       # Data loader, statistical audit, EDA charts & JSON exporter
│   └── build_dashboard.py    # Compiles standalone HTML interactive dashboard
├── .gitignore
├── README.md
└── requirements.txt
```

---

## How to Run Locally or in Google Colab

### Local Jupyter
```bash
pip install -r requirements.txt
```

### Reproduce Requirement 5 (EDA, Charts & Interactive Dashboard)
```bash
python src/eda_pipeline.py
python src/build_dashboard.py
```
Then open `reports/EDA_Interactive_Dashboard.html` in any web browser or run `notebooks/EDA_Visualization.ipynb`.

### Google Colab
1. Upload the notebook from `notebooks/` to Google Colab.
2. Upload `household_power_consumption.txt` to `/content/household_power_consumption.txt` and update `DATA_PATH` in cell 1.
