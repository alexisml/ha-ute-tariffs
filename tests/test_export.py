"""Tests for the price UTE pays for energy exported to the grid."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from custom_components.ute_tarifas.const import ContractType, ExportPricing, GenerationType
from custom_components.ute_tarifas.export import (
    ExportCalculator,
    GenerationPlan,
    RateRange,
    parse_price,
)
from custom_components.ute_tarifas.prices import (
    UTE_GENERATION_PLANS,
    UTE_IRPF_RANGES,
    UTE_PRICE_RANGES,
    UTE_SCHEDULE_RANGES,
)
from custom_components.ute_tarifas.tariff import UY_TZ, TariffCalculator

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=UY_TZ)


def _tariff_rate(contract: ContractType, now: datetime, monthly_kwh: int = 0) -> float:
    return (
        TariffCalculator(
            contract_type=contract,
            price_ranges=UTE_PRICE_RANGES,
            schedule_ranges=UTE_SCHEDULE_RANGES[contract],
            monthly_kwh=monthly_kwh,
        )
        .snapshot(now)
        .tariff_export_rate
    )


def _calculator(
    plans: list[GenerationPlan] | None = None, irpf: list[RateRange] | None = None
) -> ExportCalculator:
    return ExportCalculator(
        plans=UTE_GENERATION_PLANS[GenerationType.MICROGENERATION] if plans is None else plans,
        irpf_ranges=UTE_IRPF_RANGES if irpf is None else irpf,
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
    result = _calculator().snapshot(
        now, tariff_rate=_tariff_rate(ContractType.TRIPLE, now), spot_price=None
    )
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
    result = _calculator(UTE_GENERATION_PLANS[GenerationType.SPOT]).snapshot(
        NOON, tariff_rate=5.172, spot_price=spot
    )
    assert result.gross_price == spot
    assert result.net_price == pytest.approx(spot * 0.88)


def test_missing_spot_price_gives_no_price() -> None:
    """Without a spot price there is no export price, but IRPF is still known."""
    result = _calculator(UTE_GENERATION_PLANS[GenerationType.SPOT]).snapshot(
        NOON, tariff_rate=5.172, spot_price=None
    )
    assert result.gross_price is None
    assert result.net_price is None
    assert result.irpf_rate == 0.12


def test_dated_rates_and_plans_switch_at_midnight_in_uruguay() -> None:
    """Changes apply on the Uruguayan date, even when the server runs on UTC."""
    calculator = _calculator(
        plans=[
            GenerationPlan(date(2026, 1, 1), date(2026, 12, 31), ExportPricing.TARIFF),
            GenerationPlan(date(2027, 1, 1), date(2099, 12, 31), ExportPricing.SPOT),
        ],
        irpf=[
            RateRange(date(2026, 1, 1), date(2026, 12, 31), 0.12),
            RateRange(date(2027, 1, 1), date(2099, 12, 31), 0.10),
        ],
    )
    before = calculator.snapshot(
        datetime(2027, 1, 1, 2, 59, tzinfo=UTC), tariff_rate=5.0, spot_price=1.0
    )
    after = calculator.snapshot(
        datetime(2027, 1, 1, 3, 0, tzinfo=UTC), tariff_rate=5.0, spot_price=1.0
    )
    assert (before.gross_price, before.irpf_rate) == (5.0, 0.12)
    assert (after.gross_price, after.irpf_rate) == (1.0, 0.10)


def test_no_active_plan_gives_no_price() -> None:
    """An expired contract type has no price."""
    result = _calculator(
        plans=[GenerationPlan(date(2020, 1, 1), date(2020, 12, 31), ExportPricing.TARIFF)]
    ).snapshot(NOON, tariff_rate=5.172, spot_price=None)
    assert result.gross_price is None
    assert result.net_price is None


def test_no_active_irpf_rate_gives_no_net_price() -> None:
    """Gross is still known without an IRPF rate, but net is not guessed."""
    result = _calculator(irpf=[]).snapshot(NOON, tariff_rate=5.172, spot_price=None)
    assert result.gross_price == 5.172
    assert result.net_price is None
    assert result.irpf_rate is None


def test_every_generation_type_except_none_has_a_plan() -> None:
    """Every contract offered in the picker can be priced."""
    assert set(UTE_GENERATION_PLANS) == set(GenerationType) - {GenerationType.NONE}


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("1.25", 1.25),
        ("0", 0.0),
        ("-0.5", -0.5),
        ("unknown", None),
        ("unavailable", None),
        ("", None),
        ("nan", None),
        ("inf", None),
        (None, None),
    ],
)
def test_parse_price_accepts_only_finite_numbers(
    state: str | None, expected: float | None
) -> None:
    """A spot sensor without a usable number gives no price."""
    assert parse_price(state) == expected
