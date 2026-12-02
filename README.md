# Household Electric Power Consumption Analysis

A university Data Analytics team project (4 members) analyzing minute-level residential electricity usage from the UCI **Individual Household Electric Power Consumption** dataset (December 2006 – November 2010).

---

## Current Project Progress & Team Split

> **Status:** **Requirement 1** is drafted in `documentation/Project_Documentation.docx`. **Requirement 2 (Data Understanding & Quality)** is set up as a starter template in `notebooks/Data_Understanding.ipynb` for **Member 1 (Mostafa)** to complete. **Requirement 5 (EDA & Visualization)** is completed by **Member 4 (Kareem Alaa)** in `notebooks/EDA_Visualization.ipynb`, `visualizations/`, `reports/`, and Part 5 of `documentation/Project_Documentation.docx`. Requirements 3, 4, 6, 7, and 8 are pending/ongoing.

| # | Assessment Requirement | Weight | Assigned To | Status | Primary Deliverable |
|---|---|---:|---|---|---|
| 1 | Problem Definition | 10% | Member 2 (`[Friend 1]`) | Drafted | `documentation/Project_Documentation.docx` (Part 1) |
| 2 | Data Understanding & Quality | 15% | **Member 1 (Mostafa)** | **In Progress (To Do)** | `notebooks/Data_Understanding.ipynb` & Part 2 |
| 3 | Data Preparation | 15% | Member 3 (`[Friend 2]`) | Pending | `notebooks/Data_Preparation.ipynb`, `data/processed/` |
| 4 | Analytical Methodology | 15% | Member 3 (`[Friend 2]`) | Pending | `notebooks/Analytical_Methodology.ipynb` & Part 4 |
| 5 | EDA & Visualization | 15% | **Member 4 (Kareem Alaa)** | **Completed** | `notebooks/EDA_Visualization.ipynb`, `visualizations/`, `reports/EDA_Interactive_Dashboard.html`, `reports/EDA_Visual_Report.md`, & Part 5 |
| 6 | Results & Interpretation | 15% | Member 2 (`[Friend 1]`) | Pending | `documentation/Project_Documentation.docx` (Part 6) |
| 7 | Communication / Storytelling | 10% | **Whole Team (All 4)** | Pending | Final presentation & visual storytelling |
| 8 | Reproducibility / Documentation | 5% | **Whole Team (All 4)** | Ongoing | `README.md`, `requirements.txt`, GitHub repo |

See [`documentation/Team_Task_Distribution.pdf`](documentation/Team_Task_Distribution.pdf) for the full 4-member responsibility breakdown.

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
│   ├── Project_Documentation.docx  # Editable academic Word report (Cover, TOC, Part 1 + Part 2 template, Part 5 completed)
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
jupyter notebook notebooks/Data_Understanding.ipynb
```

### Reproduce Requirement 5 (EDA, Charts & Interactive Dashboard)
```bash
python src/eda_pipeline.py
python src/build_dashboard.py
jupyter notebook notebooks/EDA_Visualization.ipynb
```
Or open `reports/EDA_Interactive_Dashboard.html` directly in any web browser.

### Google Colab
1. Upload the notebook from `notebooks/` to Google Colab.
2. Upload `household_power_consumption.txt` to `/content/household_power_consumption.txt` and update `DATA_PATH` in cell 1.
