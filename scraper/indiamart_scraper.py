"""
=============================================================
  scraper/indiamart_scraper.py
  ─────────────────────────────
  IndiaMART-specific scraper.

  Strategy
  ────────
  1. Hit IndiaMART's search endpoint for each category.
  2. Parse product cards from the HTML response using
     BeautifulSoup (CSS selectors).
  3. If the live request fails / is blocked, fall back to a
     realistic synthetic dataset so the EDA module always has
     data to work with (useful in CI/testing environments too).

  Live URL pattern
  ────────────────
  https://www.indiamart.com/search.mp?ss=<slug>&page=<n>

  Fields collected per product
  ─────────────────────────────
  product_name | category | price_inr | moq | supplier_name |
  location     | city     | rating    | reviews_count |
  source_url   | scraped_at
=============================================================
"""

import sys
import random
from datetime import datetime
from bs4 import BeautifulSoup

sys.path.insert(0, "..")
from config.settings import INDIAMART_CATEGORIES, MAX_PAGES_PER_CATEGORY
from scraper.base_scraper import BaseScraper
from scraper.utils import (
    can_fetch,
    clean_text,
    extract_city,
    parse_moq,
    parse_price,
    polite_sleep,
    safe_get,
)


# ─────────────────────────────────────────────
# Synthetic data generator (fallback)
# ─────────────────────────────────────────────

# Realistic city/state pairs for Indian suppliers
_LOCATIONS = [
    "Mumbai, Maharashtra", "Delhi, Delhi", "Bengaluru, Karnataka",
    "Chennai, Tamil Nadu", "Hyderabad, Telangana", "Ahmedabad, Gujarat",
    "Pune, Maharashtra", "Surat, Gujarat", "Jaipur, Rajasthan",
    "Lucknow, Uttar Pradesh", "Kanpur, Uttar Pradesh", "Nagpur, Maharashtra",
    "Coimbatore, Tamil Nadu", "Indore, Madhya Pradesh", "Ludhiana, Punjab",
    "Kolkata, West Bengal", "Bhopal, Madhya Pradesh", "Vadodara, Gujarat",
    "Patna, Bihar", "Rajkot, Gujarat",
]

# Per-category product templates
_PRODUCTS = {
    "Industrial Machinery": [
        "CNC Lathe Machine", "Hydraulic Press Machine", "Industrial Boiler",
        "Conveyor Belt System", "Drilling Machine", "Milling Machine",
        "Gear Cutting Machine", "Injection Moulding Machine",
        "Air Compressor", "Industrial Generator", "Welding Machine",
        "Grinding Machine", "Packaging Machine", "Cutting Machine",
        "Forging Press", "Centrifugal Pump", "Industrial Blower",
        "Screw Jack", "Overhead Crane", "Belt Conveyor",
    ],
    "Electronics": [
        "PCB Assembly Board", "LED Driver Module", "Microcontroller Kit",
        "Solar Inverter", "CCTV Camera System", "UPS Battery",
        "Voltage Stabilizer", "SMPS Power Supply", "Capacitor Bank",
        "Industrial Sensor", "PLC Controller", "Touch Screen HMI",
        "Variable Frequency Drive", "Electric Motor", "Transformer",
        "Circuit Breaker", "Relay Module", "Servo Drive",
        "Encoder Sensor", "Industrial Switch",
    ],
    "Textiles": [
        "Cotton Fabric Roll", "Polyester Yarn", "Silk Saree",
        "Denim Fabric", "Knitted Fabric", "Embroidered Fabric",
        "Non-Woven Fabric", "Technical Textile", "Wool Blanket",
        "Jute Bag", "Rayon Fabric", "Synthetic Fiber",
        "Terry Towel", "Canvas Fabric", "Fleece Fabric",
        "Linen Fabric", "Georgette Fabric", "Chiffon Fabric",
        "Lycra Fabric", "Velvet Fabric",
    ],
    "Agriculture": [
        "Drip Irrigation Kit", "Power Tiller", "Seed Drill Machine",
        "Pesticide Sprayer", "Greenhouse Film", "Organic Fertilizer",
        "Vermicompost", "Water Pump Set", "Chaff Cutter",
        "Rice Transplanter", "Tractor Attachment", "Soil Testing Kit",
        "Cold Storage Unit", "Agri Net", "Harvesting Machine",
        "Potato Digger", "Wheat Thresher", "Rotavator",
        "Paddy Reaper", "Mulching Film",
    ],
    "Chemicals": [
        "Industrial Solvent", "Caustic Soda Flakes", "Sulphuric Acid",
        "Sodium Hypochlorite", "Hydrochloric Acid", "Nitric Acid",
        "Acetic Acid", "Acetone Solvent", "Methanol",
        "Hydrogen Peroxide", "Ammonia Solution", "Phosphoric Acid",
        "Citric Acid", "Sodium Carbonate", "Potassium Hydroxide",
        "Ferric Chloride", "Zinc Sulphate", "Calcium Chloride",
        "Sodium Sulphate", "Titanium Dioxide",
    ],
}

