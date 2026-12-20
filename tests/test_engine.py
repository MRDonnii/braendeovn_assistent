"""Unit tests for the pure-Python StoveEngine."""

from datetime import UTC, datetime, timedelta

from custom_components.braendeovn_assistent.const import (
    PHASE_BURNING,
    PHASE_COOLING,
    PHASE_LIGHTING,
    PHASE_OFF,
    PHASE_REFUEL,
)
from custom_components.braendeovn_assistent.engine import EngineConfig, StoveEngine


def test_room_temp_full_lifecycle():
    engine = StoveEngine(
        EngineConfig(
            rise_rate_threshold=1.5,
            overtemp_threshold=23.0,
            refuel_drop_c=0.8,
            cooling_timeout_minutes=30,
        )
    )
    t = datetime(2026, 1, 15, 18, 0, tzinfo=UTC)

    # Idle room at 20.5 °C
    st = engine.update(t, room_temp=20.5)
    assert st.phase == PHASE_OFF
    assert not st.active

    # Rapid temperature rise -> lighting
    st = engine.update(t + timedelta(minutes=5), room_temp=20.75)
    assert st.phase == PHASE_LIGHTING
    assert st.active
    assert st.rise_rate_c_per_h >= 2.5

    # Continues rising -> burning
    st = engine.update(t + timedelta(minutes=15), room_temp=22.0)
    assert st.phase == PHASE_BURNING
    assert st.peak_temp == 22.0

    # Reaches peak at 24.0 °C
    st = engine.update(t + timedelta(minutes=30), room_temp=24.0)
    assert st.phase == PHASE_BURNING
    assert st.peak_temp == 24.0
    assert st.duration_minutes == 25.0

    # Drops by 0.9 °C while still warm -> refuel
    st = engine.update(t + timedelta(minutes=45), room_temp=23.1)
    assert st.phase == PHASE_REFUEL
    assert st.needs_refuel
    assert st.active

    # Continues dropping > 2x refuel_drop_c -> cooling
    st = engine.update(t + timedelta(minutes=65), room_temp=22.0)
    assert st.phase == PHASE_COOLING
    assert not st.active
    assert not st.needs_refuel

    # Drops back to baseline -> off
    st = engine.update(t + timedelta(minutes=100), room_temp=20.5)
    assert st.phase == PHASE_OFF
    assert st.duration_minutes == 0.0
    assert st.peak_temp is None


def test_stove_sensor_lifecycle_and_auto_refuel_recovery():
    engine = StoveEngine(
        EngineConfig(
            rise_rate_threshold=10.0,
            overtemp_threshold=23.0,
            refuel_drop_c=15.0,
            stove_active_temp=45.0,
        )
    )
    t = datetime(2026, 1, 15, 18, 0, tzinfo=UTC)

    st = engine.update(t, room_temp=21.0, stove_temp=24.0)
    assert st.phase == PHASE_OFF
    assert st.source == "stove"

    # Lighting up
    st = engine.update(t + timedelta(minutes=4), room_temp=21.2, stove_temp=50.0)
    assert st.phase == PHASE_LIGHTING
    assert st.active

    # Full burn
    st = engine.update(t + timedelta(minutes=10), room_temp=23.5, stove_temp=110.0)
    assert st.phase == PHASE_BURNING
    assert st.peak_temp == 110.0

    # Drops to 90 °C (drop = 20 >= 15) -> refuel
    st = engine.update(t + timedelta(minutes=35), room_temp=23.2, stove_temp=90.0)
    assert st.phase == PHASE_REFUEL
    assert st.needs_refuel

    # User adds wood without pressing button -> stove temp climbs sharply -> back to burning
    st = engine.update(t + timedelta(minutes=40), room_temp=23.4, stove_temp=102.0)
    assert st.phase == PHASE_BURNING
    assert not st.needs_refuel

    # Burns down below active_temp -> cooling -> off
    st = engine.update(t + timedelta(minutes=90), room_temp=22.0, stove_temp=42.0)
    assert st.phase == PHASE_COOLING

    st = engine.update(t + timedelta(minutes=120), room_temp=21.0, stove_temp=30.0)
    assert st.phase == PHASE_OFF


def test_manual_log_refuel_and_stop_session():
    engine = StoveEngine()
    t = datetime(2026, 1, 15, 19, 0, tzinfo=UTC)

    engine.update(t, room_temp=21.0)
    st = engine.log_refuel(t + timedelta(minutes=1))
    assert st.phase == PHASE_LIGHTING
    assert st.active
    assert st.manual_active
    assert st.refuel_count == 1

    # During manual grace period, flat temperature does not immediately turn off
    st = engine.update(t + timedelta(minutes=5), room_temp=21.0)
    assert st.phase == PHASE_LIGHTING

    # Second refuel increments counter
    st = engine.log_refuel(t + timedelta(minutes=25))
    assert st.refuel_count == 2

    # Stop session resets cleanly
    st = engine.stop_session(t + timedelta(minutes=30))
    assert st.phase == PHASE_OFF
    assert not st.active
    assert not st.manual_active
    assert st.refuel_count == 0
