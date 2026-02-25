"""
=============================================================
  eda/data_loader.py
  ───────────────────
  Loads raw JSON data produced by the scrapers, cleans it,
  validates it, and returns a ready-to-analyse pandas DataFrame.

  Responsibilities
  ────────────────
  • Load raw JSON (with metadata envelope) from disk
  • Normalise column types (numeric, datetime, categorical)
  • Handle missing values with sensible defaults / flags
  • Remove obvious duplicates
  • Enrich with derived columns (price_band, region, etc.)
  • Emit a brief data-quality report to stdout
=============================================================
"""

import json
import os
import sys
import logging

import pandas as pd
import numpy as np

sys.path.insert(0, "..")
from config.settings import DATA_RAW_DIR, DATA_PROC_DIR, RAW_JSON_FILENAME, PROCESSED_CSV_FILENAME
from scraper.utils import get_logger

logger = get_logger("eda.data_loader")


# ─────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────

def load_and_clean(
    json_filename: str = RAW_JSON_FILENAME,
    save_csv: bool = True,
) -> pd.DataFrame:
    """
    Load raw scraped JSON, clean and enrich it, return a DataFrame.

    Parameters
    ----------
    json_filename : str   – filename inside data/raw/
    save_csv      : bool  – if True, write cleaned CSV to data/processed/

    Returns
    -------
    pd.DataFrame  – analysis-ready dataset
    """
    filepath = os.path.join(DATA_RAW_DIR, json_filename)
    logger.info(f"Loading raw data from: {filepath}")

    # ── 1. Read JSON ─────────────────────────────
    raw = _read_json(filepath)
    if raw is None:
        raise FileNotFoundError(
            f"Cannot load {filepath}. Run main.py first to generate data."
        )

    logger.info(f"Raw records loaded: {len(raw)}")

    # ── 2. Build DataFrame ───────────────────────
    df = pd.DataFrame(raw)
    logger.info(f"DataFrame shape (raw):  {df.shape}")

    # ── 3. Normalise types ───────────────────────
    df = _normalise_types(df)

    # ── 4. Clean & impute ────────────────────────
    df = _clean_and_impute(df)

    # ── 5. Remove duplicates ─────────────────────
    before = len(df)
    df = df.drop_duplicates(subset=["product_name", "supplier_name", "price_inr"])
    after = len(df)
    if before != after:
        logger.info(f"Removed {before - after} duplicate rows.")

    # ── 6. Enrich with derived columns ───────────
    df = _enrich(df)

    logger.info(f"DataFrame shape (clean): {df.shape}")

    # ── 7. Quality report ────────────────────────
    _quality_report(df)

    # ── 8. Persist cleaned CSV ───────────────────
    if save_csv:
        os.makedirs(DATA_PROC_DIR, exist_ok=True)
        csv_path = os.path.join(DATA_PROC_DIR, PROCESSED_CSV_FILENAME)
        df.to_csv(csv_path, index=False)
        logger.info(f"Cleaned data saved → {csv_path}")

    return df


# ─────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────

