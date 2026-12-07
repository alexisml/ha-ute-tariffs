"""Date-bounded tariff data types."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from .const import ExportPricing


@dataclass(frozen=True)
class DateRange:
    """Dates between which some data applies, both included."""

    start: date
    end: date


@dataclass(frozen=True)
class PriceRange(DateRange):
    """Energy prices in UYU/kWh, excluding IVA.

    Simple has three tiers by monthly consumption: low (first 100 kWh),
    mid (101-600 kWh) and high (601 kWh and up).
    """

    simple_low: float
    simple_mid: float
    simple_high: float
    double_llano: float
    double_punta: float
    triple_valle: float
    triple_llano: float
    triple_punta: float


@dataclass(frozen=True)
class ScheduleRange(DateRange):
    """Hours of the day that are valle; empty for contracts without valle.

    Punta hours are chosen by the customer and apply on workdays only.
    Every other hour is llano.
    """

    valle_hours: range


@dataclass(frozen=True)
class GenerationPlan(DateRange):
    """How a generation contract prices exported energy."""

    pricing: ExportPricing


@dataclass(frozen=True)
class RateRange(DateRange):
    """Fractional tax rate: ``0.12`` is 12%."""

    rate: float


def active_range[T: DateRange](ranges: Sequence[T], day: date) -> T | None:
    """Return the range that applies on *day*, if any."""
    return next((item for item in ranges if item.start <= day <= item.end), None)