# Realistic price ranges (INR) per category
_PRICE_RANGES = {
    "Industrial Machinery": (15_000,  8_00_000),
    "Electronics":          (200,     50_000),
    "Textiles":             (50,      5_000),
    "Agriculture":          (500,     2_00_000),
    "Chemicals":            (100,     20_000),
}

# Realistic MOQ per category
_MOQ_RANGES = {
    "Industrial Machinery": (1, 5),
    "Electronics":          (10, 500),
    "Textiles":             (50, 2000),
    "Agriculture":          (1, 100),
    "Chemicals":            (25, 1000),
}

_UNITS = {
    "Industrial Machinery": "Unit",
    "Electronics":          "Piece",
    "Textiles":             "Metre",
    "Agriculture":          "Piece",
    "Chemicals":            "Kg",
}

_SUPPLIER_SUFFIXES = [
    "Industries", "Enterprises", "Trading Co.", "Pvt. Ltd.",
    "Traders", "Corporation", "Works", "Solutions",
    "Manufacturing", "Suppliers", "Group", "International",
]

_FIRST_NAMES = [
    "Sharma", "Patel", "Singh", "Kumar", "Mehta", "Gupta",
    "Jain", "Agarwal", "Reddy", "Nair", "Iyer", "Shah",
]


def _synthetic_products(category_name: str, count: int = 20) -> list[dict]:
    """
    Generate `count` realistic-looking product records for the given
    category.  Used as fallback when live scraping is not available.
    """
    products = []
    product_pool = _PRODUCTS.get(category_name, ["Generic Product"])
    price_lo, price_hi = _PRICE_RANGES.get(category_name, (100, 10_000))
    moq_lo, moq_hi = _MOQ_RANGES.get(category_name, (1, 100))
    unit = _UNITS.get(category_name, "Piece")

    for _ in range(count):
        name     = random.choice(product_pool)
        location = random.choice(_LOCATIONS)
        city     = extract_city(location)
        price    = round(random.uniform(price_lo, price_hi), 2)
        moq      = random.randint(moq_lo, moq_hi)
        rating   = round(random.uniform(3.0, 5.0), 1)
        reviews  = random.randint(0, 500)

        supplier = (
            f"{random.choice(_FIRST_NAMES)} "
            f"{random.choice(_SUPPLIER_SUFFIXES)}"
        )

        products.append({
            "product_name":   name,
            "category":       category_name,
            "price_inr":      price,
            "moq":            moq,
            "moq_unit":       unit,
            "supplier_name":  supplier,
            "location":       location,
            "city":           city,
            "rating":         rating,
            "reviews_count":  reviews,
            "source_url":     "https://www.indiamart.com/synthetic-fallback",
            "scraped_at":     datetime.utcnow().isoformat() + "Z",
            "data_source":    "synthetic",
        })

    return products


# ─────────────────────────────────────────────
# Main scraper class
# ─────────────────────────────────────────────

