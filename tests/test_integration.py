"""Tests of the integration running inside Home Assistant."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ute_tarifas.const import DOMAIN
from custom_components.ute_tarifas.prices import UTE_PRICE_RANGES

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PREFIX = "sensor.ute_tarifas_"
EXPORT_KEYS = ("export_price", "export_price_gross", "irpf_rate")
# As stored by versions without generation support.
LEGACY_DATA = {
    "contract_type": "triple",
    "punta_schedule": "18-22",
    "use_national_holidays": True,
    "monthly_kwh_entity": "",
}


@pytest.fixture(autouse=True)
def llano(freezer: Any) -> None:
    """Freeze time at noon in Uruguay on a workday."""
    freezer.move_to("2026-12-07T15:00:00+00:00")


async def _setup(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DOMAIN, data={**LEGACY_DATA, **data})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry


async def _set_options(hass: HomeAssistant, entry: MockConfigEntry, **options: Any) -> Any:
    form: Any = await hass.config_entries.options.async_init(entry.entry_id)
    result: Any = await hass.config_entries.options.async_configure(
        form["flow_id"], {"contract_type": "triple", **options}
    )
    await hass.async_block_till_done()
    return result


async def _poll(hass: HomeAssistant, freezer: Any) -> None:
    freezer.tick(61)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


def _state(hass: HomeAssistant, key: str) -> str | None:
    state = hass.states.get(PREFIX + key)
    return state.state if state else None


async def test_existing_install_keeps_its_sensors_and_gains_no_export(
    hass: HomeAssistant,
) -> None:
    """Upgrading changes nothing until a generation type is picked."""
    await _setup(hass)
    assert {s.entity_id.removeprefix(PREFIX) for s in hass.states.async_all("sensor")} == {
        "current_cost_incl_iva",
        "current_cost_excl_iva",
        "current_period",
        "next_cost_change",
        "next_period",
        "contract_type",
        "iva_rate",
        "simple_low_tier_rate_excl_iva",
        "simple_mid_tier_rate_excl_iva",
        "simple_high_tier_rate_excl_iva",
        "double_llano_rate_excl_iva",
        "double_punta_rate_excl_iva",
        "triple_valle_rate_excl_iva",
        "triple_llano_rate_excl_iva",
        "triple_punta_rate_excl_iva",
    }
    assert float(_state(hass, "current_cost_incl_iva") or 0) == pytest.approx(5.172 * 1.22)
    assert _state(hass, "current_period") == "llano"
    assert _state(hass, "next_cost_change") == "2026-12-07T21:00:00+00:00"
    assert _state(hass, "next_period") == "punta"
    assert _state(hass, "iva_rate") == "22.0"
    assert _state(hass, "simple_low_tier_rate_excl_iva") == "6.744"


async def test_unload(hass: HomeAssistant) -> None:
    """The integration can be unloaded."""
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_form_asks_for_a_spot_sensor_only_when_needed(hass: HomeAssistant) -> None:
    """Spot generation cannot be set up without a price; other types can."""
    form: Any = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    rejected: Any = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"contract_type": "double", "generation_type": "spot"}
    )
    assert rejected["errors"] == {"spot_price_entity": "spot_price_entity_required"}
    created: Any = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"contract_type": "double", "generation_type": "microgeneration"}
    )
    await hass.async_block_till_done()
    assert created["type"] == "create_entry"
    assert _state(hass, "export_price_gross") == "4.771"


async def test_only_one_instance_is_allowed(hass: HomeAssistant) -> None:
    """A second setup is refused."""
    await _setup(hass)
    result: Any = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("language", ["en", "es"])
async def test_generation_adds_and_removes_export_sensors(
    hass: HomeAssistant, language: str
) -> None:
    """Export sensors follow the setting and have the same IDs in every language."""
    hass.config.language = language
    entry = await _setup(hass)

    await _set_options(hass, entry, generation_type="microgeneration")
    assert _state(hass, "export_price_gross") == "5.172"
    assert float(_state(hass, "export_price") or 0) == pytest.approx(4.55136)
    assert _state(hass, "irpf_rate") == "12.0"

    await _set_options(hass, entry, generation_type="none")
    registry = er.async_get(hass)
    assert not [key for key in EXPORT_KEYS if registry.async_get(PREFIX + key)]


async def test_changing_contract_keeps_entity_ids(hass: HomeAssistant) -> None:
    """The contract can be changed from the options without losing history."""
    entry = await _setup(hass)
    registry = er.async_get(hass)
    before = {e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}

    await _set_options(hass, entry, contract_type="simple")

    after = {e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}
    assert after == before
    assert _state(hass, "contract_type") == "simple"
    assert _state(hass, "current_cost_excl_iva") == "6.744"


async def test_options_form_shows_current_settings(hass: HomeAssistant) -> None:
    """Reopening the options form shows what was saved."""
    entry = await _setup(hass)
    await _set_options(hass, entry, generation_type="spot", spot_price_entity="sensor.spot")
    form: Any = await hass.config_entries.options.async_init(entry.entry_id)
    shown = {
        str(key): (key.description or {}).get("suggested_value")
        for key in form["data_schema"].schema
    }
    assert shown["contract_type"] == "triple"
    assert shown["generation_type"] == "spot"
    assert shown["spot_price_entity"] == "sensor.spot"


async def test_export_is_unavailable_without_a_valid_spot_price(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Exports are never valued at zero because the spot sensor is broken."""
    await _setup(hass, generation_type="spot", spot_price_entity="sensor.spot")
    assert _state(hass, "export_price") == "unavailable"
    for spot, expected in (("2", "1.76"), ("0", "0.0"), ("unknown", "unavailable")):
        hass.states.async_set("sensor.spot", spot)
        await _poll(hass, freezer)
        assert _state(hass, "export_price") == expected


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "inf", "nan", "text"])
async def test_simple_keeps_the_last_valid_consumption(
    hass: HomeAssistant, freezer: Any, bad: str
) -> None:
    """A consumption sensor that stops working does not change the price."""
    hass.states.async_set("sensor.kwh", "700")
    await _setup(hass, contract_type="simple", monthly_kwh_entity="sensor.kwh")
    assert _state(hass, "current_cost_excl_iva") == "10.539"

    hass.states.async_set("sensor.kwh", bad)
    await _poll(hass, freezer)
    assert _state(hass, "current_cost_excl_iva") == "10.539"

    hass.states.async_set("sensor.kwh", "50")
    await _poll(hass, freezer)
    assert _state(hass, "current_cost_excl_iva") == "6.744"


