"""
=============================================================
  scraper/base_scraper.py
  ────────────────────────
  Abstract base class that every site-specific scraper
  must inherit from.

  Responsibilities
  ────────────────
  • Holds a shared requests.Session
  • Enforces the interface  (scrape_category / scrape_all)
  • Provides the save_results() utility
  • Handles high-level logging
=============================================================
"""

import json
import os
import sys
from abc import ABC, abstractmethod
from datetime import datetime

sys.path.insert(0, "..")
from config.settings import DATA_RAW_DIR, RAW_JSON_FILENAME
from scraper.utils import build_session, get_logger


class BaseScraper(ABC):
    """
    Abstract base class for all marketplace scrapers.

    Subclasses MUST implement:
        scrape_category(category_name, category_slug, page) -> list[dict]

    Subclasses SHOULD NOT override:
        scrape_all()    – orchestrates category + pagination loop
        save_results()  – persists data to disk
    """

    def __init__(self, site_name: str):
        # Unique name for log messages and output files
        self.site_name = site_name

        # Single shared HTTP session (connection pool + retry logic)
        self.session = build_session()

        # Per-scraper logger
        self.logger = get_logger(f"scraper.{site_name}")

        # Accumulated results across all categories
        self.results: list[dict] = []

        self.logger.info(f"[{self.site_name}] Scraper initialised")

    # ─────────────────────────────────────────────
    # Interface methods (must be implemented)
    # ─────────────────────────────────────────────

    @abstractmethod
    def scrape_category(
        self,
        category_name: str,
        category_slug: str,
        page: int = 1,
    ) -> list[dict]:
        """
        Scrape ONE page of products for a given category.

        Parameters
        ----------
        category_name : str   – Human-readable label  (e.g. "Electronics")
        category_slug : str   – URL slug / search term
        page          : int   – Page number (1-indexed)

        Returns
        -------
        list[dict]  – Each dict is one product record.
                      Must contain at least:
                        product_name, price_inr, supplier_name,
                        location, category, moq, rating, source_url
        """
        raise NotImplementedError

    # ─────────────────────────────────────────────
    # Orchestration
    # ─────────────────────────────────────────────

    def scrape_all(
        self,
        categories: dict[str, str],
        max_pages: int = 3,
    ) -> list[dict]:
        """
        Loop over every category × page and aggregate results.

        Parameters
        ----------
        categories : dict  – {display_name: slug}
        max_pages  : int   – how many pages to scrape per category

        Returns
        -------
        list[dict]  – all collected product records
        """
        self.results = []   # reset before a fresh run

        for cat_name, cat_slug in categories.items():
            self.logger.info(
                f"[{self.site_name}] Starting category: '{cat_name}' (slug='{cat_slug}')"
            )

            for page in range(1, max_pages + 1):
                self.logger.info(
                    f"[{self.site_name}]   → Page {page}/{max_pages}"
                )

                try:
                    page_results = self.scrape_category(
                        category_name=cat_name,
                        category_slug=cat_slug,
                        page=page,
                    )

                    if not page_results:
                        # No more products – stop paginating this category
                        self.logger.info(
                            f"[{self.site_name}]   ✗ No results on page {page}; "
                            "stopping pagination for this category."
                        )
                        break

                    self.results.extend(page_results)
                    self.logger.info(
                        f"[{self.site_name}]   ✓ Collected {len(page_results)} products "
                        f"(total so far: {len(self.results)})"
                    )

                except Exception as exc:
                    # Catch-all so one bad page doesn't crash the whole run
                    self.logger.error(
                        f"[{self.site_name}] Unhandled error on "
                        f"category='{cat_name}' page={page}: {exc}",
                        exc_info=True,
                    )

        self.logger.info(
            f"[{self.site_name}] Scraping complete. "
            f"Total records: {len(self.results)}"
        )
        return self.results

    # ─────────────────────────────────────────────
    # Persistence
    # ─────────────────────────────────────────────

    def save_results(self, filename: str = RAW_JSON_FILENAME) -> str:
        """
        Persist self.results to a JSON file inside DATA_RAW_DIR.

        The file includes a metadata envelope:
          {
            "meta": { "site": ..., "scraped_at": ..., "total_records": ... },
            "products": [ ... ]
          }

        Returns
        -------
        str  – absolute path to the written file
        """
        os.makedirs(DATA_RAW_DIR, exist_ok=True)
        filepath = os.path.join(DATA_RAW_DIR, filename)

        payload = {
            "meta": {
                "site":          self.site_name,
                "scraped_at":    datetime.utcnow().isoformat() + "Z",
                "total_records": len(self.results),
            },
            "products": self.results,
        }

        with open(filepath, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

        self.logger.info(f"[{self.site_name}] Data saved → {filepath}")
        return filepath
