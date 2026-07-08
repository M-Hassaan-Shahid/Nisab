"""REST endpoints: rates lookup, calculation, PDF export."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core import pdfgen, rates as rates_mod, rules

router = APIRouter(prefix="/api")


class GoldEntry(BaseModel):
    grams: float = Field(ge=0)
    karat: int = 24


class CalculationRequest(BaseModel):
    cash: float = Field(0, ge=0)
    gold: list[GoldEntry] = []
    silver_grams: float = Field(0, ge=0)
    business_inventory: float = Field(0, ge=0)
    investments: float = Field(0, ge=0)
    receivables: float = Field(0, ge=0)
    liabilities: float = Field(0, ge=0)
    gold_rate_per_gram: float = Field(gt=0)
    silver_rate_per_gram: float = Field(gt=0)
    nisab_standard: str = "silver"
    currency: str = "PKR"

    def to_engine(self) -> tuple[rules.ZakatInputs, rules.Rates]:
        return (
            rules.ZakatInputs(
                cash=self.cash,
                gold=[rules.MetalEntry(g.grams, g.karat) for g in self.gold],
                silver_grams=self.silver_grams,
                business_inventory=self.business_inventory,
                investments=self.investments,
                receivables=self.receivables,
                liabilities=self.liabilities,
            ),
            rules.Rates(self.gold_rate_per_gram, self.silver_rate_per_gram),
        )


@router.get("/rates")
def get_rates(currency: str = "PKR"):
    try:
        return rates_mod.get_rates(currency).as_dict()
    except rates_mod.RatesUnavailable as exc:
        raise HTTPException(503, str(exc))


@router.post("/calculate")
def calculate(req: CalculationRequest):
    inputs, rates = req.to_engine()
    try:
        result = rules.calculate(inputs, rates, req.nisab_standard)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return result.as_dict()


@router.post("/pdf")
def export_pdf(req: CalculationRequest):
    inputs, rates = req.to_engine()
    try:
        result = rules.calculate(inputs, rates, req.nisab_standard)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    pdf = pdfgen.build_pdf(result, currency=req.currency.upper())
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="zakat-calculation.pdf"'},
    )
