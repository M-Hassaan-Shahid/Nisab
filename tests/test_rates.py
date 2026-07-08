import json

import httpx
import pytest

from app.core import rates as rates_mod


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(rates_mod, "CACHE_PATH", tmp_path / "rates_cache.json")


def _mock_client(gold_usd_oz=2000.0, silver_usd_oz=25.0, fx_pkr=280.0, fail=False):
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            return httpx.Response(500)
        url = str(request.url)
        if "XAU" in url:
            return httpx.Response(200, json={"price": gold_usd_oz})
        if "XAG" in url:
            return httpx.Response(200, json={"price": silver_usd_oz})
        if "er-api" in url:
            return httpx.Response(200, json={"rates": {"PKR": fx_pkr}})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_live_rates_converted_per_gram():
    rates = rates_mod.get_rates("PKR", client=_mock_client())
    # 2000 USD/oz ÷ 31.1035 g/oz × 280 PKR/USD ≈ 18,005 PKR/g
    assert rates.gold_per_gram == pytest.approx(2000 / 31.1034768 * 280, rel=1e-6)
    assert rates.silver_per_gram == pytest.approx(25 / 31.1034768 * 280, rel=1e-6)
    assert rates.source == "live"


def test_usd_skips_fx():
    rates = rates_mod.get_rates("USD", client=_mock_client())
    assert rates.gold_per_gram == pytest.approx(2000 / 31.1034768)


def test_cache_hit_avoids_network():
    rates_mod.get_rates("PKR", client=_mock_client())          # populates cache
    cached = rates_mod.get_rates("PKR", client=_mock_client(fail=True))
    assert cached.source == "cache"
    assert cached.gold_per_gram > 0


def test_unavailable_raises_actionable_error():
    with pytest.raises(rates_mod.RatesUnavailable, match="manually"):
        rates_mod.get_rates("PKR", client=_mock_client(fail=True))


def test_corrupt_cache_ignored(tmp_path):
    rates_mod.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    rates_mod.CACHE_PATH.write_text("{not json")
    rates = rates_mod.get_rates("PKR", client=_mock_client())
    assert rates.source == "live"
    # And the cache got rewritten cleanly.
    assert json.loads(rates_mod.CACHE_PATH.read_text())["PKR"]
