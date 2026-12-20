"""Coordinator for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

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
    HYSTERESIS_C,
    MIN_THERMOSTAT_TEMP_C,
    PHASE_COOLING,
    PHASE_OFF,
    STORAGE_VERSION,
    UPDATE_INTERVAL_SECONDS,
)
from .engine import EngineConfig, StoveEngine, StoveStatus

_LOGGER = logging.getLogger(__name__)


def _parse_float(raw: str | None) -> float | None:
    if raw is None or raw in (STATE_UNKNOWN, STATE_UNAVAILABLE, ""):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _parse_time(raw: str, fallback: str) -> time:
    text = raw or fallback
    parts = text.split(":")
    try:
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
        second = int(parts[2]) if len(parts) > 2 else 0
        return time(hour=hour, minute=minute, second=second)
    except (ValueError, IndexError):
        fb_parts = fallback.split(":")
        return time(hour=int(fb_parts[0]), minute=int(fb_parts[1]))


def _parse_notify_services(raw: str | list[str] | None) -> list[str]:
    if not raw:
        return []
    items = raw if isinstance(raw, list) else [part.strip() for part in raw.split(",")]
    result: list[str] = []
    for item in items:
        if not item:
            continue
        service = item.removeprefix("notify.").strip()
        if service:
            result.append(service)
    return result


class BraendeovnCoordinator:
    """Coordinates stove detection, thermostat setback, heat distribution, and reminders."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.signal_name = f"{DOMAIN}_update_{entry.entry_id}"
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._engine = StoveEngine(self._build_engine_config())
        self._status: StoveStatus = self._engine.status(dt_util.utcnow())

        self._auto_control_enabled: bool = True
        self._reminders_enabled: bool = True
        self._saved_thermostats: dict[str, dict[str, Any]] = {}
        self._thermostat_setback_active: bool = False
        self._saved_ventilation: dict[str, Any] | None = None
        self._heat_distribution_active: bool = False
        self._last_refuel_notified_at: datetime | None = None
        self._unsubs: list[Any] = []

    def _cfg(self, key: str, default: Any = None) -> Any:
        if key in self.entry.options:
            return self.entry.options[key]
        return self.entry.data.get(key, default)

    def _build_engine_config(self) -> EngineConfig:
        return EngineConfig(
            rise_rate_threshold=float(self._cfg(CONF_RISE_RATE_THRESHOLD, DEFAULT_RISE_RATE_THRESHOLD)),
            overtemp_threshold=float(self._cfg(CONF_OVERTEMP_THRESHOLD, DEFAULT_OVERTEMP_THRESHOLD)),
            refuel_drop_c=float(self._cfg(CONF_REFUEL_DROP_C, DEFAULT_REFUEL_DROP_C)),
            stove_active_temp=float(self._cfg(CONF_STOVE_ACTIVE_TEMP, DEFAULT_STOVE_ACTIVE_TEMP)),
        )

    @property
    def status(self) -> StoveStatus:
        """Latest stove status snapshot."""
        return self._status

    @property
    def auto_control_enabled(self) -> bool:
        """Whether automatic thermostat setback & heat distribution are enabled."""
        return self._auto_control_enabled

    @property
    def reminders_enabled(self) -> bool:
        """Whether refuel notifications are enabled."""
        return self._reminders_enabled

    @property
    def thermostat_setback_active(self) -> bool:
        """Whether thermostats are currently reduced."""
        return self._thermostat_setback_active

    @property
    def heat_distribution_active(self) -> bool:
        """Whether heat distribution / ventilation boost is currently active."""
        return self._heat_distribution_active

    @property
    def saved_thermostats(self) -> dict[str, dict[str, Any]]:
        """Saved thermostat setpoints waiting for restoration."""
        return dict(self._saved_thermostats)

    async def async_start(self) -> None:
        """Load persisted state, attach listeners, and run initial evaluation."""
        await self._async_load_store()
        self._engine.update_config(self._build_engine_config())

        tracked: list[str] = []
        room_entity = self._cfg(CONF_ROOM_TEMP_ENTITY)
        if room_entity:
            tracked.append(room_entity)
        stove_entity = self._cfg(CONF_STOVE_TEMP_ENTITY)
        if stove_entity:
            tracked.append(stove_entity)

        if tracked:
            self._unsubs.append(
                async_track_state_change_event(self.hass, tracked, self._async_handle_temp_event)
            )

        self._unsubs.append(
            async_track_time_interval(
                self.hass,
                self._async_periodic_tick,
                timedelta(seconds=UPDATE_INTERVAL_SECONDS),
            )
        )

        await self.async_evaluate()

    async def async_stop(self) -> None:
        """Detach listeners."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    async def _async_load_store(self) -> None:
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        self._auto_control_enabled = bool(data.get("auto_control_enabled", True))
        self._reminders_enabled = bool(data.get("reminders_enabled", True))
        saved_therms = data.get("saved_thermostats")
        if isinstance(saved_therms, dict):
            self._saved_thermostats = saved_therms
        self._thermostat_setback_active = bool(data.get("thermostat_setback_active", bool(self._saved_thermostats)))
        saved_vent = data.get("saved_ventilation")
        if isinstance(saved_vent, dict):
            self._saved_ventilation = saved_vent
        self._heat_distribution_active = bool(data.get("heat_distribution_active", False))
        last_notified = data.get("last_refuel_notified_at")
        if isinstance(last_notified, str):
            self._last_refuel_notified_at = dt_util.parse_datetime(last_notified)

    async def _async_save_store(self) -> None:
        await self._store.async_save(
            {
                "auto_control_enabled": self._auto_control_enabled,
                "reminders_enabled": self._reminders_enabled,
                "saved_thermostats": self._saved_thermostats,
                "thermostat_setback_active": self._thermostat_setback_active,
                "saved_ventilation": self._saved_ventilation,
                "heat_distribution_active": self._heat_distribution_active,
                "last_refuel_notified_at": (
                    self._last_refuel_notified_at.isoformat() if self._last_refuel_notified_at else None
                ),
            }
        )

    def _read_sensor_temp(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        return _parse_float(state.state)

    @callback
    def _async_handle_temp_event(self, _event: Event) -> None:
        self.hass.async_create_task(self.async_evaluate())

    async def _async_periodic_tick(self, now: datetime) -> None:
        await self.async_evaluate(now=now)

    async def async_evaluate(self, now: datetime | None = None) -> StoveStatus:
        """Read current sensors, advance engine, apply controls and notifications."""
        current_now = now or dt_util.utcnow()
        room_temp = self._read_sensor_temp(self._cfg(CONF_ROOM_TEMP_ENTITY))
        stove_temp = self._read_sensor_temp(self._cfg(CONF_STOVE_TEMP_ENTITY))

        self._status = self._engine.update(current_now, room_temp=room_temp, stove_temp=stove_temp)
        await self._async_apply_controls(current_now)
        await self._async_maybe_notify_refuel(current_now)
        async_dispatcher_send(self.hass, self.signal_name)
        return self._status

    async def async_log_refuel(self, now: datetime | None = None) -> StoveStatus:
        """Manually log firewood added (button or service)."""
        current_now = now or dt_util.utcnow()
        room_temp = self._read_sensor_temp(self._cfg(CONF_ROOM_TEMP_ENTITY))
        stove_temp = self._read_sensor_temp(self._cfg(CONF_STOVE_TEMP_ENTITY))
        if room_temp is not None or stove_temp is not None:
            self._engine.update(current_now, room_temp=room_temp, stove_temp=stove_temp)
        self._status = self._engine.log_refuel(current_now)
        self._last_refuel_notified_at = None
        await self._async_save_store()
        await self._async_apply_controls(current_now)
        async_dispatcher_send(self.hass, self.signal_name)
        return self._status

    async def async_stop_session(self, now: datetime | None = None) -> StoveStatus:
        """Manually stop the active session and restore thermostats/ventilation."""
        current_now = now or dt_util.utcnow()
        self._status = self._engine.stop_session(current_now)
        self._last_refuel_notified_at = None
        await self._async_restore_thermostats()
        await self._async_restore_ventilation()
        await self._async_save_store()
        async_dispatcher_send(self.hass, self.signal_name)
        return self._status

    async def async_set_auto_control(self, enabled: bool) -> None:
        """Enable or disable automatic thermostat & heat distribution control."""
        self._auto_control_enabled = enabled
        if not enabled:
            await self._async_restore_thermostats()
            await self._async_restore_ventilation()
        else:
            await self._async_apply_controls(dt_util.utcnow())
        await self._async_save_store()
        async_dispatcher_send(self.hass, self.signal_name)

    async def async_set_reminders(self, enabled: bool) -> None:
        """Enable or disable refuel reminders (also acts as mute-for-evening toggle)."""
        self._reminders_enabled = enabled
        await self._async_save_store()
        async_dispatcher_send(self.hass, self.signal_name)

    async def _async_apply_controls(self, _now: datetime) -> None:
        overtemp = float(self._cfg(CONF_OVERTEMP_THRESHOLD, DEFAULT_OVERTEMP_THRESHOLD))
        room_temp = self._status.room_temp

        if not self._auto_control_enabled or self._status.phase == PHASE_OFF:
            await self._async_restore_thermostats()
            await self._async_restore_ventilation()
            return

        if self._status.active and room_temp is not None and room_temp >= overtemp:
            await self._async_activate_thermostat_setback()
            await self._async_activate_ventilation()
            return

        if (
            self._status.phase == PHASE_COOLING
            and room_temp is not None
            and room_temp <= overtemp - HYSTERESIS_C
        ):
            await self._async_restore_thermostats()
            await self._async_restore_ventilation()

    async def _async_activate_thermostat_setback(self) -> None:
        thermostats: list[str] = list(self._cfg(CONF_THERMOSTAT_ENTITIES, []) or [])
        if not thermostats:
            return
        setback_c = float(self._cfg(CONF_THERMOSTAT_SETBACK_C, DEFAULT_THERMOSTAT_SETBACK_C))
        changed = False

        for entity_id in thermostats:
            if entity_id in self._saved_thermostats:
                continue
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            orig_temp = state.attributes.get("temperature")
            if orig_temp is None:
                continue
            try:
                orig_val = float(orig_temp)
            except (TypeError, ValueError):
                continue

            self._saved_thermostats[entity_id] = {"temperature": orig_val}
            changed = True
            # Persist before changing thermostat so original setpoint survives restart
            await self._async_save_store()

            target = round(max(MIN_THERMOSTAT_TEMP_C, orig_val - setback_c), 1)
            await self.hass.services.async_call(
                "climate",
                "set_temperature",
                {"entity_id": entity_id, "temperature": target},
                blocking=True,
            )

        if self._saved_thermostats and not self._thermostat_setback_active:
            self._thermostat_setback_active = True
            changed = True

        if changed:
            await self._async_save_store()

    async def _async_restore_thermostats(self) -> None:
        if not self._saved_thermostats and not self._thermostat_setback_active:
            return

        for entity_id, saved in list(self._saved_thermostats.items()):
            orig_temp = saved.get("temperature")
            if orig_temp is not None:
                try:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": entity_id, "temperature": float(orig_temp)},
                        blocking=True,
                    )
                except Exception:  # noqa: BLE001
                    _LOGGER.warning("Kunne ikke gendanne termostat %s", entity_id, exc_info=True)

        self._saved_thermostats.clear()
        self._thermostat_setback_active = False
        await self._async_save_store()

    async def _async_activate_ventilation(self) -> None:
        entity_id: str | None = self._cfg(CONF_VENTILATION_ENTITY)
        if not entity_id or self._heat_distribution_active:
            return

        domain = entity_id.split(".", maxsplit=1)[0]
        state = self.hass.states.get(entity_id)
        prev_state = state.state if state is not None else None
        self._saved_ventilation = {"entity_id": entity_id, "domain": domain, "state": prev_state}
        self._heat_distribution_active = True
        await self._async_save_store()

        if domain == "fan":
            await self.hass.services.async_call("fan", "turn_on", {"entity_id": entity_id}, blocking=True)
        elif domain == "switch":
            await self.hass.services.async_call("switch", "turn_on", {"entity_id": entity_id}, blocking=True)
        elif domain == "select":
            active_opt = str(self._cfg(CONF_VENTILATION_ACTIVE_OPTION, DEFAULT_VENTILATION_ACTIVE_OPTION) or "").strip()
            if active_opt:
                await self.hass.services.async_call(
                    "select",
                    "select_option",
                    {"entity_id": entity_id, "option": active_opt},
                    blocking=True,
                )

    async def _async_restore_ventilation(self) -> None:
        if not self._heat_distribution_active and self._saved_ventilation is None:
            return

        saved = self._saved_ventilation
        if isinstance(saved, dict):
            entity_id = saved.get("entity_id")
            domain = saved.get("domain")
            prev_state = saved.get("state")
            if entity_id and domain:
                try:
                    if domain == "fan" and prev_state != "on":
                        await self.hass.services.async_call(
                            "fan", "turn_off", {"entity_id": entity_id}, blocking=True
                        )
                    elif domain == "switch" and prev_state != "on":
                        await self.hass.services.async_call(
                            "switch", "turn_off", {"entity_id": entity_id}, blocking=True
                        )
                    elif domain == "select":
                        restore_opt = str(
                            self._cfg(CONF_VENTILATION_RESTORE_OPTION, DEFAULT_VENTILATION_RESTORE_OPTION) or ""
                        ).strip()
                        target_opt = restore_opt or (
                            prev_state if prev_state not in (None, STATE_UNKNOWN, STATE_UNAVAILABLE) else ""
                        )
                        if target_opt:
                            await self.hass.services.async_call(
                                "select",
                                "select_option",
                                {"entity_id": entity_id, "option": target_opt},
                                blocking=True,
                            )
                except Exception:  # noqa: BLE001
                    _LOGGER.warning("Kunne ikke gendanne varmefordeling %s", entity_id, exc_info=True)

        self._saved_ventilation = None
        self._heat_distribution_active = False
        await self._async_save_store()

    def _in_quiet_hours(self, now: datetime) -> bool:
        start = _parse_time(
            str(self._cfg(CONF_QUIET_HOURS_START, DEFAULT_QUIET_HOURS_START)),
            DEFAULT_QUIET_HOURS_START,
        )
        end = _parse_time(
            str(self._cfg(CONF_QUIET_HOURS_END, DEFAULT_QUIET_HOURS_END)),
            DEFAULT_QUIET_HOURS_END,
        )
        if start == end:
            return False
        local_time = dt_util.as_local(now).time().replace(tzinfo=None)
        if start < end:
            return start <= local_time < end
        return local_time >= start or local_time < end

    async def _async_maybe_notify_refuel(self, now: datetime) -> None:
        if not self._status.needs_refuel or not self._reminders_enabled:
            return
        if self._in_quiet_hours(now):
            return

        services = _parse_notify_services(self._cfg(CONF_NOTIFY_SERVICES))
        if not services:
            return

        cooldown_min = int(self._cfg(CONF_REMINDER_COOLDOWN_MIN, DEFAULT_REMINDER_COOLDOWN_MIN))
        if self._last_refuel_notified_at is not None and (now - self._last_refuel_notified_at) < timedelta(
            minutes=cooldown_min
        ):
            return

        peak = self._status.peak_temp
        current = self._status.stove_temp if self._status.source == "stove" else self._status.room_temp
        msg = "Tid til at lægge nyt brænde på brændeovnen."
        if current is not None and peak is not None:
            msg = (
                f"Tid til at lægge nyt brænde på brændeovnen "
                f"(aktuel {current:.1f} °C, top {peak:.1f} °C)."
            )

        for service in services:
            try:
                await self.hass.services.async_call(
                    "notify",
                    service,
                    {
                        "title": "Brændeovns-Assistent",
                        "message": msg,
                    },
                    blocking=True,
                )
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Kunne ikke sende notifikation til notify.%s", service, exc_info=True)

        self._last_refuel_notified_at = now
        await self._async_save_store()
