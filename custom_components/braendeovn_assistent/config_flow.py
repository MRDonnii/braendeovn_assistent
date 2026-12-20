"""Config flow and options flow for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_NOTIFY_SERVICES,
    CONF_OVERTEMP_THRESHOLD,
    CONF_QUIET_HOURS_END,
    CONF_QUIET_HOURS_START,
    CONF_REFUEL_DROP_C,
    CONF_REMINDER_COOLDOWN_MIN,
    CONF_RISE_RATE_THRESHOLD,
    CONF_ROOM_TEMP_ENTITY,
    CONF_STOVE_ACTIVE_TEMP,
    CONF_STOVE_TEMP_ENTITY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_THERMOSTAT_SETBACK_C,
    CONF_VENTILATION_ACTIVE_OPTION,
    CONF_VENTILATION_ENTITY,
    CONF_VENTILATION_RESTORE_OPTION,
    DEFAULT_OVERTEMP_THRESHOLD,
    DEFAULT_QUIET_HOURS_END,
    DEFAULT_QUIET_HOURS_START,
    DEFAULT_REFUEL_DROP_C,
    DEFAULT_REMINDER_COOLDOWN_MIN,
    DEFAULT_RISE_RATE_THRESHOLD,
    DEFAULT_STOVE_ACTIVE_TEMP,
    DEFAULT_THERMOSTAT_SETBACK_C,
    DEFAULT_VENTILATION_ACTIVE_OPTION,
    DEFAULT_VENTILATION_RESTORE_OPTION,
    DOMAIN,
    NAME,
)


def _opt_entity(key: str, defaults: dict[str, Any]) -> vol.Optional:
    if defaults.get(key):
        return vol.Optional(key, description={"suggested_value": defaults[key]})
    return vol.Optional(key)


def _sensors_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            _opt_entity(CONF_ROOM_TEMP_ENTITY, defaults): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
            ),
            _opt_entity(CONF_STOVE_TEMP_ENTITY, defaults): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
            ),
            vol.Optional(
                CONF_THERMOSTAT_ENTITIES,
                default=defaults.get(CONF_THERMOSTAT_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="climate", multiple=True)
            ),
            _opt_entity(CONF_VENTILATION_ENTITY, defaults): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["fan", "switch", "select"])
            ),
            vol.Optional(
                CONF_VENTILATION_ACTIVE_OPTION,
                default=defaults.get(CONF_VENTILATION_ACTIVE_OPTION, DEFAULT_VENTILATION_ACTIVE_OPTION),
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)),
            vol.Optional(
                CONF_VENTILATION_RESTORE_OPTION,
                default=defaults.get(CONF_VENTILATION_RESTORE_OPTION, DEFAULT_VENTILATION_RESTORE_OPTION),
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)),
        }
    )


def _thresholds_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_RISE_RATE_THRESHOLD,
                default=defaults.get(CONF_RISE_RATE_THRESHOLD, DEFAULT_RISE_RATE_THRESHOLD),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.2,
                    max=30.0,
                    step=0.1,
                    unit_of_measurement="°C/h",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_OVERTEMP_THRESHOLD,
                default=defaults.get(CONF_OVERTEMP_THRESHOLD, DEFAULT_OVERTEMP_THRESHOLD),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=16.0,
                    max=32.0,
                    step=0.5,
                    unit_of_measurement="°C",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_REFUEL_DROP_C,
                default=defaults.get(CONF_REFUEL_DROP_C, DEFAULT_REFUEL_DROP_C),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.2,
                    max=50.0,
                    step=0.1,
                    unit_of_measurement="°C",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_THERMOSTAT_SETBACK_C,
                default=defaults.get(CONF_THERMOSTAT_SETBACK_C, DEFAULT_THERMOSTAT_SETBACK_C),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.5,
                    max=10.0,
                    step=0.5,
                    unit_of_measurement="°C",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_STOVE_ACTIVE_TEMP,
                default=defaults.get(CONF_STOVE_ACTIVE_TEMP, DEFAULT_STOVE_ACTIVE_TEMP),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=25.0,
                    max=250.0,
                    step=1.0,
                    unit_of_measurement="°C",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


def _notifications_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_NOTIFY_SERVICES,
                default=defaults.get(CONF_NOTIFY_SERVICES, ""),
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)),
            vol.Required(
                CONF_QUIET_HOURS_START,
                default=defaults.get(CONF_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_START),
            ): selector.TimeSelector(),
            vol.Required(
                CONF_QUIET_HOURS_END,
                default=defaults.get(CONF_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_END),
            ): selector.TimeSelector(),
            vol.Required(
                CONF_REMINDER_COOLDOWN_MIN,
                default=defaults.get(CONF_REMINDER_COOLDOWN_MIN, DEFAULT_REMINDER_COOLDOWN_MIN),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=5,
                    max=180,
                    step=5,
                    unit_of_measurement="min",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
        }
    )


def _validate_sensors(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not user_input.get(CONF_ROOM_TEMP_ENTITY) and not user_input.get(CONF_STOVE_TEMP_ENTITY):
        errors["base"] = "no_temp_sensor"
    vent = user_input.get(CONF_VENTILATION_ENTITY, "")
    if vent and vent.startswith("select.") and not str(user_input.get(CONF_VENTILATION_ACTIVE_OPTION, "")).strip():
        errors[CONF_VENTILATION_ACTIVE_OPTION] = "select_option_required"
    return errors


class BraendeovnConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle config flow for Brændeovns- & Varmefordelings-Assistent."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 1: Temperature sensors, thermostats, and ventilation."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_sensors(user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_thresholds()

        return self.async_show_form(
            step_id="user",
            data_schema=_sensors_schema(user_input or self._data),
            errors=errors,
        )

    async def async_step_thresholds(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 2: Detection and thermostat/ventilation thresholds."""
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_notifications()

        return self.async_show_form(
            step_id="thresholds",
            data_schema=_thresholds_schema(self._data),
        )

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 3: Notifications and quiet hours."""
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title=NAME, data=self._data)

        return self.async_show_form(
            step_id="notifications",
            data_schema=_notifications_schema(self._data),
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> BraendeovnOptionsFlow:
        """Return the options flow handler."""
        return BraendeovnOptionsFlow()


class BraendeovnOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Brændeovns- & Varmefordelings-Assistent."""

    def _current(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Show options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["sensors", "thresholds", "notifications"],
        )

    async def async_step_sensors(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Update sensors, thermostats, and ventilation."""
        current = self._current()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_sensors(user_input)
            if not errors:
                updated = {**current}
                for key in (
                    CONF_ROOM_TEMP_ENTITY,
                    CONF_STOVE_TEMP_ENTITY,
                    CONF_VENTILATION_ENTITY,
                ):
                    if user_input.get(key):
                        updated[key] = user_input[key]
                    else:
                        updated.pop(key, None)
                updated[CONF_THERMOSTAT_ENTITIES] = user_input.get(CONF_THERMOSTAT_ENTITIES, [])
                updated[CONF_VENTILATION_ACTIVE_OPTION] = user_input.get(
                    CONF_VENTILATION_ACTIVE_OPTION, DEFAULT_VENTILATION_ACTIVE_OPTION
                )
                updated[CONF_VENTILATION_RESTORE_OPTION] = user_input.get(
                    CONF_VENTILATION_RESTORE_OPTION, DEFAULT_VENTILATION_RESTORE_OPTION
                )
                return self.async_create_entry(title="", data=updated)

        return self.async_show_form(
            step_id="sensors",
            data_schema=_sensors_schema(user_input or current),
            errors=errors,
        )

    async def async_step_thresholds(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Update detection and control thresholds."""
        current = self._current()
        if user_input is not None:
            return self.async_create_entry(title="", data={**current, **user_input})

        return self.async_show_form(
            step_id="thresholds",
            data_schema=_thresholds_schema(current),
        )

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Update notification services and quiet hours."""
        current = self._current()
        if user_input is not None:
            return self.async_create_entry(title="", data={**current, **user_input})

        return self.async_show_form(
            step_id="notifications",
            data_schema=_notifications_schema(current),
        )
