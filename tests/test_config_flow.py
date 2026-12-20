"""Config flow and options flow tests for Brændeovns- & Varmefordelings-Assistent."""

import voluptuous_serialize
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv

from custom_components.braendeovn_assistent.const import (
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
    DOMAIN,
)


def _assert_serializable(flow_result):
    voluptuous_serialize.convert(flow_result["data_schema"], custom_serializer=cv.custom_serializer)


async def test_full_config_flow_validation_and_single_instance(hass):
    hass.states.async_set(
        "sensor.living_room_temperature",
        "21.5",
        {"device_class": "temperature", "unit_of_measurement": "°C"},
    )
    hass.states.async_set("climate.living_room", "heat", {"temperature": 21.0})
    hass.states.async_set("select.hrv_fireplace_mode", "Off", {"options": ["Off", "15 min"]})

    # Step 1
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    _assert_serializable(result)

    # Error when no temperature sensor is chosen
    bad = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert bad["errors"] == {"base": "no_temp_sensor"}

    # Error when select ventilation entity has no active option
    bad_select = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_ROOM_TEMP_ENTITY: "sensor.living_room_temperature",
            CONF_VENTILATION_ENTITY: "select.hrv_fireplace_mode",
        },
    )
    assert bad_select["errors"] == {CONF_VENTILATION_ACTIVE_OPTION: "select_option_required"}

    # Valid step 1 -> step 2
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_ROOM_TEMP_ENTITY: "sensor.living_room_temperature",
            CONF_THERMOSTAT_ENTITIES: ["climate.living_room"],
            CONF_VENTILATION_ENTITY: "select.hrv_fireplace_mode",
            CONF_VENTILATION_ACTIVE_OPTION: "15 min",
            CONF_VENTILATION_RESTORE_OPTION: "Off",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "thresholds"
    _assert_serializable(result)

    # Valid step 2 -> step 3
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_RISE_RATE_THRESHOLD: 1.8,
            CONF_OVERTEMP_THRESHOLD: 23.5,
            CONF_REFUEL_DROP_C: 0.9,
            CONF_THERMOSTAT_SETBACK_C: 3.0,
            CONF_STOVE_ACTIVE_TEMP: 50.0,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "notifications"
    _assert_serializable(result)

    # Complete step 3
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NOTIFY_SERVICES: "notify.mobile_app_phone",
            CONF_QUIET_HOURS_START: "22:30:00",
            CONF_QUIET_HOURS_END: "07:00:00",
            CONF_REMINDER_COOLDOWN_MIN: 25,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_ROOM_TEMP_ENTITY] == "sensor.living_room_temperature"
    assert result["data"][CONF_OVERTEMP_THRESHOLD] == 23.5

    # Single instance guard
    second = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "single_instance_allowed"


async def test_options_flow(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_ROOM_TEMP_ENTITY: "sensor.living_room_temperature",
            CONF_OVERTEMP_THRESHOLD: 23.0,
        },
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Open options menu
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"

    # Update thresholds
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "thresholds"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "thresholds"
    _assert_serializable(result)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_RISE_RATE_THRESHOLD: 2.0,
            CONF_OVERTEMP_THRESHOLD: 24.0,
            CONF_REFUEL_DROP_C: 1.0,
            CONF_THERMOSTAT_SETBACK_C: 4.0,
            CONF_STOVE_ACTIVE_TEMP: 55.0,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_OVERTEMP_THRESHOLD] == 24.0

    # Update sensors option (add stove sensor)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "sensors"},
    )
    assert result["type"] is FlowResultType.FORM
    _assert_serializable(result)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_ROOM_TEMP_ENTITY: "sensor.living_room_temperature",
            CONF_STOVE_TEMP_ENTITY: "sensor.stove_flue_temperature",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_STOVE_TEMP_ENTITY] == "sensor.stove_flue_temperature"
