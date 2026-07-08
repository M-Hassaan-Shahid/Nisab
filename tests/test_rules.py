import pytest

from app.core.rules import (
    GOLD_NISAB_GRAMS,
    SILVER_NISAB_GRAMS,
    MetalEntry,
    Rates,
    ZakatInputs,
    calculate,
)

# Round PKR-like rates keep expected values easy to verify by hand.
RATES = Rates(gold_per_gram=20000, silver_per_gram=250)
SILVER_THRESHOLD = SILVER_NISAB_GRAMS * 250      # 153,090
GOLD_THRESHOLD = GOLD_NISAB_GRAMS * 20000        # 1,749,600


def test_cash_above_silver_nisab():
    result = calculate(ZakatInputs(cash=200_000), RATES)
    assert result.meets_nisab
    assert result.zakat_due == pytest.approx(200_000 * 0.025)
    assert result.nisab_threshold == pytest.approx(SILVER_THRESHOLD)


def test_cash_below_nisab_owes_nothing():
    result = calculate(ZakatInputs(cash=100_000), RATES)
    assert not result.meets_nisab
    assert result.zakat_due == 0


def test_exactly_at_nisab_is_liable():
    result = calculate(ZakatInputs(cash=SILVER_THRESHOLD), RATES)
    assert result.meets_nisab  # 'meets or exceeds' per the rule


def test_gold_standard_higher_threshold():
    inputs = ZakatInputs(cash=500_000)
    silver_std = calculate(inputs, RATES, "silver")
    gold_std = calculate(inputs, RATES, "gold")
    assert silver_std.meets_nisab           # 500k ≥ 153k
    assert not gold_std.meets_nisab         # 500k < 1.75M
    assert gold_std.nisab_threshold == pytest.approx(GOLD_THRESHOLD)


def test_karat_conversion():
    # 120g of 22k = 110g pure = 2,200,000 → above silver nisab.
    inputs = ZakatInputs(gold=[MetalEntry(120, 22)])
    result = calculate(inputs, RATES)
    gold_item = next(li for li in result.line_items if li.label == "Gold")
    assert gold_item.amount == pytest.approx(110 * 20000)
    assert result.zakat_due == pytest.approx(110 * 20000 * 0.025)


def test_mixed_karat_entries():
    inputs = ZakatInputs(gold=[MetalEntry(24, 24), MetalEntry(24, 18)])
    result = calculate(inputs, RATES)
    gold_item = next(li for li in result.line_items if li.label == "Gold")
    assert gold_item.amount == pytest.approx((24 + 18) * 20000)


def test_liabilities_deducted():
    inputs = ZakatInputs(cash=300_000, liabilities=200_000)
    result = calculate(inputs, RATES)
    assert result.net_wealth == pytest.approx(100_000)
    assert not result.meets_nisab  # 100k < 153k after deduction


def test_all_categories_combined():
    inputs = ZakatInputs(
        cash=100_000,
        gold=[MetalEntry(10, 24)],          # 200,000
        silver_grams=100,                    # 25,000
        business_inventory=50_000,
        investments=75_000,
        receivables=25_000,
        liabilities=75_000,
    )
    result = calculate(inputs, RATES)
    assert result.gross_assets == pytest.approx(475_000)
    assert result.net_wealth == pytest.approx(400_000)
    assert result.zakat_due == pytest.approx(10_000)
    assert len(result.line_items) == 6


def test_negative_net_wealth():
    result = calculate(ZakatInputs(cash=10_000, liabilities=50_000), RATES)
    assert result.net_wealth < 0
    assert not result.meets_nisab
    assert result.zakat_due == 0


def test_zero_everything():
    result = calculate(ZakatInputs(), RATES)
    assert result.zakat_due == 0
    assert result.line_items == []


def test_validation_errors():
    with pytest.raises(ValueError):
        calculate(ZakatInputs(cash=-1), RATES)
    with pytest.raises(ValueError):
        calculate(ZakatInputs(gold=[MetalEntry(10, 23)]), RATES)  # bad karat
    with pytest.raises(ValueError):
        calculate(ZakatInputs(cash=1), Rates(0, 250))
    with pytest.raises(ValueError):
        calculate(ZakatInputs(cash=1), RATES, "platinum")


def test_serialization_rounds_money():
    d = calculate(ZakatInputs(cash=199_999.999), RATES).as_dict()
    assert d["zakat_due"] == round(199_999.999 * 0.025, 2)
    assert d["nisab_standard"] == "silver"
