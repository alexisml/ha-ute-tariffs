"""Constants for the UTE Tarifas integration."""

from __future__ import annotations

from enum import StrEnum

DOMAIN = "ute_tarifas"

CONF_CONTRACT_TYPE = "contract_type"
CONF_PUNTA_SCHEDULE = "punta_schedule"
CONF_USE_NATIONAL_HOLIDAYS = "use_national_holidays"
CONF_MONTHLY_KWH_ENTITY = "monthly_kwh_entity"
CONF_GENERATION_TYPE = "generation_type"
CONF_SPOT_PRICE_ENTITY = "spot_price_entity"

DEFAULT_USE_NATIONAL_HOLIDAYS = True

# Punta window options (format: "start-end", always 4-hour blocks).
# Source: the UTE tariff document linked in prices.py — canonical is 18:00–22:00.
PUNTA_SCHEDULE_OPTIONS = ["17-21", "18-22", "19-23"]
DEFAULT_PUNTA_SCHEDULE = "18-22"

# IVA (Impuesto al Valor Agregado) rate applied to UTE tariffs in Uruguay.
IVA_RATE = 0.22

# National holidays as (month, day); punta does not apply on them.
NATIONAL_HOLIDAYS = frozenset({(1, 1), (5, 1), (7, 18), (8, 25), (12, 25)})

# Upper limits of the first two Simple tiers.
SIMPLE_LOW_MAX_KWH = 100
SIMPLE_MID_MAX_KWH = 600

# How far ahead to look for the next period change.
SCHEDULE_SCAN_DAYS = 14


class ContractType(StrEnum):
    """Residential contract type supported by UTE."""

    SIMPLE = "simple"
    DOUBLE = "double"
    TRIPLE = "triple"


class GenerationType(StrEnum):
    """Generation contract under which energy is exported to the grid."""

    NONE = "none"
    MICROGENERATION = "microgeneration"
    SPOT = "spot"


class ExportPricing(StrEnum):
    """How a generation contract prices exported energy."""

    TARIFF = "tariff"
    SPOT = "spot"


class TariffPeriod(StrEnum):
    """Tariff period names."""

    SIMPLE = "simple"
    VALLE = "valle"
    LLANO = "llano"
    PUNTA = "punta"
