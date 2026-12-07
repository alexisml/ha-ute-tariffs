"""Price and period of UTE residential contracts at a given moment."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .const import (
    IVA_RATE,
    NATIONAL_HOLIDAYS,
    SCHEDULE_SCAN_DAYS,
    SIMPLE_LOW_MAX_KWH,
    SIMPLE_MID_MAX_KWH,
    ContractType,
    TariffPeriod,
)
from .models import PriceRange, ScheduleRange, active_range

# Tariffs follow Uruguayan time, whatever timezone Home Assistant uses.
UY_TZ = ZoneInfo("America/Montevideo")


@dataclass(frozen=True)
class TariffSnapshot:
    """Tariff at one moment.  Prices are in UYU/kWh."""

    current_period: TariffPeriod
    current_cost: float
    current_cost_excl_iva: float
    # What microgeneration earns per exported kWh, before IRPF.
    tariff_export_rate: float
    # None when no change is known, which is normal for Simple.
    next_change_at: datetime | None
    next_period: TariffPeriod
    active_price_range: PriceRange


class TariffCalculator:
    """Computes the tariff of one contract."""

    def __init__(
        self,
        *,
        contract_type: ContractType,
        price_ranges: Sequence[PriceRange],
        schedule_ranges: Sequence[ScheduleRange],
        punta_hours: range = range(18, 22),
        use_national_holidays: bool = True,
    ) -> None:
        """Store the contract and its dated prices and schedules."""
        self._contract_type = contract_type
        self._price_ranges = price_ranges
        self._schedule_ranges = schedule_ranges
        self._punta_hours = punta_hours
        self._use_national_holidays = use_national_holidays

    def snapshot(self, now: datetime, *, monthly_kwh: int = 0) -> TariffSnapshot:
        """Return the tariff at *now*, which may carry any timezone.

        *monthly_kwh* selects the tier of Simple contracts.  Raises
        :exc:`ValueError` when no prices or schedule cover the date.
        """
        now = now.astimezone(UY_TZ)
        prices = active_range(self._price_ranges, now.date())
        if prices is None:
            raise ValueError(f"No active price range for {now.date()}")

        period = self._period(now)
        cost = self._price(period, prices, monthly_kwh)
        export_rate = cost
        if self._contract_type == ContractType.SIMPLE and monthly_kwh <= SIMPLE_LOW_MAX_KWH:
            # Decree 173/010 art. 5: exports earn the next tier up instead of the first.
            export_rate = prices.simple_mid
        next_change_at, next_period = self._next_change(now)

        return TariffSnapshot(
            current_period=period,
            current_cost=cost * (1 + IVA_RATE),
            current_cost_excl_iva=cost,
            tariff_export_rate=export_rate,
            next_change_at=next_change_at,
            next_period=next_period,
            active_price_range=prices,
        )

    def _is_workday(self, day: date) -> bool:
        """Return whether punta applies on *day*."""
        if self._use_national_holidays and (day.month, day.day) in NATIONAL_HOLIDAYS:
            return False
        return day.weekday() < 5

    def _period(self, at: datetime) -> TariffPeriod:
        """Return the period at *at*, in Uruguayan time."""
        if self._contract_type == ContractType.SIMPLE:
            return TariffPeriod.SIMPLE
        schedule = active_range(self._schedule_ranges, at.date())
        if schedule is None:
            raise ValueError(f"No active schedule range for {at.date()}")
        if at.hour in self._punta_hours and self._is_workday(at.date()):
            return TariffPeriod.PUNTA
        if at.hour in schedule.valle_hours:
            return TariffPeriod.VALLE
        return TariffPeriod.LLANO

    def _price(self, period: TariffPeriod, prices: PriceRange, monthly_kwh: int) -> float:
        """Return the energy price, excluding IVA."""
        if self._contract_type == ContractType.SIMPLE:
            if monthly_kwh <= SIMPLE_LOW_MAX_KWH:
                return prices.simple_low
            if monthly_kwh <= SIMPLE_MID_MAX_KWH:
                return prices.simple_mid
            return prices.simple_high
        if self._contract_type == ContractType.DOUBLE:
            return prices.double_punta if period == TariffPeriod.PUNTA else prices.double_llano
        if period == TariffPeriod.VALLE:
            return prices.triple_valle
        if period == TariffPeriod.PUNTA:
            return prices.triple_punta
        return prices.triple_llano

    def _next_change(self, now: datetime) -> tuple[datetime | None, TariffPeriod]:
        """Return when the period or prices next change, and the period from then on."""
        price_change = min(
            (
                datetime.combine(prices.start, time(), tzinfo=UY_TZ)
                for prices in self._price_ranges
                if prices.start > now.date()
            ),
            default=None,
        )
        period = self._period(now)
        if self._contract_type == ContractType.SIMPLE:
            return price_change, period

        # Periods and prices only change on the hour.
        this_hour = now.replace(minute=0, second=0, microsecond=0)
        for hours in range(1, SCHEDULE_SCAN_DAYS * 24 + 1):
            at = this_hour + timedelta(hours=hours)
            if at == price_change or self._period(at) != period:
                return at, self._period(at)
        return price_change, period
