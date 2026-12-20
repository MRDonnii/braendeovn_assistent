"""Coordinator tests for thermostat setback, heat distribution, persistence, and notifications."""

from datetime import UTC, datetime, timedelta

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.braendeovn_assistent.const import (
    CONF_NOTIFY_SERVICES,
    CONF_OVERTEMP_THRESHOLD,
    CONF_QUIET_HOURS_END,
    CONF_QUIET_HOURS_START,
    CONF_REFUEL_DROP_C,
    CONF_REMINDER_COOLDOWN_MIN,
    CONF_RISE_RATE_THRESHOLD,
    CONF_ROOM_TEMP_ENTITY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_THERMOSTAT_SETBACK_C,
    CONF_VENTILATION_ACTIVE_OPTION,
    CONF_VENTILATION_ENTITY,
    CONF_VENTILATION_RESTORE_OPTION,
    DOMAIN,
    PHASE_BURNING,
    PHASE_REFUEL,
)


async def test_thermostat_setback_and_fan_restore_with_persistence(hass, freezer):
    freezer.move_to(datetime(2026, 1, 15, 18, 0, tzinfo=UTC))
    climate_calls = async_mock_service(hass, "climate", "set_temperature")
    fan_on_calls = async_mock_service(hass, "fan", "turn_on")
    fan_off_calls = async_mock_service(hass, "fan", "turn_off")

    hass.states.async_set("sensor.room_temp", "21.0")
    hass.states.async_set("climate.room_radiator", "heat", {"temperature": 21.5})
    hass.states.async_set("fan.heat_fan", "off")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_ROOM_TEMP_ENTITY: "sensor.room_temp",
            CONF_THERMOSTAT_ENTITIES: ["climate.room_radiator"],
            CONF_VENTILATION_ENTITY: "fan.heat_fan",
            CONF_RISE_RATE_THRESHOLD: 1.5,
            CONF_OVERTEMP_THRESHOLD: 23.0,
            CONF_THERMOSTAT_SETBACK_C: 3.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][entry.entry_id]

    # Rapid rise to 23.5 °C -> lighting/burning + overtemp -> setback & fan on
    freezer.tick(timedelta(minutes=10))
    hass.states.async_set("sensor.room_temp", "23.5")
    await hass.async_block_till_done()

    assert coordinator.thermostat_setback_active is True
    assert coordinator.heat_distribution_active is True
    assert hass.states.get("binary_sensor.braendeovn_assistent_varmefordeling").state == "on"
    assert len(climate_calls) == 1
    assert climate_calls[0].data == {"entity_id": "climate.room_radiator", "temperature": 18.5}
    assert len(fan_on_calls) == 1

    # Simulate HA reload while setback is active -> saved setpoint survives via Store and restores on idle reload
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reloaded = hass.data[DOMAIN][entry.entry_id]
    assert reloaded.thermostat_setback_active is False
    assert reloaded.saved_thermostats == {}
    assert len(climate_calls) == 2
    assert climate_calls[-1].data == {"entity_id": "climate.room_radiator", "temperature": 21.5}
    assert len(fan_off_calls) == 1


async def test_select_ventilation_and_auto_switch_restore(hass, freezer):
    freezer.move_to(datetime(2026, 1, 15, 18, 0, tzinfo=UTC))
    select_calls = async_mock_service(hass, "select", "select_option")

    hass.states.async_set("sensor.room_temp", "21.0")
    hass.states.async_set("select.hrv_mode", "Off", {"options": ["Off", "Fireplace"]})

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_ROOM_TEMP_ENTITY: "sensor.room_temp",
            CONF_VENTILATION_ENTITY: "select.hrv_mode",
            CONF_VENTILATION_ACTIVE_OPTION: "Fireplace",
            CONF_VENTILATION_RESTORE_OPTION: "Off",
            CONF_OVERTEMP_THRESHOLD: 23.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    freezer.tick(timedelta(minutes=10))
    hass.states.async_set("sensor.room_temp", "23.5")
    await hass.async_block_till_done()

    assert len(select_calls) == 1
    assert select_calls[0].data == {"entity_id": "select.hrv_mode", "option": "Fireplace"}

    # Disabling auto_styring switch immediately restores select entity
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.braendeovn_assistent_auto_styring"},
        blocking=True,
    )
    assert len(select_calls) == 2
    assert select_calls[1].data == {"entity_id": "select.hrv_mode", "option": "Off"}
    assert hass.states.get("binary_sensor.braendeovn_assistent_varmefordeling").state == "off"


async def test_refuel_notifications_rate_limit_and_quiet_hours(hass, freezer):
    # HA test timezone defaults to US/Pacific (UTC-8), so 20:00 UTC = 12:00 local (daytime)
    freezer.move_to(datetime(2026, 1, 15, 20, 0, tzinfo=UTC))
    notify_calls = async_mock_service(hass, "notify", "mobile_app_phone")

    hass.states.async_set("sensor.room_temp", "20.5")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_ROOM_TEMP_ENTITY: "sensor.room_temp",
            CONF_RISE_RATE_THRESHOLD: 1.5,
            CONF_OVERTEMP_THRESHOLD: 23.0,
            CONF_REFUEL_DROP_C: 0.8,
            CONF_NOTIFY_SERVICES: "notify.mobile_app_phone",
            CONF_QUIET_HOURS_START: "22:00:00",
            CONF_QUIET_HOURS_END: "07:00:00",
            CONF_REMINDER_COOLDOWN_MIN: 20,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][entry.entry_id]

    freezer.tick(timedelta(minutes=5))
    hass.states.async_set("sensor.room_temp", "21.0")
    await hass.async_block_till_done()

    freezer.tick(timedelta(minutes=10))
    hass.states.async_set("sensor.room_temp", "23.5")
    await hass.async_block_till_done()
    assert coordinator.status.phase == PHASE_BURNING

    # Drop -> refuel -> sends first notification
    freezer.tick(timedelta(minutes=15))
    hass.states.async_set("sensor.room_temp", "22.5")
    await hass.async_block_till_done()
    assert coordinator.status.phase == PHASE_REFUEL
    assert hass.states.get("binary_sensor.braendeovn_assistent_tid_til_braende").state == "on"
    assert len(notify_calls) == 1

    # Within 20 min cooldown -> no second notification
    freezer.tick(timedelta(minutes=10))
    await coordinator.async_evaluate()
    assert len(notify_calls) == 1

    # After cooldown -> sends second notification
    freezer.tick(timedelta(minutes=15))
    await coordinator.async_evaluate()
    assert len(notify_calls) == 2

    # During quiet hours (07:00 UTC next day = 23:00 local US/Pacific) -> suppressed
    freezer.move_to(datetime(2026, 1, 16, 7, 0, tzinfo=UTC))
    await coordinator.async_evaluate()
    assert len(notify_calls) == 2
