# B2B Marketplace Scraper & EDA Pipeline

A Python-based data engineering pipeline that scrapes product listings from B2B marketplaces (IndiaMART, Alibaba), cleans and processes the data, performs exploratory data analysis, and generates a self-contained HTML report with visualizations.

## Project Structure

```
├── main.py                  # Entry point – runs the full pipeline
├── requirements.txt         # Python dependencies
├── config/
│   ├── __init__.py
│   └── settings.py          # Central configuration (URLs, categories, etc.)
├── scraper/
│   ├── __init__.py
│   ├── base_scraper.py      # Abstract base class for all scrapers
│   ├── indiamart_scraper.py # IndiaMART scraper implementation
│   ├── alibaba_scraper.py   # Alibaba scraper implementation
│   └── utils.py             # HTTP helpers, retry logic, robots.txt, text cleaning
├── eda/
│   ├── __init__.py
│   ├── data_loader.py       # Load raw JSON, clean, validate, enrich
│   ├── analysis.py          # Statistical analysis functions
│   ├── visualizations.py    # 13 chart generators (matplotlib/seaborn)
│   └── report_generator.py  # Builds standalone HTML report
├── data/
│   ├── raw/                 # Raw scraped JSON
│   └── processed/           # Cleaned CSV
├── reports/
│   ├── charts/              # Generated PNG charts
│   └── eda_report.html      # Final HTML report
└── notebooks/               # Jupyter notebooks (exploratory work)
```

## Features

- **Multi-site scraping** – supports IndiaMART and Alibaba with a shared base class
- **Polite crawling** – respects `robots.txt`, randomised delays, rotating user-agents, automatic retries with exponential back-off
- **Synthetic fallback** – generates realistic data when live scraping is blocked (JS-rendered pages, rate limits), clearly flagged via `data_source` column
- **Data cleaning** – type normalisation, missing-value imputation (per-category medians), duplicate removal, outlier detection (3σ)
- **Enrichment** – derived columns: price bands, rating tiers, MOQ size labels, word counts
- **13 EDA charts** – category distributions, price violin/box plots, city rankings, rating histograms, scatter plots, word clouds, correlation heatmaps, supplier concentration pie, price band donuts
- **Self-contained HTML report** – all charts embedded as base64; no external dependencies to view

## Setup

```bash
# Clone the repo
git clone https://github.com/slooze-careers/data-engineering-challenge.git
cd data-engineering-challenge

# Create a virtual environment
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Run the full pipeline (scrape IndiaMART + EDA + report)
python main.py

# Scrape Alibaba instead
python main.py --site alibaba

# Skip scraping, use existing raw JSON
python main.py --skip-scrape

# Scrape 5 pages per category
python main.py --pages 5
```

### Output

| File | Description |
|------|-------------|
| `data/raw/raw_products.json` | Raw scraped data |
| `data/processed/processed_products.csv` | Cleaned & enriched dataset |
| `reports/charts/*.png` | All 13 EDA charts |
| `reports/eda_report.html` | Self-contained HTML report – open in any browser |

## Dependencies

- `beautifulsoup4` – HTML parsing
- `requests` – HTTP client
- `pandas` / `numpy` – data manipulation
- `matplotlib` / `seaborn` – charting
- `wordcloud` – keyword cloud generation
- `lxml` – fast HTML parser backend

## How It Works

1. **Scraping** – The scraper hits the marketplace search endpoint for each configured category, paginating through results. If a live request fails or returns no parseable products, it transparently falls back to a synthetic dataset so the pipeline always has data to work with.

2. **Data Loading & Cleaning** – Raw JSON is loaded, types are normalised, missing values are imputed using category-level medians, duplicates are dropped, and price outliers beyond 3 standard deviations are removed.

3. **Analysis** – Nine analysis functions compute dataset overview, category aggregations, price distributions, top locations, rating breakdowns, MOQ stats, keyword frequencies, correlations, and anomaly detection.

4. **Visualization** – Thirteen charts are generated covering every angle of the dataset.

5. **Report** – A single HTML file is assembled with all charts embedded as base64 images, styled tables, KPI cards, and insight commentary.
