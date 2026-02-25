"""
=============================================================
  eda/visualizations.py
  ──────────────────────
  Generates all EDA charts and saves them as PNG files to
  the reports/charts/ directory.

  Chart inventory (13 charts)
  ────────────────────────────
  01  products_per_category     – horizontal bar
  02  price_distribution        – violin plot by category
  03  price_boxplot             – box-plot by category
  04  top_cities_bar            – horizontal bar
  05  price_band_heatmap        – stacked bar / heatmap
  06  rating_distribution       – histogram + KDE
  07  avg_rating_by_category    – bar chart
  08  moq_by_category           – bar chart
  09  price_vs_rating_scatter   – scatter with regression
  10  keyword_cloud             – word cloud
  11  correlation_heatmap       – seaborn heatmap
  12  supplier_concentration    – pie chart
  13  price_band_donut          – donut chart
=============================================================
"""

import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")   # non-interactive backend for servers / CI

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import pandas as pd
import numpy as np

# Optional: word cloud  (gracefully skipped if not installed)
try:
    from wordcloud import WordCloud
    WORDCLOUD_AVAILABLE = True
except ImportError:
    WORDCLOUD_AVAILABLE = False

sys.path.insert(0, "..")
from config.settings import CHARTS_DIR, CHART_DPI, CHART_STYLE, CHART_PALETTE, TOP_N
from scraper.utils import get_logger

logger = get_logger("eda.visualizations")
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# Style bootstrap
# ─────────────────────────────────────────────

try:
    plt.style.use(CHART_STYLE)
except OSError:
    plt.style.use("seaborn-v0_8-whitegrid")

PALETTE = sns.color_palette(CHART_PALETTE, 10)

os.makedirs(CHARTS_DIR, exist_ok=True)


# ─────────────────────────────────────────────
# Helper: save & close
# ─────────────────────────────────────────────

def _save(fig: plt.Figure, filename: str) -> str:
    """Save figure as PNG and return the path."""
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=CHART_DPI, bbox_inches="tight")
    plt.close(fig)
    logger.info(f"Chart saved: {path}")
    return path


# ─────────────────────────────────────────────
# Chart 01 – Products per category
# ─────────────────────────────────────────────

def chart_products_per_category(df: pd.DataFrame) -> str:
    counts = df["category"].value_counts()

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(counts.index, counts.values,
                   color=sns.color_palette(CHART_PALETTE, len(counts)))

    # Value labels inside bars
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 1, bar.get_y() + bar.get_height() / 2,
                f"{int(w)}", va="center", fontsize=9)

    ax.set_xlabel("Number of Products", fontsize=11)
    ax.set_title("📦 Product Count by Category", fontsize=14, fontweight="bold", pad=12)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)

    return _save(fig, "01_products_per_category.png")


# ─────────────────────────────────────────────
# Chart 02 – Price violin plot by category
# ─────────────────────────────────────────────

def chart_price_violin(df: pd.DataFrame) -> str:
    # Log-transform price to handle wide ranges
    df2 = df.copy()
    df2["log_price"] = np.log1p(df2["price_inr"])

    fig, ax = plt.subplots(figsize=(12, 6))
    sns.violinplot(
        data=df2, x="category", y="log_price",
        palette=CHART_PALETTE, inner="quartile", ax=ax, cut=0,
    )

    ax.set_xlabel("Category", fontsize=11)
    ax.set_ylabel("log₁₊(Price INR)", fontsize=11)
    ax.set_title("💰 Price Distribution by Category (log scale)", fontsize=14,
                 fontweight="bold", pad=12)
    ax.tick_params(axis="x", rotation=25)

    # Add median labels
    for i, cat in enumerate(df2["category"].cat.categories
                              if hasattr(df2["category"], "cat")
                              else df2["category"].unique()):
        med = df2[df2["category"] == cat]["log_price"].median()
        ax.text(i, med, f"  ₹{int(np.expm1(med)):,}", va="bottom",
                fontsize=7, color="navy")

    return _save(fig, "02_price_violin.png")


# ─────────────────────────────────────────────
# Chart 03 – Price box-plot
# ─────────────────────────────────────────────

