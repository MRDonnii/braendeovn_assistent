"""Binary sensor platform for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import BraendeovnCoordinator
from .entity import BraendeovnEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors for Brændeovns-Assistent."""
    coordinator: BraendeovnCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            StoveActiveBinarySensor(coordinator),
            StoveRefuelBinarySensor(coordinator),
            StoveHeatDistributionBinarySensor(coordinator),
        ]
    )


class StoveActiveBinarySensor(BraendeovnEntity, BinarySensorEntity):
    """True when the wood stove is actively lighting, burning, or ready for refuel."""

    _attr_device_class = BinarySensorDeviceClass.HEAT
    _attr_icon = "mdi:fire"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "aktiv", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.status.active


class StoveRefuelBinarySensor(BraendeovnEntity, BinarySensorEntity):
    """True when it is optimal to add more firewood."""

    _attr_icon = "mdi:wood"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "tid_til_braende", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.status.needs_refuel


class StoveHeatDistributionBinarySensor(BraendeovnEntity, BinarySensorEntity):
    """True when thermostat setback or ventilation heat distribution is active."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:fan"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "varmefordeling", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.heat_distribution_active or self.coordinator.thermostat_setback_active