async def test_invalid_consumption_at_startup_uses_the_first_tier(hass: HomeAssistant) -> None:
    """A broken consumption sensor does not stop the integration from loading."""
    hass.states.async_set("sensor.kwh", "inf")
    await _setup(hass, contract_type="simple", monthly_kwh_entity="sensor.kwh")
    assert _state(hass, "current_cost_excl_iva") == "6.744"


async def test_simple_has_no_next_change_without_a_known_price_change(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Simple does not announce a change at midnight when nothing will change."""
    freezer.move_to(f"{UTE_PRICE_RANGES[-1].start}T15:00:00+00:00")
    await _setup(hass, contract_type="simple")
    assert _state(hass, "next_cost_change") == "unknown"
    assert _state(hass, "next_period") == "simple"


@pytest.mark.parametrize("language", ["es", "es-419"])
async def test_switching_to_spanish_renames_sensors_but_keeps_entity_ids(
    hass: HomeAssistant, language: str
) -> None:
    """Sensors created in English keep their IDs when their names become Spanish."""
    entry = await _setup(hass, generation_type="microgeneration")
    hass.config.language = language
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(f"{PREFIX}export_price")
    assert state is not None
    assert state.name == "UTE Tarifas Precio de exportación"


def test_both_spanish_translations_are_identical() -> None:
    """Home Assistant does not fall back from es-419 to es, so both must exist."""
    folder = Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations"
    assert (folder / "es-419.json").read_bytes() == (folder / "es.json").read_bytes()
