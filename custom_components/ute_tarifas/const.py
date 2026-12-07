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

# Country is always Uruguay — not user-configurable.
DEFAULT_COUNTRY = "UY"
DEFAULT_USE_NATIONAL_HOLIDAYS = True

# Punta window options (format: "start-end", always 4-hour blocks).
# Source: https://www.ute.com.uy/Tarifas — canonical is 18:00–22:00.
PUNTA_SCHEDULE_OPTIONS = ["17-21", "18-22", "19-23"]
DEFAULT_PUNTA_SCHEDULE = "18-22"

# IVA (Impuesto al Valor Agregado) rate applied to UTE tariffs in Uruguay.
IVA_RATE = 0.22

# Maximum number of (country, year) entries kept in the holiday cache.
# In practice only 1-2 years are ever needed per HA instance lifetime.
HOLIDAY_CACHE_MAX_SIZE = 5

# Maximum number of day-boundaries to scan forward when looking for the next
# tariff period change (e.g. skipping same-period weekend days).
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