def chart_price_boxplot(df: pd.DataFrame) -> str:
    df2 = df.copy()
    df2["log_price"] = np.log1p(df2["price_inr"])

    fig, ax = plt.subplots(figsize=(12, 6))
    cats = df2["category"].unique()
    data_per_cat = [df2[df2["category"] == c]["log_price"].dropna() for c in cats]

    bp = ax.boxplot(data_per_cat, patch_artist=True, notch=True,
                    medianprops=dict(color="black", linewidth=2))

    for patch, color in zip(bp["boxes"], sns.color_palette(CHART_PALETTE, len(cats))):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)

    ax.set_xticklabels(cats, rotation=25, ha="right", fontsize=9)
    ax.set_ylabel("log₁₊(Price INR)", fontsize=11)
    ax.set_title("📊 Price Box-Plot by Category (log scale)", fontsize=14,
                 fontweight="bold", pad=12)

    return _save(fig, "03_price_boxplot.png")


# ─────────────────────────────────────────────
# Chart 04 – Top cities
# ─────────────────────────────────────────────

def chart_top_cities(df: pd.DataFrame, n: int = TOP_N) -> str:
    if "city" not in df.columns:
        return ""

    top = df["city"].value_counts().head(n)

    fig, ax = plt.subplots(figsize=(10, 6))
    colors = sns.color_palette(CHART_PALETTE, len(top))
    bars = ax.barh(top.index, top.values, color=colors)

    for bar in bars:
        w = bar.get_width()
        ax.text(w + 0.3, bar.get_y() + bar.get_height() / 2,
                str(int(w)), va="center", fontsize=9)

    ax.set_xlabel("Product Listings", fontsize=11)
    ax.set_title(f"🏙️ Top {n} Supplier Cities", fontsize=14, fontweight="bold", pad=12)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)

    return _save(fig, "04_top_cities.png")


# ─────────────────────────────────────────────
# Chart 05 – Price band stacked bar
# ─────────────────────────────────────────────

def chart_price_band_stacked(df: pd.DataFrame) -> str:
    if "price_band" not in df.columns:
        return ""

    pivot = (
        df.groupby(["category", "price_band"], observed=True)
        .size()
        .unstack(fill_value=0)
    )

    fig, ax = plt.subplots(figsize=(12, 6))
    pivot.plot(kind="bar", stacked=True, ax=ax,
               colormap="tab20", edgecolor="white", linewidth=0.4)

    ax.set_xlabel("Category", fontsize=11)
    ax.set_ylabel("Product Count", fontsize=11)
    ax.set_title("💸 Price Band Distribution by Category", fontsize=14,
                 fontweight="bold", pad=12)
    ax.tick_params(axis="x", rotation=25)
    ax.legend(title="Price Band", bbox_to_anchor=(1.02, 1), loc="upper left",
              fontsize=8, title_fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)

    return _save(fig, "05_price_band_stacked.png")


# ─────────────────────────────────────────────
# Chart 06 – Rating histogram + KDE
# ─────────────────────────────────────────────

def chart_rating_histogram(df: pd.DataFrame) -> str:
    if "rating" not in df.columns:
        return ""

    fig, ax = plt.subplots(figsize=(10, 5))
    sns.histplot(df["rating"].dropna(), bins=20, kde=True,
                 color="#4C72B0", edgecolor="white", ax=ax)

    ax.axvline(df["rating"].mean(), color="crimson", linestyle="--",
               linewidth=1.5, label=f"Mean = {df['rating'].mean():.2f}")
    ax.axvline(df["rating"].median(), color="forestgreen", linestyle="-.",
               linewidth=1.5, label=f"Median = {df['rating'].median():.2f}")

    ax.set_xlabel("Supplier / Product Rating", fontsize=11)
    ax.set_ylabel("Count", fontsize=11)
    ax.set_title("⭐ Rating Distribution", fontsize=14, fontweight="bold", pad=12)
    ax.legend(fontsize=9)

    return _save(fig, "06_rating_histogram.png")


# ─────────────────────────────────────────────
# Chart 07 – Avg rating by category
# ─────────────────────────────────────────────

