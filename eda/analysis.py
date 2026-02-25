"""
=============================================================
  eda/analysis.py
  ────────────────
  Computes all summary statistics and insight tables used by
  both the visualisations module and the final HTML report.

  Each public function receives a clean DataFrame and returns
  a plain Python dict (or DataFrame) that can be easily
  serialised, logged, or passed to a chart function.
=============================================================
"""

import sys
import pandas as pd
import numpy as np

sys.path.insert(0, "..")
from scraper.utils import get_logger

logger = get_logger("eda.analysis")


# ─────────────────────────────────────────────
# 1. Dataset overview
# ─────────────────────────────────────────────

def dataset_overview(df: pd.DataFrame) -> dict:
    """
    High-level summary of the dataset.

    Returns
    -------
    dict with keys:
        total_records, total_categories, total_suppliers,
        total_cities, date_range, price_stats, rating_stats
    """
    out = {
        "total_records":    len(df),
        "total_categories": int(df["category"].nunique()),
        "total_suppliers":  int(df["supplier_name"].nunique()),
        "total_cities":     int(df["city"].nunique()) if "city" in df.columns else 0,
    }

    # Date range of scraping
    if "scraped_at" in df.columns and df["scraped_at"].notna().any():
        out["date_range"] = {
            "start": str(df["scraped_at"].min()),
            "end":   str(df["scraped_at"].max()),
        }

    # Price statistics
    if "price_inr" in df.columns:
        price = df["price_inr"].dropna()
        out["price_stats"] = {
            "mean":   round(float(price.mean()),   2),
            "median": round(float(price.median()), 2),
            "std":    round(float(price.std()),    2),
            "min":    round(float(price.min()),    2),
            "max":    round(float(price.max()),    2),
            "q25":    round(float(price.quantile(0.25)), 2),
            "q75":    round(float(price.quantile(0.75)), 2),
        }

    # Rating statistics
    if "rating" in df.columns:
        rating = df["rating"].dropna()
        out["rating_stats"] = {
            "mean":   round(float(rating.mean()),   2),
            "median": round(float(rating.median()), 2),
            "std":    round(float(rating.std()),    2),
        }

    logger.info(f"Overview: {out}")
    return out


# ─────────────────────────────────────────────
# 2. Category-level analysis
# ─────────────────────────────────────────────

