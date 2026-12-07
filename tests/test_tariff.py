"""Tests for the price and period of each contract."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from custom_components.ute_tarifas.const import ContractType, TariffPeriod
from custom_components.ute_tarifas.models import PriceRange, ScheduleRange
from custom_components.ute_tarifas.prices import UTE_SCHEDULE_RANGES
from custom_components.ute_tarifas.tariff import UY_TZ, TariffCalculator, TariffSnapshot

SIMPLE, DOUBLE, TRIPLE = ContractType.SIMPLE, ContractType.DOUBLE, ContractType.TRIPLE
VALLE, LLANO, PUNTA = TariffPeriod.VALLE, TariffPeriod.LLANO, TariffPeriod.PUNTA

PRICES = PriceRange(
    start=date(2026, 1, 1),
    end=date(2099, 12, 31),
    simple_low=5.0,
    simple_mid=7.0,
    simple_high=9.0,
    double_llano=5.5,
    double_punta=9.5,
    triple_valle=4.0,
    triple_llano=6.0,
    triple_punta=10.0,
)

# In April 2026, the 6th is a Monday and the 11th a Saturday.
MONDAY, SATURDAY, HOLIDAY = (2026, 4, 6), (2026, 4, 11), (2026, 5, 1)


def _at(day: tuple[int, int, int], hour: int, minute: int = 0) -> datetime:
    """Return a moment in Uruguayan time."""
    return datetime(*day, hour, minute, tzinfo=UY_TZ)


def _snapshot(
    contract: ContractType,
    now: datetime,
    *,
    prices: list[PriceRange] | None = None,
    schedules: list[ScheduleRange] | None = None,
    punta_hours: range = range(18, 22),
    use_national_holidays: bool = True,
    monthly_kwh: int = 0,
) -> TariffSnapshot:
    """Return the tariff under the published schedules."""
    return TariffCalculator(
        contract_type=contract,
        price_ranges=[PRICES] if prices is None else prices,
        schedule_ranges=UTE_SCHEDULE_RANGES[contract] if schedules is None else schedules,
        punta_hours=punta_hours,
        use_national_holidays=use_national_holidays,
    ).snapshot(now, monthly_kwh=monthly_kwh)


@pytest.mark.parametrize(
    ("monthly_kwh", "price"), [(0, 5.0), (100, 5.0), (101, 7.0), (600, 7.0), (601, 9.0)]
)
def test_simple_price_depends_on_monthly_consumption(monthly_kwh: int, price: float) -> None:
    """Simple charges more per kWh as consumption passes 100 and 600 kWh."""
    snapshot = _snapshot(SIMPLE, _at(MONDAY, 19), monthly_kwh=monthly_kwh)
    assert snapshot.current_period == TariffPeriod.SIMPLE
    assert snapshot.current_cost_excl_iva == price


@pytest.mark.parametrize(
    ("contract", "day", "hour", "minute", "period", "price"),
    [
        (DOUBLE, MONDAY, 0, 0, LLANO, 5.5),
        (DOUBLE, MONDAY, 17, 59, LLANO, 5.5),
        (DOUBLE, MONDAY, 18, 0, PUNTA, 9.5),
        (DOUBLE, MONDAY, 21, 59, PUNTA, 9.5),
        (DOUBLE, MONDAY, 22, 0, LLANO, 5.5),
        (DOUBLE, SATURDAY, 19, 0, LLANO, 5.5),
        (DOUBLE, HOLIDAY, 19, 0, LLANO, 5.5),
        (TRIPLE, MONDAY, 0, 0, VALLE, 4.0),
        (TRIPLE, MONDAY, 6, 59, VALLE, 4.0),
        (TRIPLE, MONDAY, 7, 0, LLANO, 6.0),
        (TRIPLE, MONDAY, 18, 0, PUNTA, 10.0),
        (TRIPLE, MONDAY, 22, 0, LLANO, 6.0),
        (TRIPLE, SATURDAY, 3, 0, VALLE, 4.0),
        (TRIPLE, SATURDAY, 19, 0, LLANO, 6.0),
        (TRIPLE, HOLIDAY, 3, 0, VALLE, 4.0),
        (TRIPLE, HOLIDAY, 19, 0, LLANO, 6.0),
    ],
)
def test_period_and_price(
    contract: ContractType,
    day: tuple[int, int, int],
    hour: int,
    minute: int,
    period: TariffPeriod,
    price: float,
) -> None:
    """Double and Triple follow UTE's hours, with no punta on weekends and holidays."""
    snapshot = _snapshot(contract, _at(day, hour, minute))
    assert snapshot.current_period == period
    assert snapshot.current_cost_excl_iva == price