def _read_json(filepath: str) -> list[dict] | None:
    """
    Read the JSON file.  Handles both the metadata-envelope format
    produced by BaseScraper.save_results() and a plain list.
    """
    if not os.path.exists(filepath):
        logger.error(f"File not found: {filepath}")
        return None

    with open(filepath, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    # Envelope format:  {"meta": {...}, "products": [...]}
    if isinstance(data, dict) and "products" in data:
        logger.info(
            f"Metadata: site={data['meta'].get('site')}, "
            f"scraped_at={data['meta'].get('scraped_at')}"
        )
        return data["products"]

    # Plain list format
    if isinstance(data, list):
        return data

    logger.error("Unexpected JSON structure.")
    return None


def _normalise_types(df: pd.DataFrame) -> pd.DataFrame:
    """Cast columns to appropriate dtypes."""

    # Numeric conversions
    numeric_cols = ["price_inr", "price_usd_low", "price_usd_high", "moq",
                    "rating", "reviews_count"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Datetime conversion
    if "scraped_at" in df.columns:
        df["scraped_at"] = pd.to_datetime(df["scraped_at"], errors="coerce", utc=True)

    # Categorical
    cat_cols = ["category", "city", "location", "country", "data_source", "moq_unit"]
    for col in cat_cols:
        if col in df.columns:
            df[col] = df[col].astype("category")

    return df


def _clean_and_impute(df: pd.DataFrame) -> pd.DataFrame:
    """Handle missing values and obvious data quality issues."""

    # ── Missing prices ───────────────────────────
    # Flag rows with missing price for transparency, then fill with median
    if "price_inr" in df.columns:
        df["price_missing"] = df["price_inr"].isna()

        # Fill per-category median to preserve relative scale
        df["price_inr"] = df.groupby("category", observed=True)["price_inr"].transform(
            lambda s: s.fillna(s.median())
        )
        # If entire category is null, fill with global median
        global_median = df["price_inr"].median()
        df["price_inr"] = df["price_inr"].fillna(global_median)

    # ── Missing MOQ ──────────────────────────────
    if "moq" in df.columns:
        df["moq"] = df.groupby("category", observed=True)["moq"].transform(
            lambda s: s.fillna(s.median())
        ).fillna(1)
        df["moq"] = df["moq"].astype(int)

    # ── Missing ratings ──────────────────────────
    if "rating" in df.columns:
        df["rating"] = df["rating"].fillna(df["rating"].median())
        # Clamp to [0, 5]
        df["rating"] = df["rating"].clip(0, 5)

    # ── Missing locations ────────────────────────
    for col in ["city", "location", "country"]:
        if col in df.columns:
            df[col] = df[col].cat.add_categories("Unknown") if hasattr(df[col], "cat") else df[col]
            df[col] = df[col].fillna("Unknown")

    # ── Remove rows with no product name ────────
    df = df[df["product_name"].notna() & (df["product_name"].str.strip() != "")]

    # ── Remove outlier prices (beyond 3 SD per category) ─
    if "price_inr" in df.columns:
        mask = pd.Series(True, index=df.index)
        for _cat, group in df.groupby("category", observed=True):
            mean, std = group["price_inr"].mean(), group["price_inr"].std()
            if std == 0 or pd.isna(std):
                continue
            outliers = (group["price_inr"] - mean).abs() > 3 * std
            mask.loc[outliers[outliers].index] = False
        df = df[mask].reset_index(drop=True)

    return df


def _enrich(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived / enrichment columns useful for EDA."""

    # ── Price band ───────────────────────────────
    if "price_inr" in df.columns:
        bins   = [0, 500, 2_000, 10_000, 50_000, 1_000_000, float("inf")]
        labels = ["<₹500", "₹500-2K", "₹2K-10K", "₹10K-50K", "₹50K-1L", ">₹1L"]
        df["price_band"] = pd.cut(
            df["price_inr"], bins=bins, labels=labels, right=True
        )

    # ── Rating tier ──────────────────────────────
    if "rating" in df.columns:
        df["rating_tier"] = pd.cut(
            df["rating"],
            bins=[0, 3.0, 3.9, 4.5, 5.0],
            labels=["Low (<3)", "Average (3-3.9)", "Good (4-4.5)", "Excellent (>4.5)"],
            include_lowest=True,
        )

    # ── MOQ size label ───────────────────────────
    if "moq" in df.columns:
        bins   = [0, 5, 50, 200, 1_000, float("inf")]
        labels = ["Very Small (1-5)", "Small (6-50)", "Medium (51-200)",
                  "Large (201-1K)", "Bulk (>1K)"]
        df["moq_size"] = pd.cut(df["moq"], bins=bins, labels=labels)

    # ── Word count in product name ───────────────
    df["name_word_count"] = df["product_name"].str.split().str.len()

    # ── Scrape date (date only) ──────────────────
    if "scraped_at" in df.columns:
        df["scrape_date"] = df["scraped_at"].dt.date

    return df


def _quality_report(df: pd.DataFrame):
    """Print a concise data quality summary."""
    logger.info("=" * 55)
    logger.info("  DATA QUALITY REPORT")
    logger.info("=" * 55)
    logger.info(f"  Total rows          : {len(df)}")
    logger.info(f"  Total columns       : {len(df.columns)}")
    logger.info(f"  Categories          : {df['category'].nunique()}")
    logger.info(f"  Unique products     : {df['product_name'].nunique()}")
    logger.info(f"  Unique suppliers    : {df['supplier_name'].nunique()}")

    if "city" in df.columns:
        logger.info(f"  Unique cities       : {df['city'].nunique()}")

    if "price_inr" in df.columns:
        p_miss = df.get("price_missing", pd.Series(dtype=bool))
        logger.info(f"  Rows with no price  : {p_miss.sum() if len(p_miss) else 'N/A'}")
        logger.info(
            f"  Price range (INR)   : "
            f"₹{df['price_inr'].min():,.0f} – ₹{df['price_inr'].max():,.0f}"
        )

    if "rating" in df.columns:
        logger.info(f"  Avg rating          : {df['rating'].mean():.2f}")

    # Missing value summary
    missing = df.isna().sum()
    missing = missing[missing > 0]
    if len(missing):
        logger.info("  Missing values per column:")
        for col, cnt in missing.items():
            logger.info(f"    {col:25s}: {cnt}")
    else:
        logger.info("  No missing values after cleaning ✓")

    logger.info("=" * 55)
