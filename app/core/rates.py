"""Gold/silver price lookup with caching and manual fallback.

Primary source: gold-api.com (free, keyless) — returns USD per troy
ounce; we convert to per-gram in the requested currency using a USD
exchange rate from the free frankfurter.app API. Both results are
cached on disk for 24 hours. When everything fails the API reports
rates as unavailable and the UI asks the user to enter local rates —
which many users prefer anyway, since local bullion prices differ.
"""
import json
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

TROY_OUNCE_GRAMS = 31.1034768
CACHE_TTL_S = 24 * 3600
CACHE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "rates_cache.json"

GOLD_URL = "https://api.gold-api.com/price/XAU"
SILVER_URL = "https://api.gold-api.com/price/XAG"
# open.er-api.com: free, keyless, and covers PKR (frankfurter is ECB-only).
FX_URL = "https://open.er-api.com/v6/latest/USD"


@dataclass
class LiveRates:
    gold_per_gram: float
    silver_per_gram: float
    currency: str
    fetched_at: float
    source: str  # "live" | "cache"

    def as_dict(self) -> dict:
        return {
            "gold_per_gram": round(self.gold_per_gram, 2),
            "silver_per_gram": round(self.silver_per_gram, 2),
            "currency": self.currency,
            "fetched_at": self.fetched_at,
            "source": self.source,
        }


class RatesUnavailable(RuntimeError):
    """No live rates and no fresh cache — the user must enter rates."""


def _read_cache(currency: str) -> LiveRates | None:
    try:
        data = json.loads(CACHE_PATH.read_text())
        entry = data.get(currency)
        if entry and time.time() - entry["fetched_at"] < CACHE_TTL_S:
            return LiveRates(**entry, currency=currency, source="cache")
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def _write_cache(rates: LiveRates) -> None:
    try:
        data = {}
        if CACHE_PATH.is_file():
            try:
                data = json.loads(CACHE_PATH.read_text())
            except ValueError:
                data = {}  # corrupt cache — rebuild it
        data[rates.currency] = {
            "gold_per_gram": rates.gold_per_gram,
            "silver_per_gram": rates.silver_per_gram,
            "fetched_at": rates.fetched_at,
        }
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(data))
    except OSError:
        pass  # caching is best-effort


def _fetch_usd_price(client: httpx.Client, url: str) -> float:
    resp = client.get(url, timeout=8)
    resp.raise_for_status()
    price = float(resp.json()["price"])
    if price <= 0:
        raise ValueError("non-positive metal price")
    return price


def _fetch_fx(client: httpx.Client, currency: str) -> float:
    if currency == "USD":
        return 1.0
    resp = client.get(FX_URL, timeout=8)
    resp.raise_for_status()
    rate = float(resp.json()["rates"][currency])
    if rate <= 0:
        raise ValueError("non-positive fx rate")
    return rate


def get_rates(currency: str = "PKR", client: httpx.Client | None = None) -> LiveRates:
    """Live rates in ``currency`` per gram, with 24h disk cache."""
    currency = currency.upper()
    cached = _read_cache(currency)
    if cached:
        return cached

    own_client = client is None
    client = client or httpx.Client()
    try:
        gold_oz_usd = _fetch_usd_price(client, GOLD_URL)
        silver_oz_usd = _fetch_usd_price(client, SILVER_URL)
        fx = _fetch_fx(client, currency)
    except Exception as exc:
        raise RatesUnavailable(
            "Live gold/silver rates are unavailable right now — enter your "
            "local per-gram rates manually."
        ) from exc
    finally:
        if own_client:
            client.close()

    rates = LiveRates(
        gold_per_gram=gold_oz_usd / TROY_OUNCE_GRAMS * fx,
        silver_per_gram=silver_oz_usd / TROY_OUNCE_GRAMS * fx,
        currency=currency,
        fetched_at=time.time(),
        source="live",
    )
    _write_cache(rates)
    return rates