def test_price_includes_iva() -> None:
    """The main price adds 22% IVA."""
    assert _snapshot(TRIPLE, _at(MONDAY, 12)).current_cost == pytest.approx(6.0 * 1.22)


@pytest.mark.parametrize("month_day", [(1, 1), (5, 1), (7, 18), (8, 25), (12, 25)])
def test_national_holidays_have_no_punta(month_day: tuple[int, int]) -> None:
    """Every national holiday is billed like a weekend, every year."""
    for year in range(2026, 2034):
        assert _snapshot(DOUBLE, _at((year, *month_day), 19)).current_period == LLANO


def test_holidays_can_be_ignored() -> None:
    """With holidays turned off, a holiday on a weekday has punta."""
    snapshot = _snapshot(DOUBLE, _at(HOLIDAY, 19), use_national_holidays=False)
    assert snapshot.current_period == PUNTA


@pytest.mark.parametrize("punta_hours", [range(17, 21), range(18, 22), range(19, 23)])
def test_chosen_punta_window(punta_hours: range) -> None:
    """The punta window the customer picked applies, and only it."""
    periods = [
        _snapshot(DOUBLE, _at(MONDAY, hour), punta_hours=punta_hours).current_period
        for hour in range(24)
    ]
    assert [hour for hour in range(24) if periods[hour] == PUNTA] == list(punta_hours)


@pytest.mark.parametrize("punta_hours", [range(17, 21), range(18, 22), range(19, 23)])
def test_schedule_change_applies_to_every_punta_window(punta_hours: range) -> None:
    """New valle hours reach all customers on their start date."""
    schedules = [
        ScheduleRange(date(2026, 1, 1), date(2026, 12, 31), range(0, 7)),
        ScheduleRange(date(2027, 1, 1), date(2099, 12, 31), range(0, 6)),
    ]
    for day, period in (((2026, 12, 31), VALLE), ((2027, 1, 4), LLANO)):
        snapshot = _snapshot(TRIPLE, _at(day, 6), schedules=schedules, punta_hours=punta_hours)
        assert snapshot.current_period == period


def test_uses_uruguayan_time() -> None:
    """01:00 UTC on Saturday is still Friday evening in Uruguay."""
    friday_evening = _snapshot(DOUBLE, datetime(2026, 4, 11, 0, 59, tzinfo=UTC))
    assert friday_evening.current_period == PUNTA


@pytest.mark.parametrize(
    ("contract", "now", "change", "period"),
    [
        (TRIPLE, _at(MONDAY, 12, 30), _at(MONDAY, 18), PUNTA),
        (TRIPLE, _at(MONDAY, 18), _at(MONDAY, 22), LLANO),
        (TRIPLE, _at(SATURDAY, 15), _at((2026, 4, 12), 0), VALLE),
        # Llano all weekend, until punta on Monday.
        (DOUBLE, _at(SATURDAY, 10), _at((2026, 4, 13), 18), PUNTA),
    ],
)
def test_next_change(
    contract: ContractType, now: datetime, change: datetime, period: TariffPeriod
) -> None:
    """The next change is when the period really changes."""
    snapshot = _snapshot(contract, now)
    assert snapshot.next_change_at == change
    assert snapshot.next_period == period


def test_next_change_is_a_new_price_when_sooner() -> None:
    """A price change counts even if the period stays the same."""
    prices = [
        replace(PRICES, end=date(2026, 4, 11)),
        replace(PRICES, start=date(2026, 4, 12), double_llano=8.0),
    ]
    snapshot = _snapshot(DOUBLE, _at(SATURDAY, 10), prices=prices)
    assert snapshot.next_change_at == _at((2026, 4, 12), 0)
    assert snapshot.next_period == LLANO
    after = _snapshot(DOUBLE, _at((2026, 4, 12), 0), prices=prices)
    assert after.current_cost_excl_iva == 8.0


def test_simple_changes_only_with_prices() -> None:
    """Simple announces a price change, and nothing when none is known."""
    assert _snapshot(SIMPLE, _at(MONDAY, 12)).next_change_at is None
    prices = [replace(PRICES, end=date(2026, 12, 31)), replace(PRICES, start=date(2027, 1, 1))]
    snapshot = _snapshot(SIMPLE, _at(MONDAY, 12), prices=prices)
    assert snapshot.next_change_at == _at((2027, 1, 1), 0)


def test_fails_without_prices_for_the_date() -> None:
    """A date without prices is an error, not a wrong price."""
    with pytest.raises(ValueError, match="No active price range"):
        _snapshot(SIMPLE, _at((2025, 12, 31), 12))


def test_fails_without_a_schedule_for_the_date() -> None:
    """A date without a schedule is an error, not a wrong period."""
    with pytest.raises(ValueError, match="No active schedule range"):
        _snapshot(DOUBLE, _at(MONDAY, 12), schedules=[])
