"""Switch platform for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    """Set up switches for Brændeovns-Assistent."""
    coordinator: BraendeovnCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            AutoControlSwitch(coordinator),
            RemindersSwitch(coordinator),
        ]
    )


class AutoControlSwitch(BraendeovnEntity, SwitchEntity):
    """Toggle automatic thermostat setback and ventilation heat distribution."""

    _attr_icon = "mdi:thermostat-auto"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "auto_styring", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto_control_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto_control(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_auto_control(False)


class RemindersSwitch(BraendeovnEntity, SwitchEntity):
    """Toggle refuel notifications (can be switched off for the evening)."""

    _attr_icon = "mdi:bell-ring-outline"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "paamindelser", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.reminders_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_reminders(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_reminders(False)
