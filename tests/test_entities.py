"""Entity and service tests for Brændeovns- & Varmefordelings-Assistent."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.braendeovn_assistent.const import (
    CONF_ROOM_TEMP_ENTITY,
    DOMAIN,
    PHASE_LIGHTING,
    PHASE_OFF,
    SERVICE_LOG_REFUEL,
    SERVICE_STOP_SESSION,
)


async def test_all_entities_created_and_buttons_switches_services(hass):
    hass.states.async_set("sensor.living_room_temperature", "21.0")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_ROOM_TEMP_ENTITY: "sensor.living_room_temperature"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    expected_entities = [
        "sensor.braendeovn_assistent_tilstand",
        "sensor.braendeovn_assistent_temperaturstigning",
        "sensor.braendeovn_assistent_top_temperatur",
        "sensor.braendeovn_assistent_varighed",
        "binary_sensor.braendeovn_assistent_aktiv",
        "binary_sensor.braendeovn_assistent_tid_til_braende",
        "binary_sensor.braendeovn_assistent_varmefordeling",
        "switch.braendeovn_assistent_auto_styring",
        "switch.braendeovn_assistent_paamindelser",
        "button.braendeovn_assistent_registrer_braende",
        "button.braendeovn_assistent_afslut_fyring",
    ]
    for entity_id in expected_entities:
        assert hass.states.get(entity_id) is not None, f"Missing {entity_id}"

    assert hass.states.get("sensor.braendeovn_assistent_tilstand").state == PHASE_OFF
    assert hass.states.get("binary_sensor.braendeovn_assistent_aktiv").state == "off"
    assert hass.states.get("switch.braendeovn_assistent_auto_styring").state == "on"
    assert hass.states.get("switch.braendeovn_assistent_paamindelser").state == "on"

    # Press log_refuel button -> starts manual session
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.braendeovn_assistent_registrer_braende"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.braendeovn_assistent_tilstand").state == PHASE_LIGHTING
    assert hass.states.get("binary_sensor.braendeovn_assistent_aktiv").state == "on"

    # Toggle switches off and on
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.braendeovn_assistent_paamindelser"},
        blocking=True,
    )
    assert hass.states.get("switch.braendeovn_assistent_paamindelser").state == "off"

    # Press stop button -> back to off
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.braendeovn_assistent_afslut_fyring"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.braendeovn_assistent_tilstand").state == PHASE_OFF

    # Domain services
    await hass.services.async_call(DOMAIN, SERVICE_LOG_REFUEL, {}, blocking=True)
    assert hass.states.get("sensor.braendeovn_assistent_tilstand").state == PHASE_LIGHTING

    await hass.services.async_call(DOMAIN, SERVICE_STOP_SESSION, {}, blocking=True)
    assert hass.states.get("sensor.braendeovn_assistent_tilstand").state == PHASE_OFF

    # Clean unload removes domain services
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, SERVICE_LOG_REFUEL)
    assert not hass.services.has_service(DOMAIN, SERVICE_STOP_SESSION)