def category_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate statistics per product category.

    Returns
    -------
    pd.DataFrame with columns:
        category, product_count, supplier_count, avg_price_inr,
        median_price_inr, avg_rating, avg_moq, pct_of_total
    """
    grouped = df.groupby("category", observed=True)

    agg = grouped.agg(
        product_count  = ("product_name",  "count"),
        supplier_count = ("supplier_name", "nunique"),
        avg_price_inr  = ("price_inr",     "mean"),
        median_price   = ("price_inr",     "median"),
        avg_rating     = ("rating",        "mean"),
        avg_moq        = ("moq",           "mean"),
    ).reset_index()

    # Round numerics
    agg["avg_price_inr"] = agg["avg_price_inr"].round(2)
    agg["median_price"]  = agg["median_price"].round(2)
    agg["avg_rating"]    = agg["avg_rating"].round(2)
    agg["avg_moq"]       = agg["avg_moq"].round(1)

    # Percentage of total records
    total = agg["product_count"].sum()
    agg["pct_of_total"] = (agg["product_count"] / total * 100).round(1)

    agg = agg.sort_values("product_count", ascending=False).reset_index(drop=True)

    logger.info(f"Category analysis:\n{agg.to_string(index=False)}")
    return agg


# ─────────────────────────────────────────────
# 3. Price distribution
# ─────────────────────────────────────────────

def price_distribution(df: pd.DataFrame) -> dict:
    """
    Returns price statistics broken down by category,
    plus overall distribution summary.

    Returns
    -------
    dict with keys:
        overall   – Series of descriptive stats
        by_category – DataFrame (category | mean | median | std | min | max)
    """
    overall = df["price_inr"].describe().round(2)

    by_cat = (
        df.groupby("category", observed=True)["price_inr"]
        .agg(["mean", "median", "std", "min", "max"])
        .round(2)
        .reset_index()
    )

    return {"overall": overall, "by_category": by_cat}


# ─────────────────────────────────────────────
# 4. Top cities / regions
# ─────────────────────────────────────────────

def top_locations(df: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """
    Top N cities by number of products listed.

    Returns
    -------
    pd.DataFrame:  city | product_count | avg_price_inr | avg_rating
    """
    if "city" not in df.columns:
        return pd.DataFrame()

    grouped = (
        df.groupby("city", observed=True)
        .agg(
            product_count = ("product_name",  "count"),
            avg_price_inr = ("price_inr",     "mean"),
            avg_rating    = ("rating",         "mean"),
        )
        .round(2)
        .reset_index()
        .sort_values("product_count", ascending=False)
        .head(n)
        .reset_index(drop=True)
    )

    logger.info(f"Top {n} cities:\n{grouped.to_string(index=False)}")
    return grouped


# ─────────────────────────────────────────────
# 5. Top suppliers
# ─────────────────────────────────────────────

def top_suppliers(df: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    """
    Top N suppliers by number of products listed.

    Returns
    -------
    pd.DataFrame:  supplier_name | products | avg_price | avg_rating | city
    """
    grouped = (
        df.groupby("supplier_name")
        .agg(
            products  = ("product_name",  "count"),
            avg_price = ("price_inr",     "mean"),
            avg_rating= ("rating",        "mean"),
            city      = ("city",          "first"),   # representative city
        )
        .round(2)
        .reset_index()
        .sort_values("products", ascending=False)
        .head(n)
        .reset_index(drop=True)
    )

    logger.info(f"Top {n} suppliers:\n{grouped.to_string(index=False)}")
    return grouped


# ─────────────────────────────────────────────
# 6. Price-band distribution
# ─────────────────────────────────────────────

def price_band_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """
    Count of products in each price band, by category.

    Returns
    -------
    pd.DataFrame: category | price_band | count
    """
    if "price_band" not in df.columns:
        return pd.DataFrame()

    out = (
        df.groupby(["category", "price_band"], observed=True)
        .size()
        .reset_index(name="count")
        .sort_values(["category", "count"], ascending=[True, False])
    )
    return out


# ─────────────────────────────────────────────
# 7. Rating analysis
# ─────────────────────────────────────────────

def rating_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """
    Average rating and rating tier distribution per category.

    Returns
    -------
    pd.DataFrame: category | avg_rating | top_rated_pct
    """
    if "rating" not in df.columns:
        return pd.DataFrame()

    agg = (
        df.groupby("category", observed=True)
        .agg(
            avg_rating    = ("rating", "mean"),
            top_rated_pct = ("rating", lambda s: (s >= 4.5).mean() * 100),
        )
        .round(2)
        .reset_index()
        .sort_values("avg_rating", ascending=False)
        .reset_index(drop=True)
    )

    return agg


# ─────────────────────────────────────────────
# 8. MOQ analysis
# ─────────────────────────────────────────────

def moq_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """
    Median MOQ and size-label distribution per category.

    Returns
    -------
    pd.DataFrame: category | median_moq | avg_moq | min_moq | max_moq
    """
    if "moq" not in df.columns:
        return pd.DataFrame()

    agg = (
        df.groupby("category", observed=True)["moq"]
        .agg(["median", "mean", "min", "max"])
        .round(1)
        .rename(columns={
            "median": "median_moq",
            "mean":   "avg_moq",
            "min":    "min_moq",
            "max":    "max_moq",
        })
        .reset_index()
        .sort_values("median_moq", ascending=False)
        .reset_index(drop=True)
    )

    return agg


# ─────────────────────────────────────────────
# 9. Keyword frequency in product names
# ─────────────────────────────────────────────

def keyword_frequency(df: pd.DataFrame, top_n: int = 30) -> pd.DataFrame:
    """
    Most frequent meaningful words appearing in product names.

    Stopwords (common, uninformative words) are filtered out.

    Returns
    -------
    pd.DataFrame: keyword | frequency
    """
    STOPWORDS = {
        "machine", "machines", "the", "and", "for", "of", "in",
        "with", "a", "an", "to", "or", "is", "are", "on", "at",
        "by", "it", "its", "be", "as", "from", "this", "that",
        "set", "unit", "piece", "kg", "litre", "meter", "pack",
        "type", "grade", "product", "item", "used", "new", "heavy",
        "duty", "high", "quality", "good", "best", "special",
    }

    # Tokenise all product names (lowercase, alpha only)
    import re
    words = []
    for name in df["product_name"].dropna():
        tokens = re.findall(r"[a-zA-Z]{3,}", name.lower())
        words.extend([t for t in tokens if t not in STOPWORDS])

    freq = pd.Series(words).value_counts().reset_index()
    freq.columns = ["keyword", "frequency"]
    return freq.head(top_n)


# ─────────────────────────────────────────────
# 10. Correlation analysis
# ─────────────────────────────────────────────

def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pearson correlation matrix between numeric columns.

    Returns
    -------
    pd.DataFrame – correlation matrix
    """
    numeric_cols = ["price_inr", "moq", "rating", "reviews_count", "name_word_count"]
    available = [c for c in numeric_cols if c in df.columns]
    if len(available) < 2:
        return pd.DataFrame()

    return df[available].corr().round(3)


# ─────────────────────────────────────────────
# 11. Data anomaly detection
# ─────────────────────────────────────────────

def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Flag rows that are statistically suspicious:
      - Price > 3 SD from category mean
      - MOQ = 0 or negative
      - Rating outside [0, 5]
      - Product name looks like a category label (< 3 words)

    Returns
    -------
    pd.DataFrame – subset of df flagged as anomalous, with an
                   'anomaly_reason' column.
    """
    flags = []

    # Extreme prices
    if "price_inr" in df.columns:
        for cat, grp in df.groupby("category", observed=True):
            mean, std = grp["price_inr"].mean(), grp["price_inr"].std()
            if std > 0:
                extreme = grp[(grp["price_inr"] - mean).abs() > 3 * std]
                for idx in extreme.index:
                    flags.append((idx, f"Price > 3σ in category '{cat}'"))

    # Invalid MOQ
    if "moq" in df.columns:
        for idx in df[df["moq"] <= 0].index:
            flags.append((idx, "MOQ ≤ 0"))

    # Invalid rating
    if "rating" in df.columns:
        for idx in df[(df["rating"] < 0) | (df["rating"] > 5)].index:
            flags.append((idx, "Rating outside [0,5]"))

    # Short product names
    for idx in df[df["name_word_count"] < 2].index:
        flags.append((idx, "Product name < 2 words"))

    if not flags:
        logger.info("No anomalies detected ✓")
        return pd.DataFrame()

    anomaly_df = pd.DataFrame(flags, columns=["index", "anomaly_reason"])
    anomaly_df = anomaly_df.drop_duplicates("index").set_index("index")
    result = df.loc[anomaly_df.index].copy()
    result["anomaly_reason"] = anomaly_df["anomaly_reason"]

    logger.info(f"Detected {len(result)} anomalous rows")
    return result
