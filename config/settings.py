"""
=============================================================
  config/settings.py
  ──────────────────
  Central configuration for the B2B Marketplace Scraper.
  All tuneable knobs live here so nothing is hard-coded
  inside the scraping or analysis modules.
=============================================================
"""

import os

# ─────────────────────────────────────────────
# Project paths
# ─────────────────────────────────────────────
BASE_DIR        = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_RAW_DIR    = os.path.join(BASE_DIR, "data", "raw")
DATA_PROC_DIR   = os.path.join(BASE_DIR, "data", "processed")
REPORTS_DIR     = os.path.join(BASE_DIR, "reports")
CHARTS_DIR      = os.path.join(REPORTS_DIR, "charts")

# ─────────────────────────────────────────────
# Target site & product categories
# ─────────────────────────────────────────────
TARGET_SITE = "indiamart"   # options: "indiamart" | "alibaba"

# Each category maps to its IndiaMART search slug
INDIAMART_CATEGORIES = {
    "Industrial Machinery": "industrial-machinery",
    "Electronics":          "electronic-components-supplies",
    "Textiles":             "textile-fabric",
    "Agriculture":          "agriculture-products",
    "Chemicals":            "chemicals",
}

ALIBABA_CATEGORIES = {
    "Industrial Machinery": "machinery",
    "Electronics":          "electronics",
    "Textiles":             "fabric-textile",
    "Agriculture":          "agriculture",
    "Chemicals":            "chemicals",
}

# ─────────────────────────────────────────────
# Scraper behaviour
# ─────────────────────────────────────────────
MAX_PAGES_PER_CATEGORY  = 3       # pages to crawl per category
PRODUCTS_PER_PAGE       = 20      # approx items per page
REQUEST_TIMEOUT         = 15      # seconds before giving up on a request
MIN_DELAY_SECONDS       = 2.0     # minimum wait between requests (be polite!)
MAX_DELAY_SECONDS       = 5.0     # maximum wait (randomised)
MAX_RETRIES             = 3       # retry count on transient failures
BACKOFF_FACTOR          = 2.0     # exponential back-off multiplier

# ─────────────────────────────────────────────
# HTTP headers – rotate these to avoid blocks
# ─────────────────────────────────────────────
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",

    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) "
    "Gecko/20100101 Firefox/121.0",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.1 Safari/605.1.15",
]

COMMON_HEADERS = {
    "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection":      "keep-alive",
    "DNT":             "1",
}

# ─────────────────────────────────────────────
# Output file names
# ─────────────────────────────────────────────
RAW_JSON_FILENAME       = "raw_products.json"
PROCESSED_CSV_FILENAME  = "processed_products.csv"
EDA_REPORT_FILENAME     = "eda_report.html"

# ─────────────────────────────────────────────
# EDA / visualisation options
# ─────────────────────────────────────────────
CHART_DPI    = 150
CHART_STYLE  = "seaborn-v0_8-whitegrid"   # matplotlib style
CHART_PALETTE = "husl"

# Top-N items to show in bar charts
TOP_N = 15