def chart_avg_rating_by_category(df: pd.DataFrame) -> str:
    if "rating" not in df.columns:
        return ""

    avg_rating = df.groupby("category", observed=True)["rating"].mean().sort_values()

    fig, ax = plt.subplots(figsize=(10, 5))
    colors = [
        "#2ecc71" if v >= 4.5 else "#f39c12" if v >= 4.0 else "#e74c3c"
        for v in avg_rating.values
    ]
    bars = ax.barh(avg_rating.index, avg_rating.values, color=colors)

    for bar in bars:
        w = bar.get_width()
        ax.text(w + 0.01, bar.get_y() + bar.get_height() / 2,
                f"{w:.2f}", va="center", fontsize=9)

    ax.set_xlim(0, 5.5)
    ax.axvline(4.0, color="gray", linestyle="--", linewidth=1, alpha=0.6)
    ax.set_xlabel("Average Rating (0–5)", fontsize=11)
    ax.set_title("⭐ Average Rating by Category", fontsize=14, fontweight="bold", pad=12)
    ax.spines[["top", "right"]].set_visible(False)

    return _save(fig, "07_avg_rating_by_category.png")


# ─────────────────────────────────────────────
# Chart 08 – Median MOQ by category
# ─────────────────────────────────────────────

def chart_moq_by_category(df: pd.DataFrame) -> str:
    if "moq" not in df.columns:
        return ""

    med_moq = (
        df.groupby("category", observed=True)["moq"]
        .median()
        .sort_values(ascending=False)
    )

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(med_moq.index, med_moq.values,
                  color=sns.color_palette(CHART_PALETTE, len(med_moq)))

    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.5,
                f"{int(h):,}", ha="center", fontsize=9)

    ax.set_ylabel("Median MOQ", fontsize=11)
    ax.set_title("📦 Median Minimum Order Quantity by Category", fontsize=14,
                 fontweight="bold", pad=12)
    ax.tick_params(axis="x", rotation=25)
    ax.spines[["top", "right"]].set_visible(False)

    return _save(fig, "08_moq_by_category.png")


# ─────────────────────────────────────────────
# Chart 09 – Price vs Rating scatter
# ─────────────────────────────────────────────

def chart_price_vs_rating(df: pd.DataFrame) -> str:
    if "price_inr" not in df.columns or "rating" not in df.columns:
        return ""

    df2 = df.dropna(subset=["price_inr", "rating"]).copy()
    df2["log_price"] = np.log1p(df2["price_inr"])

    fig, ax = plt.subplots(figsize=(11, 6))

    cats = df2["category"].unique()
    palette = dict(zip(cats, sns.color_palette(CHART_PALETTE, len(cats))))

    for cat in cats:
        sub = df2[df2["category"] == cat]
        ax.scatter(sub["log_price"], sub["rating"],
                   label=cat, alpha=0.6, s=30,
                   color=palette[cat], edgecolors="none")

    # Global regression line
    z = np.polyfit(df2["log_price"], df2["rating"], 1)
    p = np.poly1d(z)
    xs = np.linspace(df2["log_price"].min(), df2["log_price"].max(), 200)
    ax.plot(xs, p(xs), "k--", linewidth=1.5, label="Trend (OLS)")

    ax.set_xlabel("log₁₊(Price INR)", fontsize=11)
    ax.set_ylabel("Rating (0–5)", fontsize=11)
    ax.set_title("🔍 Price vs Rating (coloured by Category)", fontsize=14,
                 fontweight="bold", pad=12)
    ax.legend(fontsize=8, ncol=2, loc="lower right")

    return _save(fig, "09_price_vs_rating_scatter.png")


# ─────────────────────────────────────────────
# Chart 10 – Word cloud of product names
# ─────────────────────────────────────────────

def chart_keyword_wordcloud(df: pd.DataFrame) -> str:
    if not WORDCLOUD_AVAILABLE:
        logger.warning("wordcloud not installed – skipping chart 10")
        return ""

    text = " ".join(df["product_name"].dropna().tolist())

    wc = WordCloud(
        width=1200, height=600,
        background_color="white",
        colormap="tab20",
        max_words=150,
        collocations=False,
    ).generate(text)

    fig, ax = plt.subplots(figsize=(14, 7))
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    ax.set_title("🔤 Product Name Keyword Cloud", fontsize=16,
                 fontweight="bold", pad=12)

    return _save(fig, "10_keyword_wordcloud.png")


