"""Brændeovns- & Varmefordelings-Assistent integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall

from .const import DOMAIN, PLATFORMS, SERVICE_LOG_REFUEL, SERVICE_STOP_SESSION
from .coordinator import BraendeovnCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Brændeovns- & Varmefordelings-Assistent from a config entry."""
    coordinator = BraendeovnCoordinator(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await coordinator.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    _async_register_services(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    coordinator: BraendeovnCoordinator | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if coordinator is not None:
        await coordinator.async_stop()

    if not hass.data.get(DOMAIN):
        for service in (SERVICE_LOG_REFUEL, SERVICE_STOP_SESSION):
            if hass.services.has_service(DOMAIN, service):
                hass.services.async_remove(DOMAIN, service)

    return unload_ok


def _async_register_services(hass: HomeAssistant) -> None:
    """Register domain services once."""

    async def _handle_log_refuel(_call: ServiceCall) -> None:
        for coordinator in list(hass.data.get(DOMAIN, {}).values()):
            await coordinator.async_log_refuel()

    async def _handle_stop_session(_call: ServiceCall) -> None:
        for coordinator in list(hass.data.get(DOMAIN, {}).values()):
            await coordinator.async_stop_session()

    if not hass.services.has_service(DOMAIN, SERVICE_LOG_REFUEL):
        hass.services.async_register(DOMAIN, SERVICE_LOG_REFUEL, _handle_log_refuel)
    if not hass.services.has_service(DOMAIN, SERVICE_STOP_SESSION):
        hass.services.async_register(DOMAIN, SERVICE_STOP_SESSION, _handle_stop_session)
