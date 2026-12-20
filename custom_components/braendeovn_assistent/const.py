"""Constants for Brændeovns- & Varmefordelings-Assistent."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "braendeovn_assistent"
NAME = "Brændeovns- & Varmefordelings-Assistent"

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.BUTTON,
]

# Config & options keys
CONF_ROOM_TEMP_ENTITY = "room_temp_entity"
CONF_STOVE_TEMP_ENTITY = "stove_temp_entity"
CONF_THERMOSTAT_ENTITIES = "thermostat_entities"
CONF_VENTILATION_ENTITY = "ventilation_entity"
CONF_VENTILATION_ACTIVE_OPTION = "ventilation_active_option"
CONF_VENTILATION_RESTORE_OPTION = "ventilation_restore_option"

CONF_RISE_RATE_THRESHOLD = "rise_rate_threshold"
CONF_OVERTEMP_THRESHOLD = "overtemp_threshold"
CONF_REFUEL_DROP_C = "refuel_drop_c"
CONF_THERMOSTAT_SETBACK_C = "thermostat_setback_c"
CONF_STOVE_ACTIVE_TEMP = "stove_active_temp"

CONF_NOTIFY_SERVICES = "notify_services"
CONF_QUIET_HOURS_START = "quiet_hours_start"
CONF_QUIET_HOURS_END = "quiet_hours_end"
CONF_REMINDER_COOLDOWN_MIN = "reminder_cooldown_min"

# Defaults
DEFAULT_RISE_RATE_THRESHOLD = 1.5  # °C/hour
DEFAULT_OVERTEMP_THRESHOLD = 23.0  # °C
DEFAULT_REFUEL_DROP_C = 0.8  # °C
DEFAULT_THERMOSTAT_SETBACK_C = 3.0  # °C
DEFAULT_STOVE_ACTIVE_TEMP = 45.0  # °C
DEFAULT_QUIET_HOURS_START = "22:00:00"
DEFAULT_QUIET_HOURS_END = "07:00:00"
DEFAULT_REMINDER_COOLDOWN_MIN = 20
DEFAULT_VENTILATION_ACTIVE_OPTION = ""
DEFAULT_VENTILATION_RESTORE_OPTION = ""

# Engine & control tuning
RATE_WINDOW_MINUTES = 15
MIN_RATE_SPAN_SECONDS = 60
HYSTERESIS_C = 0.5
MIN_THERMOSTAT_TEMP_C = 12.0
COOLING_TIMEOUT_MINUTES = 30
MANUAL_GRACE_MINUTES = 15
UPDATE_INTERVAL_SECONDS = 60

# Phases
PHASE_OFF = "off"
PHASE_LIGHTING = "lighting"
PHASE_BURNING = "burning"
PHASE_REFUEL = "refuel"
PHASE_COOLING = "cooling"

ALL_PHASES = [
    PHASE_OFF,
    PHASE_LIGHTING,
    PHASE_BURNING,
    PHASE_REFUEL,
    PHASE_COOLING,
]

ACTIVE_PHASES = {PHASE_LIGHTING, PHASE_BURNING, PHASE_REFUEL}

# Services
SERVICE_LOG_REFUEL = "log_refuel"
SERVICE_STOP_SESSION = "stop_session"

# Storage
STORAGE_VERSION = 1