# ─────────────────────────────────────────────
# Chart 11 – Correlation heatmap
# ─────────────────────────────────────────────

def chart_correlation_heatmap(df: pd.DataFrame) -> str:
    numeric_cols = ["price_inr", "moq", "rating", "reviews_count", "name_word_count"]
    available = [c for c in numeric_cols if c in df.columns]
    if len(available) < 2:
        return ""

    corr = df[available].corr()

    fig, ax = plt.subplots(figsize=(8, 6))
    mask = np.triu(np.ones_like(corr, dtype=bool))   # upper triangle mask

    sns.heatmap(
        corr, mask=mask, annot=True, fmt=".2f",
        cmap="RdYlGn", center=0, vmin=-1, vmax=1,
        linewidths=0.5, ax=ax,
        annot_kws={"size": 10},
    )
    ax.set_title("🧮 Pearson Correlation Heatmap", fontsize=14,
                 fontweight="bold", pad=12)

    return _save(fig, "11_correlation_heatmap.png")


# ─────────────────────────────────────────────
# Chart 12 – Supplier concentration pie
# ─────────────────────────────────────────────

def chart_supplier_concentration(df: pd.DataFrame, n: int = 8) -> str:
    top = df["supplier_name"].value_counts().head(n)
    other_count = len(df) - top.sum()

    labels  = list(top.index) + ["All Others"]
    values  = list(top.values) + [other_count]
    colors  = sns.color_palette(CHART_PALETTE, len(labels))
    explode = [0.04] * len(labels)

    fig, ax = plt.subplots(figsize=(9, 7))
    wedges, texts, autotexts = ax.pie(
        values, labels=None, autopct="%1.1f%%",
        colors=colors, explode=explode,
        startangle=140, pctdistance=0.80,
    )
    for at in autotexts:
        at.set_fontsize(8)

    ax.legend(
        wedges, labels, title="Supplier",
        loc="upper left", bbox_to_anchor=(1, 0, 0.5, 1), fontsize=8,
    )
    ax.set_title("🏭 Supplier Concentration (Top Suppliers vs Others)",
                 fontsize=13, fontweight="bold", pad=12)

    return _save(fig, "12_supplier_concentration.png")


# ─────────────────────────────────────────────
# Chart 13 – Price band donut
# ─────────────────────────────────────────────

def chart_price_band_donut(df: pd.DataFrame) -> str:
    if "price_band" not in df.columns:
        return ""

    counts = df["price_band"].value_counts().sort_index()

    fig, ax = plt.subplots(figsize=(9, 7))
    wedges, texts, autotexts = ax.pie(
        counts.values,
        labels=counts.index,
        autopct="%1.1f%%",
        startangle=90,
        colors=sns.color_palette("Set3", len(counts)),
        wedgeprops=dict(width=0.5),   # donut
        pctdistance=0.75,
    )
    for at in autotexts:
        at.set_fontsize(9)

    ax.set_title("💰 Overall Price Band Share", fontsize=14,
                 fontweight="bold", pad=12)

    return _save(fig, "13_price_band_donut.png")


# ─────────────────────────────────────────────
# Master runner – generate ALL charts
# ─────────────────────────────────────────────

def generate_all_charts(df: pd.DataFrame) -> list[str]:
    """
    Call every chart function and return a list of file paths.
    Errors in individual charts are caught so the rest still run.
    """
    chart_functions = [
        chart_products_per_category,
        chart_price_violin,
        chart_price_boxplot,
        chart_top_cities,
        chart_price_band_stacked,
        chart_rating_histogram,
        chart_avg_rating_by_category,
        chart_moq_by_category,
        chart_price_vs_rating,
        chart_keyword_wordcloud,
        chart_correlation_heatmap,
        chart_supplier_concentration,
        chart_price_band_donut,
    ]

    paths = []
    for fn in chart_functions:
        try:
            path = fn(df)
            if path:
                paths.append(path)
        except Exception as exc:
            logger.error(f"Chart '{fn.__name__}' failed: {exc}", exc_info=True)

    logger.info(f"Generated {len(paths)} charts.")
    return paths
