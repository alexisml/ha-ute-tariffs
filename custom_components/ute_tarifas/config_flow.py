"""Config flow for UTE Tarifas."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_CONTRACT_TYPE,
    CONF_GENERATION_TYPE,
    CONF_MONTHLY_KWH_ENTITY,
    CONF_PUNTA_SCHEDULE,
    CONF_SPOT_PRICE_ENTITY,
    CONF_USE_NATIONAL_HOLIDAYS,
    DEFAULT_PUNTA_SCHEDULE,
    DEFAULT_USE_NATIONAL_HOLIDAYS,
    DOMAIN,
    PUNTA_SCHEDULE_OPTIONS,
    ContractType,
    ExportPricing,
    GenerationType,
)
from .prices import UTE_GENERATION_PLANS

# Typed loosely: newer Home Assistant replaces voluptuous with a compatible library.
SETTINGS_SCHEMA: Any = vol.Schema(
    {
        vol.Required(CONF_CONTRACT_TYPE, default=ContractType.SIMPLE.value): vol.In(
            [ct.value for ct in ContractType]
        ),
        vol.Optional(CONF_PUNTA_SCHEDULE, default=DEFAULT_PUNTA_SCHEDULE): vol.In(
            PUNTA_SCHEDULE_OPTIONS
        ),
        vol.Optional(CONF_USE_NATIONAL_HOLIDAYS, default=DEFAULT_USE_NATIONAL_HOLIDAYS): bool,
        vol.Optional(CONF_MONTHLY_KWH_ENTITY): EntitySelector(
            EntitySelectorConfig(domain=["sensor", "input_number"])
        ),
        vol.Required(CONF_GENERATION_TYPE, default=GenerationType.NONE.value): SelectSelector(
            SelectSelectorConfig(
                options=[gt.value for gt in GenerationType],
                translation_key=CONF_GENERATION_TYPE,
            )
        ),
        vol.Optional(CONF_SPOT_PRICE_ENTITY): EntitySelector(
            EntitySelectorConfig(domain=["sensor", "input_number"])
        ),
    }
)


def _settings(user_input: dict[str, Any]) -> dict[str, Any]:
    """Return the settings to store for a submitted form."""
    return {
        **user_input,
        # Stored even when blank, so options can clear a value set during setup.
        CONF_MONTHLY_KWH_ENTITY: user_input.get(CONF_MONTHLY_KWH_ENTITY, ""),
        CONF_SPOT_PRICE_ENTITY: user_input.get(CONF_SPOT_PRICE_ENTITY, ""),
    }


def _errors(user_input: dict[str, Any]) -> dict[str, str]:
    """Return the form errors for a submitted form."""
    plans = UTE_GENERATION_PLANS.get(GenerationType(user_input[CONF_GENERATION_TYPE]), [])
    needs_spot_price = any(plan.pricing == ExportPricing.SPOT for plan in plans)
    if needs_spot_price and not user_input.get(CONF_SPOT_PRICE_ENTITY):
        return {CONF_SPOT_PRICE_ENTITY: "spot_price_entity_required"}
    return {}


class UteTarifasConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial config flow for UTE Tarifas.

    Only one instance of the integration may be configured at a time —
    ``async_set_unique_id`` + ``_abort_if_unique_id_configured`` enforce this.
    """

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the first (and only) setup step."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _errors(user_input)
            if not errors:
                return self.async_create_entry(title="UTE Tarifas", data=_settings(user_input))

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SETTINGS_SCHEMA, user_input),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> UteTarifasOptionsFlow:
        """Return the options flow handler."""
        return UteTarifasOptionsFlow()


class UteTarifasOptionsFlow(config_entries.OptionsFlow):
    """Allow the user to change any setting after the initial setup."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show and process the settings form."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _errors(user_input)
            if not errors:
                return self.async_create_entry(title="", data=_settings(user_input))

        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            current = user_input
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(SETTINGS_SCHEMA, current),
            errors=errors,
        )
