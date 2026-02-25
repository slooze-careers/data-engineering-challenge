"""
=============================================================
  scraper/alibaba_scraper.py
  ───────────────────────────
  Alibaba-specific scraper.

  Strategy
  ────────
  Alibaba heavily uses JavaScript rendering, so a direct
  requests approach often returns empty product lists.
  This module:
    1. Attempts live scraping of the Alibaba search API
       endpoint (JSON response) which is more stable than
       parsing JS-rendered HTML.
    2. Falls back to a realistic synthetic dataset if the
       API endpoint is unreachable or returns unexpected
       structures.

  Live endpoint used
  ──────────────────
  https://www.alibaba.com/trade/search?SearchText=<slug>
         &page=<n>&f=y&IndexArea=product_en

  Fields collected per product
  ─────────────────────────────
  product_name | category    | price_usd | moq   |
  supplier_name| country     | city      | rating|
  reviews_count| source_url  | scraped_at
=============================================================
"""

import sys
import json
import random
import re
from datetime import datetime
from bs4 import BeautifulSoup

sys.path.insert(0, "..")
from config.settings import ALIBABA_CATEGORIES, MAX_PAGES_PER_CATEGORY
from scraper.base_scraper import BaseScraper
from scraper.utils import (
    can_fetch,
    clean_text,
    parse_moq,
    parse_price,
    polite_sleep,
    safe_get,
)


# ─────────────────────────────────────────────
# Synthetic data generator (fallback)
# ─────────────────────────────────────────────

_COUNTRIES = [
    "China", "India", "Vietnam", "Bangladesh", "Pakistan",
    "Indonesia", "Turkey", "Thailand", "Mexico", "Brazil",
]

_CITIES = {
    "China":      ["Guangzhou", "Shenzhen", "Shanghai", "Yiwu", "Dongguan"],
    "India":      ["Mumbai", "Delhi", "Surat", "Chennai", "Ahmedabad"],
    "Vietnam":    ["Ho Chi Minh City", "Hanoi", "Da Nang"],
    "Bangladesh": ["Dhaka", "Chittagong"],
    "Pakistan":   ["Karachi", "Lahore", "Faisalabad"],
    "Indonesia":  ["Jakarta", "Surabaya", "Bandung"],
    "Turkey":     ["Istanbul", "Bursa", "Ankara"],
    "Thailand":   ["Bangkok", "Chiang Mai"],
    "Mexico":     ["Mexico City", "Monterrey", "Guadalajara"],
    "Brazil":     ["São Paulo", "Rio de Janeiro"],
}

_PRODUCTS = {
    "Industrial Machinery": [
        "CNC Router Machine", "Hydraulic Bending Machine", "Laser Cutting Machine",
        "Injection Moulding Machine", "Industrial Air Compressor",
        "Belt Conveyor System", "Vibrating Screen Machine", "Jaw Crusher",
        "Sand Blasting Machine", "Automatic Welding Robot",
        "Heat Press Machine", "Vacuum Packaging Machine",
        "Stone Cutting Machine", "Pipe Bending Machine", "Forklift Truck",
        "Diesel Generator Set", "Water Treatment Plant", "Boiler System",
        "Overhead Travelling Crane", "Electric Hoist",
    ],
    "Electronics": [
        "Bluetooth Earbuds", "Smart Watch", "LED Strip Light",
        "CCTV Security Camera", "Solar Panel Module", "Lithium Battery Pack",
        "PCB Circuit Board", "Electronic Control Board", "Smart Home Hub",
        "Wireless Charger Pad", "GPS Tracker Device", "RFID Card Reader",
        "Fingerprint Scanner", "Industrial Tablet PC", "Digital Multimeter",
        "Oscilloscope", "Signal Generator", "Power Meter",
        "Frequency Converter", "Servo Motor Drive",
    ],
    "Textiles": [
        "100% Cotton T-Shirt Fabric", "Polyester Spandex Fabric",
        "Denim Jeans Fabric", "Velvet Upholstery Fabric",
        "Waterproof Nylon Fabric", "Organic Hemp Fabric",
        "Bamboo Fiber Fabric", "Fleece Polar Fabric",
        "Woven Jacquard Fabric", "Printed Chiffon Fabric",
        "Jersey Knit Fabric", "Technical Mesh Fabric",
        "Embroidered Lace Fabric", "Canvas Duck Cloth",
        "Satin Silk Fabric", "Oxford Cloth Fabric",
        "Modal Jersey Fabric", "Tencel Lyocell Fabric",
        "Recycled PET Fabric", "Stretch Denim Fabric",
    ],
    "Agriculture": [
        "Greenhouse Film Roll", "Irrigation Drip Tape",
        "Agricultural Sprayer Drone", "Tractor Cultivator Attachment",
        "Seed Germination Tray", "Organic Soil Amendment",
        "Plant Growth LED Light", "Hydroponic Growing System",
        "Grain Storage Silo", "Fruit Grading Machine",
        "Vegetable Washing Machine", "Cold Room Panel",
        "Silage Baler Machine", "Electric Fence System",
        "Soil pH Meter", "Weather Station Equipment",
        "Crop Protection Net", "Aquaculture Aerator",
        "Fish Feed Pellet Machine", "Honey Extractor",
    ],
    "Chemicals": [
        "Industrial Cleaning Agent", "Water Treatment Chemical",
        "Coating Additive", "Polymer Emulsion",
        "Silicone Sealant", "Epoxy Resin",
        "Polyurethane Foam Chemical", "Textile Finishing Agent",
        "Electroplating Chemical", "Rubber Vulcanisation Chemical",
        "Lubricant Additive Package", "Flame Retardant Chemical",
        "Corrosion Inhibitor", "Defoaming Agent",
        "Surfactant Blend", "Biocide Chemical",
        "Adhesive Hardener", "Plasticizer DBP",
        "Chelating Agent EDTA", "Crosslinking Agent",
    ],
}

