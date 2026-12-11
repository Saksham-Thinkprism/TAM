"""Reproducible TAM calculations."""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class TamInputs:
    population: float
    segment_share: float
    annual_spend_per_customer: float
    category_share: float
    addressable_share: float
    population_growth: float
    years_from_source: int


def calculate_tam(inputs: TamInputs) -> Dict[str, float]:
    """Calculate TAM using a transparent top-down formula."""
    population_at_base_year = inputs.population * (
        (1 + inputs.population_growth) ** inputs.years_from_source
    )
    eligible_customers = population_at_base_year * inputs.segment_share
    category_spend = (
        eligible_customers
        * inputs.annual_spend_per_customer
        * inputs.category_share
    )
    tam = category_spend * inputs.addressable_share

    return {
        "population_at_base_year": population_at_base_year,
        "eligible_customers": eligible_customers,
        "category_spend": category_spend,
        "tam": tam,
    }


def calculate_range(tam: float, uncertainty_pct: float) -> Dict[str, float]:
    """Return a symmetric uncertainty range around the central estimate."""
    uncertainty = max(0.0, uncertainty_pct)
    return {
        "low": tam * (1 - uncertainty),
        "high": tam * (1 + uncertainty),
    }
