"""Sensor platform for UTE tariffs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from operator import attrgetter
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, IVA_RATE, GenerationType
from .coordinator import CoordinatorPayload, UteTarifasConfigEntry, UteTarifasCoordinator

PRICE_TIERS = (
    "simple_low",
    "simple_mid",
    "simple_high",
    "double_llano",
    "double_punta",
    "triple_valle",
    "triple_llano",
    "triple_punta",
)


@dataclass(frozen=True, kw_only=True)
class UteTarifasSensorDescription(SensorEntityDescription):
    """Sensor description for UTE Tarifas sensors."""

    value_fn: Callable[[CoordinatorPayload], Any]


def _measurement(
    key: str,
    value_fn: Callable[[CoordinatorPayload], float | None],
    *,
    unit: str = f"UYU/{UnitOfEnergy.KILO_WATT_HOUR}",
    diagnostic: bool = True,
    precision: int | None = None,
) -> UteTarifasSensorDescription:
    """Describe a sensor that shows a price or a rate."""
    return UteTarifasSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=unit,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC if diagnostic else None,
        suggested_display_precision=precision,
        value_fn=value_fn,
    )


SENSOR_TYPES = [
    _measurement("current_cost", attrgetter("snapshot.current_cost"), diagnostic=False),
    _measurement("current_cost_excl_iva", attrgetter("snapshot.current_cost_excl_iva")),
    _measurement("iva_rate", lambda _: round(IVA_RATE * 100, 1), unit=PERCENTAGE),
    *(
        _measurement(f"price_{tier}", attrgetter(f"snapshot.active_price_range.{tier}"))
        for tier in PRICE_TIERS
    ),
    UteTarifasSensorDescription(
        key="current_period",
        translation_key="current_period",
        value_fn=attrgetter("snapshot.current_period"),
    ),
    UteTarifasSensorDescription(
        key="next_change",
        translation_key="next_change",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=attrgetter("snapshot.next_change_at"),
    ),
    UteTarifasSensorDescription(
        key="next_period",
        translation_key="next_period",
        value_fn=attrgetter("snapshot.next_period"),
    ),
    UteTarifasSensorDescription(
        key="contract_type",
        translation_key="contract_type",
        value_fn=attrgetter("contract_type"),
    ),
]

# Only used when a generation contract is configured.
EXPORT_SENSOR_TYPES = [
    _measurement("export_price", attrgetter("export.net_price"), diagnostic=False, precision=3),
    _measurement("export_price_gross", attrgetter("export.gross_price"), precision=3),
    _measurement(
        "irpf_rate",
        lambda payload: (
            None
            if payload.export is None or payload.export.irpf_rate is None
            else round(payload.export.irpf_rate * 100, 1)
        ),
        unit=PERCENTAGE,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: UteTarifasConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up UTE Tarifas sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        UteTarifasSensor(coordinator, entry, description) for description in SENSOR_TYPES
    )

    if coordinator.generation_type != GenerationType.NONE:
        async_add_entities(
            UteTarifasExportSensor(coordinator, entry, description)
            for description in EXPORT_SENSOR_TYPES
        )
        return

    # Generation is off: drop export sensors left over from an earlier setting.
    registry = er.async_get(hass)
    for description in EXPORT_SENSOR_TYPES:
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{description.key}"
        )
        if entity_id is not None:
            registry.async_remove(entity_id)


class UteTarifasSensor(CoordinatorEntity[UteTarifasCoordinator], SensorEntity):
    """A UTE tariff sensor, grouped with the others under one device."""

    _attr_has_entity_name = True
    entity_description: UteTarifasSensorDescription

    def __init__(
        self,
        coordinator: UteTarifasCoordinator,
        entry: UteTarifasConfigEntry,
        description: UteTarifasSensorDescription,
    ) -> None:
        """Attach the sensor to the device."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="UTE Tarifas",
            manufacturer="UTE",
            model="Residential Tariff",
        )

    @property
    def native_value(self) -> Any:
        """Return the current sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)


class UteTarifasExportSensor(UteTarifasSensor):
    """A sensor about exported energy, with the same entity ID in every language."""

    def __init__(
        self,
        coordinator: UteTarifasCoordinator,
        entry: UteTarifasConfigEntry,
        description: UteTarifasSensorDescription,
    ) -> None:
        """Set the entity ID instead of deriving it from the translated name."""
        super().__init__(coordinator, entry, description)
        self.entity_id = f"sensor.{DOMAIN}_{description.key}"

    @property
    def available(self) -> bool:
        """Return whether the value is known, so exports are never valued at zero by mistake."""
        return super().available and self.native_value is not None
