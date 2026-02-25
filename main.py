"""
=============================================================
  main.py  –  Project entry point
  ────────────────────────────────
  Runs the full pipeline end-to-end:

    Step 1  ─  Scrape IndiaMART (with synthetic fallback)
    Step 2  ─  Load & clean the raw JSON
    Step 3  ─  Run all EDA analysis functions
    Step 4  ─  Generate all charts
    Step 5  ─  Build the HTML report

  Usage
  ─────
    python main.py                    # scrape IndiaMART (default)
    python main.py --site alibaba     # scrape Alibaba instead
    python main.py --skip-scrape      # skip scraping, use existing JSON
    python main.py --pages 5          # scrape 5 pages per category

  Output
  ──────
    data/raw/raw_products.json        <- raw scraped data
    data/processed/processed_products.csv  <- cleaned data
    reports/charts/*.png              <- all 13 charts
    reports/eda_report.html           <- self-contained HTML report
=============================================================
"""

import argparse
import sys
import os
import logging

# Make sure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import (
    INDIAMART_CATEGORIES, ALIBABA_CATEGORIES,
    MAX_PAGES_PER_CATEGORY, RAW_JSON_FILENAME,
)
from scraper.indiamart_scraper import IndiaMartScraper
from scraper.alibaba_scraper   import AlibabaScraper
from scraper.utils             import get_logger

from eda.data_loader       import load_and_clean
from eda.analysis          import (
    dataset_overview, category_analysis, price_distribution,
    top_locations, rating_analysis, moq_analysis,
    keyword_frequency, correlation_matrix, detect_anomalies,
)
from eda.visualizations    import generate_all_charts
from eda.report_generator  import build_html_report

# Root logger shows all INFO+ messages
logger = get_logger("main", level=logging.INFO)


# ─────────────────────────────────────────────
# CLI argument parsing
# ─────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="B2B Marketplace Scraper + EDA Pipeline"
    )
    parser.add_argument(
        "--site", choices=["indiamart", "alibaba"], default="indiamart",
        help="Which marketplace to scrape (default: indiamart)",
    )
    parser.add_argument(
        "--pages", type=int, default=MAX_PAGES_PER_CATEGORY,
        help=f"Pages per category (default: {MAX_PAGES_PER_CATEGORY})",
    )
    parser.add_argument(
        "--skip-scrape", action="store_true",
        help="Skip scraping step; use existing raw JSON",
    )
    parser.add_argument(
        "--json", default=RAW_JSON_FILENAME,
        help=f"Raw JSON filename in data/raw/ (default: {RAW_JSON_FILENAME})",
    )
    return parser.parse_args()


# ─────────────────────────────────────────────
# Pipeline steps
# ─────────────────────────────────────────────

def step1_scrape(site: str, pages: int, json_filename: str) -> str:
    """
    Instantiate the correct scraper, run scrape_all(),
    and persist raw JSON.  Returns the JSON file path.
    """
    logger.info("=" * 60)
    logger.info("  STEP 1 -- SCRAPING")
    logger.info("=" * 60)

    if site == "alibaba":
        scraper    = AlibabaScraper()
        categories = ALIBABA_CATEGORIES
    else:
        scraper    = IndiaMartScraper()
        categories = INDIAMART_CATEGORIES

    scraper.scrape_all(categories=categories, max_pages=pages)
    path = scraper.save_results(filename=json_filename)
    logger.info(f"  DONE: Scraping done. {len(scraper.results)} records saved -> {path}")
    return path


def step2_load(json_filename: str):
    """
    Load, clean, and enrich the raw JSON.
    Returns a clean pandas DataFrame.
    """
    logger.info("=" * 60)
    logger.info("  STEP 2 -- DATA LOADING & CLEANING")
    logger.info("=" * 60)

    df = load_and_clean(json_filename=json_filename, save_csv=True)
    logger.info(f"  DONE: Clean DataFrame: {df.shape[0]} rows x {df.shape[1]} cols")
    return df


def step3_analyse(df):
    """Run all analysis functions and return result objects."""
    logger.info("=" * 60)
    logger.info("  STEP 3 -- ANALYSIS")
    logger.info("=" * 60)

    overview      = dataset_overview(df)
    category_df   = category_analysis(df)
    price_dist    = price_distribution(df)
    top_cities    = top_locations(df, n=15)
    rating_df     = rating_analysis(df)
    moq_df        = moq_analysis(df)
    keyword_df    = keyword_frequency(df, top_n=30)
    corr_df       = correlation_matrix(df)
    anomalies_df  = detect_anomalies(df)

    logger.info("  DONE: Analysis complete.")
    return {
        "overview":     overview,
        "category_df":  category_df,
        "price_dist":   price_dist,
        "top_cities":   top_cities,
        "rating_df":    rating_df,
        "moq_df":       moq_df,
        "keyword_df":   keyword_df,
        "corr_df":      corr_df,
        "anomalies_df": anomalies_df,
    }


def step4_visualise(df) -> list:
    """Generate all charts and return their file paths."""
    logger.info("=" * 60)
    logger.info("  STEP 4 -- CHART GENERATION")
    logger.info("=" * 60)

    paths = generate_all_charts(df)
    logger.info(f"  DONE: Generated {len(paths)} charts.")
    return paths


def step5_report(df, analysis: dict, chart_paths: list) -> str:
    """Build the HTML report and return its path."""
    logger.info("=" * 60)
    logger.info("  STEP 5 -- HTML REPORT")
    logger.info("=" * 60)

    report_path = build_html_report(
        df            = df,
        overview      = analysis["overview"],
        category_df   = analysis["category_df"],
        top_cities_df = analysis["top_cities"],
        price_dist    = analysis["price_dist"],
        rating_df     = analysis["rating_df"],
        moq_df        = analysis["moq_df"],
        keyword_df    = analysis["keyword_df"],
        chart_paths   = chart_paths,
        anomalies_df  = analysis["anomalies_df"],
    )

    logger.info(f"  DONE: Report saved -> {report_path}")
    return report_path


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def main():
    args = parse_args()

    logger.info("=" * 54)
    logger.info("   B2B Marketplace Scraper + EDA Pipeline")
    logger.info("=" * 54)
    logger.info(f"  Site:        {args.site.upper()}")
    logger.info(f"  Pages/cat:   {args.pages}")
    logger.info(f"  Skip scrape: {args.skip_scrape}")

    # Step 1: Scrape (optional)
    if not args.skip_scrape:
        step1_scrape(site=args.site, pages=args.pages, json_filename=args.json)
    else:
        logger.info("  Scraping skipped (--skip-scrape flag).")

    # Step 2: Load & clean
    df = step2_load(json_filename=args.json)

    # Step 3: Analyse
    analysis = step3_analyse(df)

    # Step 4: Charts
    chart_paths = step4_visualise(df)

    # Step 5: Report
    report_path = step5_report(df, analysis, chart_paths)

    # Final summary
    logger.info("")
    logger.info("=" * 54)
    logger.info("   PIPELINE COMPLETE")
    logger.info("=" * 54)
    logger.info(f"  Records collected : {analysis['overview']['total_records']}")
    logger.info(f"  Charts generated  : {len(chart_paths)}")
    logger.info(f"  Report            : reports/eda_report.html")
    logger.info("=" * 54)


if __name__ == "__main__":
    main()
