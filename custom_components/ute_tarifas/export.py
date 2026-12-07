"""Price UTE pays for energy exported to the grid."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from .const import ExportPricing
from .tariff import UY_TZ


@dataclass(frozen=True)
class GenerationPlan:
    """Pricing rule of a generation contract, valid within a date interval (inclusive)."""

    start: date
    end: date
    pricing: ExportPricing


@dataclass(frozen=True)
class RateRange:
    """Fractional tax rate (``0.12`` is 12%), valid within a date interval (inclusive)."""

    start: date
    end: date
    rate: float


@dataclass(frozen=True)
class ExportSnapshot:
    """Export prices in UYU/kWh; a value is ``None`` when it cannot be determined."""

    gross_price: float | None
    net_price: float | None
    irpf_rate: float | None


def _active[T: (GenerationPlan, RateRange)](ranges: Sequence[T], day: date) -> T | None:
    """Return the range covering *day*, or ``None``."""
    return next((item for item in ranges if item.start <= day <= item.end), None)


def parse_price(state: str | None) -> float | None:
    """Return *state* as a price, or ``None`` when it is not a finite number."""
    if state is None:
        return None
    try:
        price = float(state)
    except ValueError:
        return None
    return price if math.isfinite(price) else None


class ExportCalculator:
    """Computes what UTE pays per exported kWh under one generation contract."""

    def __init__(
        self, *, plans: Sequence[GenerationPlan], irpf_ranges: Sequence[RateRange]
    ) -> None:
        """Store the dated pricing rules and IRPF rates."""
        self._plans = plans
        self._irpf_ranges = irpf_ranges

    def snapshot(
        self, now: datetime, *, tariff_rate: float, spot_price: float | None
    ) -> ExportSnapshot:
        """Return the export prices at *now*, which may carry any timezone."""
        day = now.astimezone(UY_TZ).date()
        plan = _active(self._plans, day)
        irpf = _active(self._irpf_ranges, day)

        gross: float | None = None
        if plan is not None:
            gross = spot_price if plan.pricing == ExportPricing.SPOT else tariff_rate

        return ExportSnapshot(
            gross_price=gross,
            net_price=None if gross is None or irpf is None else gross * (1 - irpf.rate),
            irpf_rate=None if irpf is None else irpf.rate,
        )
