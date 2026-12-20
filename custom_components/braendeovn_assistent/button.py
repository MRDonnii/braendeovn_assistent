"""Button platform for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up buttons for Brændeovns-Assistent."""
    coordinator: BraendeovnCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            LogRefuelButton(coordinator),
            StopSessionButton(coordinator),
        ]
    )


class LogRefuelButton(BraendeovnEntity, ButtonEntity):
    """Button to log newly added firewood or start a manual session."""

    _attr_icon = "mdi:fireplace"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "registrer_braende", "button")

    async def async_press(self) -> None:
        await self.coordinator.async_log_refuel()


class StopSessionButton(BraendeovnEntity, ButtonEntity):
    """Button to stop the active stove session and restore controls."""

    _attr_icon = "mdi:fireplace-off"

    def __init__(self, coordinator: BraendeovnCoordinator) -> None:
        super().__init__(coordinator, "afslut_fyring", "button")

    async def async_press(self) -> None:
        await self.coordinator.async_stop_session()
