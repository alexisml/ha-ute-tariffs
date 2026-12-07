"""Tests for the price UTE pays for energy exported to the grid."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from custom_components.ute_tarifas.const import ContractType, ExportPricing, GenerationType
from custom_components.ute_tarifas.export import ExportSnapshot, export_snapshot
from custom_components.ute_tarifas.models import GenerationPlan, RateRange
from custom_components.ute_tarifas.prices import (
    UTE_GENERATION_PLANS,
    UTE_IRPF_RANGES,
    UTE_PRICE_RANGES,
    UTE_SCHEDULE_RANGES,
)
from custom_components.ute_tarifas.tariff import UY_TZ, TariffCalculator

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=UY_TZ)


def _tariff_rate(contract: ContractType, now: datetime, monthly_kwh: int = 0) -> float:
    """Return what microgeneration earns under the published tariffs."""
    calculator = TariffCalculator(
        contract_type=contract,
        price_ranges=UTE_PRICE_RANGES,
        schedule_ranges=UTE_SCHEDULE_RANGES[contract],
    )
    return calculator.snapshot(now, monthly_kwh=monthly_kwh).tariff_export_rate


def _export(
    now: datetime = NOON,
    plans: list[GenerationPlan] = UTE_GENERATION_PLANS[GenerationType.MICROGENERATION],
    irpf_ranges: list[RateRange] = UTE_IRPF_RANGES,
    tariff_rate: float = 5.172,
    spot_price: float | None = None,
) -> ExportSnapshot:
    """Return export prices, by default for microgeneration."""
    return export_snapshot(
        now,
        plans=plans,
        irpf_ranges=irpf_ranges,
        tariff_rate=tariff_rate,
        spot_price=spot_price,
    )


@pytest.mark.parametrize(
    ("hour", "gross", "net"),
    [(3, 2.443, 2.14984), (12, 5.172, 4.55136), (20, 12.034, 10.58992)],
)
def test_triple_export_follows_the_period_and_deducts_irpf(
    hour: int, gross: float, net: float
) -> None:
    """Triple exports earn the rate of the current period, less 12% IRPF."""
    now = NOON.replace(hour=hour)
    result = _export(now, tariff_rate=_tariff_rate(ContractType.TRIPLE, now))
    assert result.gross_price == pytest.approx(gross)
    assert result.net_price == pytest.approx(net)
    assert result.irpf_rate == pytest.approx(0.12)


@pytest.mark.parametrize(
    ("monthly_kwh", "expected"),
    [(0, 8.452), (100, 8.452), (101, 8.452), (600, 8.452), (601, 10.539)],
)
def test_simple_export_never_earns_the_first_tier(monthly_kwh: int, expected: float) -> None:
    """Simple replaces the 0-100 kWh rate with the next one (decree 173/010 art. 5)."""
    assert _tariff_rate(ContractType.SIMPLE, NOON, monthly_kwh) == expected


@pytest.mark.parametrize(("hour", "expected"), [(12, 4.771), (20, 12.034)])
def test_double_export_follows_the_period(hour: int, expected: float) -> None:
    """Double exports earn the rate of the current period."""
    assert _tariff_rate(ContractType.DOUBLE, NOON.replace(hour=hour)) == expected


def test_import_price_keeps_the_first_simple_tier() -> None:
    """The export exception does not change what the customer pays."""
    snapshot = TariffCalculator(
        contract_type=ContractType.SIMPLE,
        price_ranges=UTE_PRICE_RANGES,
        schedule_ranges=UTE_SCHEDULE_RANGES[ContractType.SIMPLE],
    ).snapshot(NOON)
    assert snapshot.current_cost_excl_iva == 6.744


@pytest.mark.parametrize("spot", [1.5, 0.0])
def test_spot_contract_uses_the_spot_price(spot: float) -> None:
    """Spot generation ignores the tariff rate, and a spot price of zero is valid."""
    result = _export(plans=UTE_GENERATION_PLANS[GenerationType.SPOT], spot_price=spot)
    assert result.gross_price == spot
    assert result.net_price == pytest.approx(spot * 0.88)


def test_missing_spot_price_gives_no_price() -> None:
    """Without a spot price there is no export price, but IRPF is still known."""
    result = _export(plans=UTE_GENERATION_PLANS[GenerationType.SPOT])
    assert result.gross_price is None
    assert result.net_price is None
    assert result.irpf_rate == 0.12


def test_dated_rates_and_plans_switch_at_midnight_in_uruguay() -> None:
    """Changes apply on the Uruguayan date, even when the server runs on UTC."""
    plans = [
        GenerationPlan(date(2026, 1, 1), date(2026, 12, 31), ExportPricing.TARIFF),
        GenerationPlan(date(2027, 1, 1), date(2099, 12, 31), ExportPricing.SPOT),
    ]
    irpf = [
        RateRange(date(2026, 1, 1), date(2026, 12, 31), 0.12),
        RateRange(date(2027, 1, 1), date(2099, 12, 31), 0.10),
    ]
    before = _export(datetime(2027, 1, 1, 2, 59, tzinfo=UTC), plans, irpf, 5.0, 1.0)
    after = _export(datetime(2027, 1, 1, 3, 0, tzinfo=UTC), plans, irpf, 5.0, 1.0)
    assert (before.gross_price, before.irpf_rate) == (5.0, 0.12)
    assert (after.gross_price, after.irpf_rate) == (1.0, 0.10)


def test_no_active_plan_gives_no_price() -> None:
    """An expired contract type has no price."""
    expired = GenerationPlan(date(2020, 1, 1), date(2020, 12, 31), ExportPricing.TARIFF)
    result = _export(plans=[expired])
    assert result.gross_price is None
    assert result.net_price is None


def test_no_active_irpf_rate_gives_no_net_price() -> None:
    """Gross is still known without an IRPF rate, but net is not guessed."""
    result = _export(irpf_ranges=[])
    assert result.gross_price == 5.172
    assert result.net_price is None
    assert result.irpf_rate is None


def test_every_generation_type_except_none_has_a_plan() -> None:
    """Every contract offered in the picker can be priced."""
    assert set(UTE_GENERATION_PLANS) == set(GenerationType) - {GenerationType.NONE}

