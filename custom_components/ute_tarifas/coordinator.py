"""Coordinator for UTE tariff sensors."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CONTRACT_TYPE,
    CONF_GENERATION_TYPE,
    CONF_MONTHLY_KWH_ENTITY,
    CONF_PUNTA_SCHEDULE,
    CONF_SPOT_PRICE_ENTITY,
    CONF_USE_NATIONAL_HOLIDAYS,
    DEFAULT_PUNTA_SCHEDULE,
    DEFAULT_USE_NATIONAL_HOLIDAYS,
    ContractType,
    GenerationType,
)
from .export import ExportSnapshot, export_snapshot
from .prices import (
    UTE_GENERATION_PLANS,
    UTE_IRPF_RANGES,
    UTE_PRICE_RANGES,
    UTE_SCHEDULE_RANGES,
)
from .tariff import TariffCalculator, TariffSnapshot

_LOGGER = logging.getLogger(__name__)

type UteTarifasConfigEntry = ConfigEntry[UteTarifasCoordinator]


@dataclass(frozen=True)
class CoordinatorPayload:
    """Values shown by the sensors.

    ``export`` is ``None`` when no generation contract is configured.
    """

    snapshot: TariffSnapshot
    contract_type: ContractType
    export: ExportSnapshot | None


class UteTarifasCoordinator(DataUpdateCoordinator[CoordinatorPayload]):
    """Recalculates the tariff every minute."""

    def __init__(self, hass: HomeAssistant, entry: UteTarifasConfigEntry) -> None:
        """Read the settings; options override the initial setup."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="UTE Tarifas",
            update_interval=timedelta(minutes=1),
        )
        config = {**entry.data, **entry.options}
        self._contract_type = ContractType(config[CONF_CONTRACT_TYPE])
        self.generation_type = GenerationType(
            config.get(CONF_GENERATION_TYPE, GenerationType.NONE)
        )
        self._monthly_kwh_entity: str = config.get(CONF_MONTHLY_KWH_ENTITY, "")
        self._spot_price_entity: str = config.get(CONF_SPOT_PRICE_ENTITY, "")
        self._monthly_kwh = 0

        punta_start, punta_end = config.get(CONF_PUNTA_SCHEDULE, DEFAULT_PUNTA_SCHEDULE).split("-")
        self._calculator = TariffCalculator(
            contract_type=self._contract_type,
            price_ranges=UTE_PRICE_RANGES,
            schedule_ranges=UTE_SCHEDULE_RANGES[self._contract_type],
            punta_hours=range(int(punta_start), int(punta_end)),
            use_national_holidays=config.get(
                CONF_USE_NATIONAL_HOLIDAYS, DEFAULT_USE_NATIONAL_HOLIDAYS
            ),
        )

    def _read_number(self, entity_id: str) -> float | None:
        """Return the state of *entity_id*, or ``None`` if it is not a finite number."""
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    async def _async_update_data(self) -> CoordinatorPayload:
        """Return the current tariff.

        Keeps the last valid consumption while its sensor has no usable value.
        """
        now = dt_util.now()
        monthly_kwh = self._read_number(self._monthly_kwh_entity)
        if monthly_kwh is not None:
            self._monthly_kwh = int(monthly_kwh)

        try:
            snapshot = self._calculator.snapshot(now, monthly_kwh=self._monthly_kwh)
        except ValueError as err:
            raise UpdateFailed(f"Tariff calculation failed: {err}") from err

        export: ExportSnapshot | None = None
        if self.generation_type != GenerationType.NONE:
            export = export_snapshot(
                now,
                plans=UTE_GENERATION_PLANS[self.generation_type],
                irpf_ranges=UTE_IRPF_RANGES,
                tariff_rate=snapshot.tariff_export_rate,
                spot_price=self._read_number(self._spot_price_entity),
            )
        return CoordinatorPayload(snapshot, self._contract_type, export)
