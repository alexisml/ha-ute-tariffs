"""Canonical UTE residential tariff data.

This module is the **single source of truth** for UTE prices and time-of-use
schedules.  Both are encoded with effective date ranges so future changes take
effect automatically on the specified date — no HA restart or user action is
required.

Updating prices
---------------
1. Set ``end`` on the current last entry to the day before the new rates apply.
2. Append a new :class:`~custom_components.ute_tarifas.models.PriceRange` with
   the new rates and the correct ``start`` / ``end`` dates.

Example::

    # Old entry (close it)
    PriceRange(
        start=date(2026, 1, 1), end=date(2026, 11, 30),
        simple_low=6.744, simple_mid=8.452, simple_high=10.539,
        double_llano=4.771, double_punta=12.034,
        triple_valle=2.443, triple_llano=5.172, triple_punta=12.034,
    ),
    # New entry (append)
    PriceRange(
        start=date(2026, 12, 1), end=date(2099, 12, 31),
        simple_low=7.0, simple_mid=8.8, simple_high=11.0,
        double_llano=5.0, double_punta=12.5,
        triple_valle=2.5, triple_llano=5.4, triple_punta=12.5,
    ),

Updating a schedule (e.g. new valle hours from 2027-01-01)
-----------------------------------------------------------
1. Set ``end=date(2026, 12, 31)`` on the current last entry for that contract.
2. Append a new :class:`~custom_components.ute_tarifas.models.ScheduleRange`
   with ``start=date(2027, 1, 1)`` and the new valle hours.

Both types of change propagate to all users on the specified date without
requiring any reconfiguration.

Sources
-------
* UTE tariff document (2026 rates):
  https://www.ute.com.uy/sites/default/files/docs/Pliego%20Tarifario%20Enero%202026.pdf
* Decree 339/025 (2026 rates): https://www.impo.com.uy/bases/decretos/339-2025
* Decree 173/010 (microgeneration): https://www.impo.com.uy/bases/decretos/173-2010
* Decree 147/023 (generation paid at spot): https://www.impo.com.uy/bases/decretos/147-2023
"""

from __future__ import annotations

from datetime import date

from .const import ContractType, ExportPricing, GenerationType
from .models import GenerationPlan, PriceRange, RateRange, ScheduleRange

# ---------------------------------------------------------------------------
# Prices
# ---------------------------------------------------------------------------
# Each entry covers [start, end] inclusive (both bounds are part of the range).
# Keep past entries so that historical date queries remain meaningful.
#
# All prices are in UYU/kWh **excluding IVA** (22 %).
# Sources: see the module docstring.
#
# Simple contract has three consumption tiers (monthly kWh thresholds):
#   simple_low  — first 100 kWh/month
#   simple_mid  — 101–600 kWh/month
#   simple_high — 601+ kWh/month

UTE_PRICE_RANGES: list[PriceRange] = [
    PriceRange(
        start=date(2026, 1, 1),
        end=date(2026, 12, 31),
        simple_low=6.744,
        simple_mid=8.452,
        simple_high=10.539,
        double_llano=4.771,
        double_punta=12.034,
        triple_valle=2.443,
        triple_llano=5.172,
        triple_punta=12.034,
    ),
    # ESTIMATE, DO NOT RELEASE: 2026 prices plus the increases UTE proposed on
    # 2026-12-21, as reported by the press.  Replace with the official 2027 prices.
    # Update the end date when a new entry is added.
    PriceRange(
        start=date(2027, 1, 1),
        end=date(2099, 12, 31),
        simple_low=7.027,  # +4.2%
        simple_mid=8.807,  # +4.2%
        simple_high=10.982,  # +4.2%
        double_llano=5.000,  # +4.8%
        double_punta=12.612,  # +4.8%
        triple_valle=2.651,  # +8.5%
        triple_llano=5.410,  # +4.6% (Triple average; not reported per period)
        triple_punta=12.588,  # +4.6% (Triple average; not reported per period)
    ),
]

# ---------------------------------------------------------------------------
# Schedules
# ---------------------------------------------------------------------------
# One list of ScheduleRange per contract type.  Simple has no periods.

UTE_SCHEDULE_RANGES: dict[ContractType, list[ScheduleRange]] = {
    ContractType.SIMPLE: [],
    ContractType.DOUBLE: [
        ScheduleRange(date(2000, 1, 1), date(2099, 12, 31), valle_hours=range(0)),
    ],
    ContractType.TRIPLE: [
        ScheduleRange(date(2000, 1, 1), date(2099, 12, 31), valle_hours=range(0, 7)),
    ],
}

# ---------------------------------------------------------------------------
# Energy export
# ---------------------------------------------------------------------------
# Pricing rule of each generation contract.  To add a contract, add a member to
# GenerationType, an entry here, and its label in the translation files.

UTE_GENERATION_PLANS: dict[GenerationType, list[GenerationPlan]] = {
    # Decree 173/010: paid at the energy charge of the customer's own tariff.
    GenerationType.MICROGENERATION: [
        GenerationPlan(date(2010, 7, 1), date(2099, 12, 31), ExportPricing.TARIFF),
    ],
    # Decree 147/023: paid at the hourly spot price.
    GenerationType.SPOT: [
        GenerationPlan(date(2023, 5, 17), date(2099, 12, 31), ExportPricing.SPOT),
    ],
}

# IRPF withheld by UTE from individuals.  Source: MIEM microgeneration guide
# (January 2013), section 4.  No newer source found, so confirm against a bill.
UTE_IRPF_RANGES: list[RateRange] = [
    RateRange(date(2010, 7, 1), date(2099, 12, 31), 0.12),
]