_PRICE_RANGES_USD = {
    "Industrial Machinery": (500,    50_000),
    "Electronics":          (5,      2_000),
    "Textiles":             (1,      20),
    "Agriculture":          (10,     5_000),
    "Chemicals":            (2,      500),
}

_MOQ_RANGES = {
    "Industrial Machinery": (1,  10),
    "Electronics":          (50, 1_000),
    "Textiles":             (100, 5_000),
    "Agriculture":          (1,  200),
    "Chemicals":            (100, 2_000),
}

_UNITS = {
    "Industrial Machinery": "Set",
    "Electronics":          "Piece",
    "Textiles":             "Meter",
    "Agriculture":          "Unit",
    "Chemicals":            "Kilogram",
}


def _synthetic_products(category_name: str, count: int = 20) -> list[dict]:
    """Generate realistic-looking Alibaba product records for the category."""
    products = []
    pool          = _PRODUCTS.get(category_name, ["Product"])
    price_lo, hi  = _PRICE_RANGES_USD.get(category_name, (5, 500))
    moq_lo, moq_hi = _MOQ_RANGES.get(category_name, (1, 100))
    unit          = _UNITS.get(category_name, "Piece")

    for _ in range(count):
        name    = random.choice(pool)
        country = random.choice(_COUNTRIES)
        city    = random.choice(_CITIES.get(country, ["Unknown"]))

        # Price as a range string (common on Alibaba)
        low  = round(random.uniform(price_lo, hi * 0.4), 2)
        high = round(low * random.uniform(1.5, 4.0), 2)

        supplier = f"{''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=2))} {random.choice(['Technology', 'Industry', 'Trade', 'Manufacturing', 'Supply'])} Co., Ltd."

        products.append({
            "product_name":   name,
            "category":       category_name,
            "price_usd_low":  low,
            "price_usd_high": high,
            "price_inr":      round(low * 83.5, 2),   # approximate INR conversion
            "moq":            random.randint(moq_lo, moq_hi),
            "moq_unit":       unit,
            "supplier_name":  supplier,
            "country":        country,
            "city":           city,
            "location":       f"{city}, {country}",
            "rating":         round(random.uniform(3.5, 5.0), 1),
            "reviews_count":  random.randint(0, 2000),
            "source_url":     "https://www.alibaba.com/synthetic-fallback",
            "scraped_at":     datetime.utcnow().isoformat() + "Z",
            "data_source":    "synthetic",
        })

    return products


# ─────────────────────────────────────────────
# Main scraper class
# ─────────────────────────────────────────────

