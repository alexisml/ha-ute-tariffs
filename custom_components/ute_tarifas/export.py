"""Price UTE pays for energy exported to the grid."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from .const import ExportPricing
from .models import GenerationPlan, RateRange, active_range
from .tariff import UY_TZ


@dataclass(frozen=True)
class ExportSnapshot:
    """Export prices in UYU/kWh; a value is ``None`` when it cannot be determined."""

    gross_price: float | None
    net_price: float | None
    irpf_rate: float | None


def export_snapshot(
    now: datetime,
    *,
    plans: Sequence[GenerationPlan],
    irpf_ranges: Sequence[RateRange],
    tariff_rate: float,
    spot_price: float | None,
) -> ExportSnapshot:
    """Return the export prices at *now*, which may carry any timezone."""
    day = now.astimezone(UY_TZ).date()
    plan = active_range(plans, day)
    irpf = active_range(irpf_ranges, day)

    gross: float | None = None
    if plan is not None:
        gross = spot_price if plan.pricing == ExportPricing.SPOT else tariff_rate

    return ExportSnapshot(
        gross_price=gross,
        net_price=None if gross is None or irpf is None else gross * (1 - irpf.rate),
        irpf_rate=None if irpf is None else irpf.rate,
    )