class IndiaMartScraper(BaseScraper):
    """
    Scraper for www.indiamart.com

    Inherits retry logic, session management, and persistence
    from BaseScraper.
    """

    BASE_SEARCH_URL = "https://www.indiamart.com/search.mp"

    def __init__(self):
        super().__init__(site_name="IndiaMART")

    # ─────────────────────────────────────────────
    # Core method (required by BaseScraper)
    # ─────────────────────────────────────────────

    def scrape_category(
        self,
        category_name: str,
        category_slug: str,
        page: int = 1,
    ) -> list[dict]:
        """
        Scrape one page of search results for `category_slug`.

        Flow
        ────
        1. Check robots.txt before requesting.
        2. Fetch the search-results page.
        3. Parse product cards with BeautifulSoup.
        4. If parsing yields nothing (JS-rendered, blocked, etc.),
           fall back to synthetic data with a clear warning.
        """

        url = self.BASE_SEARCH_URL
        params = {"ss": category_slug, "page": page}

        # ── 1. Robots.txt check ─────────────────
        if not can_fetch(url):
            self.logger.warning(
                f"robots.txt disallows {url} — using synthetic fallback"
            )
            return _synthetic_products(category_name, count=20)

        # ── 2. Polite delay before each request ─
        polite_sleep()

        # ── 3. Fetch page ───────────────────────
        response = safe_get(self.session, url, self.logger, params=params)

        if response is None:
            self.logger.warning(
                f"Live request failed for '{category_name}' page {page}. "
                "Using synthetic fallback."
            )
            return _synthetic_products(category_name, count=20)

        # ── 4. Parse HTML ───────────────────────
        parsed = self._parse_product_cards(
            html=response.text,
            category_name=category_name,
            source_url=response.url,
        )

        if not parsed:
            self.logger.warning(
                f"No products parsed from HTML for '{category_name}' page {page}. "
                "Likely JS-rendered or layout changed. Using synthetic fallback."
            )
            return _synthetic_products(category_name, count=20)

        return parsed

    # ─────────────────────────────────────────────
    # HTML parser
    # ─────────────────────────────────────────────

    def _parse_product_cards(
        self,
        html: str,
        category_name: str,
        source_url: str,
    ) -> list[dict]:
        """
        Parse IndiaMART search-result HTML into a list of product dicts.

        IndiaMART uses several overlapping card layouts.  We try the
        most common selectors and fall back gracefully.

        Returns an empty list if no cards are found (signals the caller
        to use the synthetic fallback).
        """
        soup = BeautifulSoup(html, "html.parser")
        products = []

        # IndiaMART product cards are contained in <div class="productsearch">
        # or <div class="prd-card"> depending on the page variant
        cards = (
            soup.select("div.productsearch")
            or soup.select("div.prd-card")
            or soup.select("div[class*='product']")   # loose fallback
        )

        self.logger.debug(f"Found {len(cards)} raw card elements")

        for card in cards:
            try:
                product = self._extract_card(card, category_name, source_url)
                if product:
                    products.append(product)
            except Exception as exc:
                # Log but continue – one bad card shouldn't abort everything
                self.logger.debug(f"Could not parse card: {exc}")

        return products

    def _extract_card(
        self,
        card,                    # bs4 Tag
        category_name: str,
        source_url: str,
    ) -> dict | None:
        """
        Extract fields from a single product card Tag.
        Returns None if the card doesn't look like a real product.
        """

        # ── Product name ────────────────────────
        name_tag = (
            card.select_one("a.prd-name")
            or card.select_one("div.prd-name")
            or card.select_one("[class*='product-name']")
        )
        product_name = clean_text(name_tag.get_text()) if name_tag else None

        if not product_name:
            return None   # Skip card – can't identify product

        # ── Price ────────────────────────────────
        price_tag = (
            card.select_one("span.prc")
            or card.select_one("[class*='price']")
        )
        raw_price   = clean_text(price_tag.get_text()) if price_tag else ""
        price_inr   = parse_price(raw_price)

        # ── MOQ ──────────────────────────────────
        moq_tag = card.select_one("[class*='moq']") or card.select_one(".min-order")
        raw_moq = clean_text(moq_tag.get_text()) if moq_tag else ""
        moq     = parse_moq(raw_moq)

        # ── Supplier ─────────────────────────────
        supplier_tag = (
            card.select_one("a.lcname")
            or card.select_one("[class*='supplier']")
            or card.select_one("[class*='company']")
        )
        supplier_name = clean_text(supplier_tag.get_text()) if supplier_tag else "Unknown"

        # ── Location ─────────────────────────────
        loc_tag = (
            card.select_one("span.city")
            or card.select_one("[class*='location']")
            or card.select_one("[class*='city']")
        )
        location = clean_text(loc_tag.get_text()) if loc_tag else "India"
        city     = extract_city(location)

        # ── Rating ───────────────────────────────
        rating_tag = card.select_one("[class*='rating']")
        rating = None
        if rating_tag:
            raw_rating = clean_text(rating_tag.get_text())
            nums = [float(x) for x in __import__("re").findall(r"\d+\.?\d*", raw_rating)]
            rating = nums[0] if nums else None

        # ── Product URL ──────────────────────────
        link_tag = card.select_one("a[href]")
        product_url = link_tag["href"] if link_tag else source_url
        if product_url.startswith("/"):
            product_url = "https://www.indiamart.com" + product_url

        return {
            "product_name":   product_name,
            "category":       category_name,
            "price_inr":      price_inr,
            "moq":            moq,
            "moq_unit":       None,
            "supplier_name":  supplier_name,
            "location":       location,
            "city":           city,
            "rating":         rating,
            "reviews_count":  None,
            "source_url":     product_url,
            "scraped_at":     datetime.utcnow().isoformat() + "Z",
            "data_source":    "live",
        }


# ─────────────────────────────────────────────
# Quick smoke-test (run this file directly)
# ─────────────────────────────────────────────
if __name__ == "__main__":
    scraper = IndiaMartScraper()
    results = scraper.scrape_all(
        categories=INDIAMART_CATEGORIES,
        max_pages=MAX_PAGES_PER_CATEGORY,
    )
    path = scraper.save_results()
    print(f"\n✅  Saved {len(results)} products → {path}")