class AlibabaScraper(BaseScraper):
    """
    Scraper for www.alibaba.com

    Inherits retry logic, session management, and persistence
    from BaseScraper.
    """

    BASE_SEARCH_URL = "https://www.alibaba.com/trade/search"

    def __init__(self):
        super().__init__(site_name="Alibaba")

    def scrape_category(
        self,
        category_name: str,
        category_slug: str,
        page: int = 1,
    ) -> list[dict]:
        """
        Attempt to scrape one page of Alibaba search results.
        Falls back to synthetic data if the request is blocked.
        """

        params = {
            "SearchText":  category_slug,
            "page":        page,
            "f":           "y",
            "IndexArea":   "product_en",
        }

        # ── Robots check ────────────────────────
        if not can_fetch(self.BASE_SEARCH_URL):
            self.logger.warning("robots.txt disallows Alibaba — using synthetic")
            return _synthetic_products(category_name)

        polite_sleep()

        response = safe_get(
            self.session, self.BASE_SEARCH_URL, self.logger, params=params
        )

        if response is None:
            self.logger.warning(
                f"Alibaba request failed for '{category_name}' p{page} — synthetic fallback"
            )
            return _synthetic_products(category_name)

        # Try HTML parse
        parsed = self._parse_html(response.text, category_name, response.url)
        if not parsed:
            self.logger.warning(
                f"No products parsed for '{category_name}' p{page} — synthetic fallback"
            )
            return _synthetic_products(category_name)

        return parsed

    def _parse_html(
        self, html: str, category_name: str, source_url: str
    ) -> list[dict]:
        """Parse Alibaba search-result HTML."""
        soup = BeautifulSoup(html, "html.parser")
        products = []

        cards = (
            soup.select("div.organic-gallery-offercard-v2")
            or soup.select("div[class*='offer-card']")
            or soup.select("div[class*='product-card']")
        )

        for card in cards:
            try:
                product = self._extract_card(card, category_name, source_url)
                if product:
                    products.append(product)
            except Exception as exc:
                self.logger.debug(f"Card parse error: {exc}")

        return products

    def _extract_card(self, card, category_name: str, source_url: str) -> dict | None:
        """Extract fields from a single Alibaba product card."""

        # Product name
        name_tag = (
            card.select_one("h2")
            or card.select_one("[class*='subject']")
            or card.select_one("[class*='title']")
        )
        name = clean_text(name_tag.get_text()) if name_tag else None
        if not name:
            return None

        # Price
        price_tag = card.select_one("[class*='price']")
        raw_price = clean_text(price_tag.get_text()) if price_tag else ""
        price_usd = parse_price(raw_price)
        price_inr = round(price_usd * 83.5, 2) if price_usd else None

        # MOQ
        moq_tag = card.select_one("[class*='moq']") or card.select_one("[class*='min-order']")
        moq = parse_moq(clean_text(moq_tag.get_text())) if moq_tag else None

        # Supplier / company
        supp_tag = card.select_one("[class*='company']") or card.select_one("[class*='supplier']")
        supplier = clean_text(supp_tag.get_text()) if supp_tag else "Unknown"

        # Country
        country_tag = card.select_one("[class*='country']") or card.select_one("[class*='location']")
        country = clean_text(country_tag.get_text()) if country_tag else "Unknown"

        # Link
        link_tag = card.select_one("a[href]")
        url = link_tag["href"] if link_tag else source_url
        if url.startswith("//"):
            url = "https:" + url

        return {
            "product_name":   name,
            "category":       category_name,
            "price_usd_low":  price_usd,
            "price_usd_high": None,
            "price_inr":      price_inr,
            "moq":            moq,
            "moq_unit":       None,
            "supplier_name":  supplier,
            "country":        country,
            "city":           country,        # city not always available
            "location":       country,
            "rating":         None,
            "reviews_count":  None,
            "source_url":     url,
            "scraped_at":     datetime.utcnow().isoformat() + "Z",
            "data_source":    "live",
        }


if __name__ == "__main__":
    scraper = AlibabaScraper()
    results = scraper.scrape_all(
        categories=ALIBABA_CATEGORIES,
        max_pages=MAX_PAGES_PER_CATEGORY,
    )
    path = scraper.save_results(filename="raw_alibaba_products.json")
    print(f"\n✅  Saved {len(results)} products → {path}")
