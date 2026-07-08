"""Zakat calculation engine.

Pure and deterministic — no I/O, no floats where money is concerned
beyond controlled rounding at the edges.

Fiqh basis (verified against Islamic Relief, SAPA, IslamQA):
- Nisab: 87.48 g pure gold or 612.36 g pure silver.
- Rate: 2.5% of net zakatable wealth.
- For mixed wealth the silver threshold is the default (the lower bar,
  recommended by most scholars); the gold standard is selectable.
- Zakatable: cash, gold/silver by pure-metal content, trade inventory at
  market value, investments held for trading, strong receivables.
- Deductible: debts due within the coming year.
"""
from dataclasses import dataclass, field

GOLD_NISAB_GRAMS = 87.48
SILVER_NISAB_GRAMS = 612.36
ZAKAT_RATE = 0.025

VALID_KARATS = (24, 22, 21, 18, 14, 10)


@dataclass(frozen=True)
class MetalEntry:
    grams: float
    karat: int = 24  # gold only; silver entries use purity 24 == pure

    def pure_grams(self) -> float:
        if self.karat not in VALID_KARATS:
            raise ValueError(f"Unsupported karat {self.karat}. Use one of {VALID_KARATS}.")
        if self.grams < 0:
            raise ValueError("Metal weight cannot be negative.")
        return self.grams * (self.karat / 24)


@dataclass
class ZakatInputs:
    cash: float = 0.0                    # bank balances + cash in hand
    gold: list[MetalEntry] = field(default_factory=list)
    silver_grams: float = 0.0
    business_inventory: float = 0.0      # stock for sale, at market value
    investments: float = 0.0             # shares/funds held for trading
    receivables: float = 0.0             # strong debts owed to you
    liabilities: float = 0.0             # debts you owe, due within the year

    def validate(self) -> None:
        for name in ("cash", "silver_grams", "business_inventory",
                     "investments", "receivables", "liabilities"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative.")
        for entry in self.gold:
            entry.pure_grams()  # raises on bad karat/weight


@dataclass
class Rates:
    gold_per_gram: float    # local currency per gram of pure (24k) gold
    silver_per_gram: float

    def validate(self) -> None:
        if self.gold_per_gram <= 0 or self.silver_per_gram <= 0:
            raise ValueError("Metal rates must be positive.")


@dataclass
class LineItem:
    label: str
    amount: float
    detail: str = ""


@dataclass
class ZakatResult:
    line_items: list[LineItem]
    gross_assets: float
    liabilities: float
    net_wealth: float
    nisab_standard: str          # "silver" | "gold"
    nisab_threshold: float       # in currency
    meets_nisab: bool
    zakat_due: float
    rates: Rates

    def as_dict(self) -> dict:
        return {
            "line_items": [
                {"label": li.label, "amount": round(li.amount, 2), "detail": li.detail}
                for li in self.line_items
            ],
            "gross_assets": round(self.gross_assets, 2),
            "liabilities": round(self.liabilities, 2),
            "net_wealth": round(self.net_wealth, 2),
            "nisab_standard": self.nisab_standard,
            "nisab_threshold": round(self.nisab_threshold, 2),
            "meets_nisab": self.meets_nisab,
            "zakat_due": round(self.zakat_due, 2),
            "rates": {
                "gold_per_gram": self.rates.gold_per_gram,
                "silver_per_gram": self.rates.silver_per_gram,
            },
        }


def calculate(
    inputs: ZakatInputs, rates: Rates, nisab_standard: str = "silver"
) -> ZakatResult:
    if nisab_standard not in ("silver", "gold"):
        raise ValueError("nisab_standard must be 'silver' or 'gold'.")
    inputs.validate()
    rates.validate()

    items: list[LineItem] = []

    if inputs.cash:
        items.append(LineItem("Cash & bank balances", inputs.cash))

    pure_gold = sum(e.pure_grams() for e in inputs.gold)
    if pure_gold:
        gold_value = pure_gold * rates.gold_per_gram
        detail = " + ".join(
            f"{e.grams:g}g @{e.karat}k" for e in inputs.gold if e.grams
        )
        items.append(LineItem(
            "Gold", gold_value,
            f"{detail} = {pure_gold:.2f}g pure × {rates.gold_per_gram:g}",
        ))

    if inputs.silver_grams:
        silver_value = inputs.silver_grams * rates.silver_per_gram
        items.append(LineItem(
            "Silver", silver_value,
            f"{inputs.silver_grams:g}g × {rates.silver_per_gram:g}",
        ))

    if inputs.business_inventory:
        items.append(LineItem(
            "Business inventory", inputs.business_inventory, "at current market value"
        ))
    if inputs.investments:
        items.append(LineItem(
            "Investments & shares", inputs.investments, "at current market value"
        ))
    if inputs.receivables:
        items.append(LineItem(
            "Money owed to you", inputs.receivables, "strong (expected) receivables"
        ))

    gross = sum(li.amount for li in items)
    net = gross - inputs.liabilities

    threshold_grams, rate_per_gram = (
        (SILVER_NISAB_GRAMS, rates.silver_per_gram)
        if nisab_standard == "silver"
        else (GOLD_NISAB_GRAMS, rates.gold_per_gram)
    )
    threshold = threshold_grams * rate_per_gram

    meets = net >= threshold and net > 0
    due = net * ZAKAT_RATE if meets else 0.0

    return ZakatResult(
        line_items=items,
        gross_assets=gross,
        liabilities=inputs.liabilities,
        net_wealth=net,
        nisab_standard=nisab_standard,
        nisab_threshold=threshold,
        meets_nisab=meets,
        zakat_due=due,
        rates=rates,
    )
