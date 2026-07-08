# Nisab (نصاب) — Zakat Calculator

**Answer a few questions, know exactly what you owe — with the full math shown.**

Calculating Zakat by hand across savings, gold, silver, business inventory,
investments, and liabilities is easy to get wrong. Nisab walks through each
asset category one screen at a time, checks your total against the current
nisab threshold using live gold/silver prices, and gives you the complete
breakdown — not just a number — plus a PDF for your records.

## The Rules (and their sources)

The engine implements the widely agreed core of Zakat fiqh:

- **Nisab**: 87.48 g of gold or 612.36 g of silver ([Islamic Relief](https://islamic-relief.org/nisab/),
  [SAPA](https://sapa-usa.org/zakat-nisab/))
- **Rate**: 2.5% of net zakatable wealth held over a lunar year
- **Threshold choice**: the silver nisab is used by default for mixed wealth —
  the position most scholars recommend because the lower threshold means more
  reaches the poor; the gold standard is selectable
- **Zakatable**: cash on hand and in banks, gold/silver by weight and purity,
  business inventory at market value, shares/investments, strong receivables
- **Deductible**: debts and obligations due within the year

Every calculation shows the threshold used, the per-category values, and the
math. **Consult a scholar for unusual situations** — the tool says so too.

## Features

- Guided category-by-category input, mobile-first
- Gold/silver entries by weight *and* karat (22k, 21k, 18k converted to pure content)
- Live gold/silver prices (gold-api.com) with 24h caching and a manual-rate
  override — local market rates differ, so you can always enter your own
- Full breakdown with the nisab check and per-category math
- PDF export of the calculation for personal records
- Stateless and login-free; ad slots on the results screen (AdSense-ready)

## Getting Started

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload    # dev server on :8000
pytest                           # offline test suite
```

## Project Layout

```
app/
  main.py           FastAPI entry point
  api/routes.py     /api/rates, /api/calculate, /api/pdf
  core/
    rules.py        Zakat engine — pure, deterministic, fully tested
    rates.py        Live price fetch + cache + manual fallback
    pdfgen.py       Breakdown PDF (reportlab)
static/             Guided web UI
tests/              pytest suite (rates mocked; engine tested exhaustively)
```
