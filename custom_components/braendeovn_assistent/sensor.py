"""Sensor platform for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ALL_PHASES, DOMAIN
from .coordinator import BraendeovnCoordinator
from .entity import BraendeovnEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors for Brændeovns-Assistent."""
    coordinator: BraendeovnCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            StovePhaseSensor(coordinator),
            StoveRiseRateSensor(coordinator),
            StovePeakTempSensor(coordinator),
            StoveDurationSensor(coordinator),
        ]
    )


class StovePhaseSensor(BraendeovnEntity, SensorEntity):
    """Current phase of the wood stove."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ALL_PHASES
    _attr_icon = "mdi:fireplace"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "tilstand", "sensor")

    @property
    def native_value(self) -> str:
        return self.coordinator.status.phase

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        st = self.coordinator.status
        return {
            "source": st.source,
            "room_temp": st.room_temp,
            "stove_temp": st.stove_temp,
            "rise_rate_c_per_h": st.rise_rate_c_per_h,
            "peak_temp": st.peak_temp,
            "room_peak_temp": st.room_peak_temp,
            "baseline_temp": st.baseline_temp,
            "duration_minutes": st.duration_minutes,
            "refuel_count": st.refuel_count,
            "manual_active": st.manual_active,
            "thermostat_setback_active": self.coordinator.thermostat_setback_active,
            "heat_distribution_active": self.coordinator.heat_distribution_active,
            "saved_thermostats": self.coordinator.saved_thermostats,
            "session_started_at": st.session_started_at.isoformat() if st.session_started_at else None,
            "last_refuel_at": st.last_refuel_at.isoformat() if st.last_refuel_at else None,
        }


class StoveRiseRateSensor(BraendeovnEntity, SensorEntity):
    """Temperature rise rate in °C/hour."""

    _attr_native_unit_of_measurement = "°C/h"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:thermometer-chevron-up"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "temperaturstigning", "sensor")

    @property
    def native_value(self) -> float:
        return self.coordinator.status.rise_rate_c_per_h


class StovePeakTempSensor(BraendeovnEntity, SensorEntity):
    """Peak temperature recorded during the current session."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:thermometer-high"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "top_temperatur", "sensor")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.status.peak_temp


class StoveDurationSensor(BraendeovnEntity, SensorEntity):
    """Active session duration in minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:timer-outline"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "varighed", "sensor")

    @property
    def native_value(self) -> float:
        return self.coordinator.status.duration_minutes
