"""
=============================================================
  scraper/utils.py
  ─────────────────
  Shared helper functions used by ALL scraper modules:
    • Rotating user-agent selection
    • Polite sleep with jitter
    • Robust HTTP GET with retry + back-off
    • robots.txt checker
    • Data-cleaning utilities
    • Logger factory
=============================================================
"""

import time
import random
import logging
import re
import sys
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Pull settings from our central config
sys.path.insert(0, "..")
from config.settings import (
    USER_AGENTS,
    COMMON_HEADERS,
    REQUEST_TIMEOUT,
    MIN_DELAY_SECONDS,
    MAX_DELAY_SECONDS,
    MAX_RETRIES,
    BACKOFF_FACTOR,
)


# ─────────────────────────────────────────────
# Logger factory
# ─────────────────────────────────────────────

def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Create (or retrieve) a named logger that writes to stdout.
    All log messages include timestamp, module name, and level.
    """
    logger = logging.getLogger(name)

    # Only add a handler if the logger hasn't been configured yet
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        fmt = logging.Formatter(
            "%(asctime)s | %(name)-20s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)

    logger.setLevel(level)
    return logger


# ─────────────────────────────────────────────
# Rotating user-agent
# ─────────────────────────────────────────────

def random_user_agent() -> str:
    """Return a random User-Agent string from the configured pool."""
    return random.choice(USER_AGENTS)


# ─────────────────────────────────────────────
# Polite delay
# ─────────────────────────────────────────────

def polite_sleep(min_s: float = MIN_DELAY_SECONDS, max_s: float = MAX_DELAY_SECONDS):
    """
    Sleep for a random duration between min_s and max_s seconds.
    This mimics human browsing speed and reduces the chance of being rate-limited.
    """
    delay = random.uniform(min_s, max_s)
    time.sleep(delay)


# ─────────────────────────────────────────────
# Requests session with automatic retry
# ─────────────────────────────────────────────

def build_session() -> requests.Session:
    """
    Build a requests.Session with:
      - Automatic retry on 5xx / connection errors
      - Exponential back-off between retries
      - A random User-Agent and common browser headers
    """
    session = requests.Session()

    # Retry strategy: retry on these HTTP status codes and network errors
    retry_strategy = Retry(
        total=MAX_RETRIES,
        backoff_factor=BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "HEAD"],
        raise_on_status=False,
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    # Set headers (User-Agent will be refreshed per-request)
    session.headers.update(COMMON_HEADERS)
    return session


def safe_get(
    session: requests.Session,
    url: str,
    logger: logging.Logger,
    params: dict = None,
) -> requests.Response | None:
    """
    Perform a GET request with:
      - Fresh random User-Agent on every call
      - Configurable timeout
      - Error logging (no exception propagation – returns None on failure)

    Parameters
    ----------
    session : requests.Session   – reuse for connection pooling
    url     : str                – target URL
    logger  : logging.Logger     – caller's logger
    params  : dict               – optional query-string parameters

    Returns
    -------
    requests.Response or None
    """
    session.headers["User-Agent"] = random_user_agent()

    try:
        logger.debug(f"GET {url}")
        response = session.get(url, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response

    except requests.exceptions.HTTPError as exc:
        logger.warning(f"HTTP error {exc.response.status_code} for {url}")
    except requests.exceptions.ConnectionError:
        logger.warning(f"Connection error for {url}")
    except requests.exceptions.Timeout:
        logger.warning(f"Request timed out for {url}")
    except requests.exceptions.RequestException as exc:
        logger.warning(f"Unexpected request error: {exc}")

    return None


# ─────────────────────────────────────────────
# robots.txt compliance
# ─────────────────────────────────────────────

_robots_cache: dict[str, RobotFileParser] = {}


def can_fetch(url: str, user_agent: str = "*") -> bool:
    """
    Check if `url` is allowed by the site's robots.txt.

    Results are cached per domain so we only fetch robots.txt once
    per target site during a scraping run.
    """
    parsed = urlparse(url)
    domain = f"{parsed.scheme}://{parsed.netloc}"

    if domain not in _robots_cache:
        robots_url = urljoin(domain, "/robots.txt")
        parser = RobotFileParser()
        parser.set_url(robots_url)
        try:
            parser.read()
        except Exception:
            # If we can't read robots.txt, be conservative and allow
            pass
        _robots_cache[domain] = parser

    return _robots_cache[domain].can_fetch(user_agent, url)


# ─────────────────────────────────────────────
# Data-cleaning helpers
# ─────────────────────────────────────────────

def clean_text(text: str) -> str:
    """
    Strip extra whitespace, newlines, and non-printable characters.
    Returns an empty string if input is None.
    """
    if not text:
        return ""
    # Collapse all whitespace (tabs, newlines, multiple spaces)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_price(price_str: str) -> float | None:
    """
    Extract a numeric price from strings like:
      "₹1,200 / Piece", "INR 45,000", "$500 - $700", "Rs. 300"

    Returns the LOWER bound (first number found) as a float,
    or None if no numeric value can be found.
    """
    if not price_str:
        return None

    # Remove currency symbols and common separators
    cleaned = re.sub(r"[₹$£€¥,]", "", price_str)
    cleaned = re.sub(r"(?i)(INR|USD|EUR|GBP|RS\.?)", "", cleaned)

    # Find all numeric values (including decimals)
    numbers = re.findall(r"\d+(?:\.\d+)?", cleaned)

    if numbers:
        return float(numbers[0])   # return first (lowest) number
    return None


def parse_moq(moq_str: str) -> int | None:
    """
    Extract Minimum Order Quantity from strings like:
      "100 Pieces", "50 Units", "1 Set", "500 Kg"
    Returns integer or None.
    """
    if not moq_str:
        return None

    numbers = re.findall(r"\d+", moq_str)
    if numbers:
        return int(numbers[0])
    return None


def normalise_category(raw: str) -> str:
    """Title-case and strip category strings."""
    return clean_text(raw).title()


def extract_city(location_str: str) -> str:
    """
    From 'Mumbai, Maharashtra' return 'Mumbai'.
    Falls back to the full string if no comma present.
    """
    if not location_str:
        return "Unknown"
    parts = location_str.split(",")
    return clean_text(parts[0])
