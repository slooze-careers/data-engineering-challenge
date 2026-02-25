"""
scraper/__init__.py
────────────────────
Exposes the two concrete scrapers at the package level so
callers can simply write:

    from scraper import IndiaMartScraper, AlibabaScraper
"""

from scraper.indiamart_scraper import IndiaMartScraper
from scraper.alibaba_scraper   import AlibabaScraper

__all__ = ["IndiaMartScraper", "AlibabaScraper"]
