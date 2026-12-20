"""Pure-Python wood stove phase detection engine."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

from .const import (
    ACTIVE_PHASES,
    COOLING_TIMEOUT_MINUTES,
    DEFAULT_OVERTEMP_THRESHOLD,
    DEFAULT_REFUEL_DROP_C,
    DEFAULT_RISE_RATE_THRESHOLD,
    DEFAULT_STOVE_ACTIVE_TEMP,
    MANUAL_GRACE_MINUTES,
    MIN_RATE_SPAN_SECONDS,
    PHASE_BURNING,
    PHASE_COOLING,
    PHASE_LIGHTING,
    PHASE_OFF,
    PHASE_REFUEL,
    RATE_WINDOW_MINUTES,
)


@dataclass(slots=True)
class EngineConfig:
    """Configuration thresholds for StoveEngine."""

    rise_rate_threshold: float = DEFAULT_RISE_RATE_THRESHOLD
    overtemp_threshold: float = DEFAULT_OVERTEMP_THRESHOLD
    refuel_drop_c: float = DEFAULT_REFUEL_DROP_C
    stove_active_temp: float = DEFAULT_STOVE_ACTIVE_TEMP
    rate_window_minutes: int = RATE_WINDOW_MINUTES
    cooling_timeout_minutes: int = COOLING_TIMEOUT_MINUTES
    manual_grace_minutes: int = MANUAL_GRACE_MINUTES


@dataclass(slots=True)
class StoveStatus:
    """Snapshot of the current wood stove state."""

    phase: str
    active: bool
    needs_refuel: bool
    source: str  # "stove" or "room"
    room_temp: float | None
    stove_temp: float | None
    rise_rate_c_per_h: float
    peak_temp: float | None
    room_peak_temp: float | None
    baseline_temp: float | None
    duration_minutes: float
    refuel_count: int
    manual_active: bool
    session_started_at: datetime | None
    last_refuel_at: datetime | None


class StoveEngine:
    """Detects wood stove phases from room and/or stove temperature readings."""

    def __init__(self, config: EngineConfig | None = None) -> None:
        self._config = config or EngineConfig()
        self._phase: str = PHASE_OFF
        self._samples: deque[tuple[datetime, float]] = deque()
        self._source: str = "room"
        self._room_temp: float | None = None
        self._stove_temp: float | None = None
        self._rise_rate: float = 0.0
        self._peak_temp: float | None = None
        self._room_peak_temp: float | None = None
        self._baseline_temp: float | None = None
        self._session_started_at: datetime | None = None
        self._cooling_started_at: datetime | None = None
        self._last_refuel_at: datetime | None = None
        self._refuel_count: int = 0
        self._manual_active: bool = False

    def update_config(self, config: EngineConfig) -> None:
        """Update thresholds at runtime."""
        self._config = config

    @property
    def phase(self) -> str:
        """Return current stove phase."""
        return self._phase

    def _compute_rise_rate(self, now: datetime) -> float:
        """Compute linear-regression slope in °C/hour over the rolling window."""
        cutoff = now - timedelta(minutes=self._config.rate_window_minutes)
        while self._samples and self._samples[0][0] < cutoff:
            self._samples.popleft()

        if len(self._samples) < 2:
            return 0.0

        t0 = self._samples[0][0]
        span_sec = (self._samples[-1][0] - t0).total_seconds()
        if span_sec < MIN_RATE_SPAN_SECONDS:
            return 0.0

        xs = [(ts - t0).total_seconds() / 3600.0 for ts, _ in self._samples]
        ys = [val for _, val in self._samples]
        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        denom = sum((x - mean_x) ** 2 for x in xs)
        if denom <= 1e-12:
            return 0.0
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / denom
        return round(slope, 2)

    def _in_manual_grace(self, now: datetime) -> bool:
        if not self._manual_active:
            return False
        ref_time = self._last_refuel_at or self._session_started_at
        if ref_time is None:
            return False
        return (now - ref_time) < timedelta(minutes=self._config.manual_grace_minutes)

    def _start_session(self, now: datetime, primary_temp: float, manual: bool = False) -> None:
        self._session_started_at = now
        self._cooling_started_at = None
        self._peak_temp = primary_temp
        self._room_peak_temp = self._room_temp
        if self._baseline_temp is None:
            self._baseline_temp = primary_temp
        self._manual_active = manual
        self._refuel_count = 1 if manual else 0
        self._last_refuel_at = now if manual else None

    def _reset_session(self) -> None:
        self._phase = PHASE_OFF
        self._session_started_at = None
        self._cooling_started_at = None
        self._peak_temp = None
        self._room_peak_temp = None
        self._last_refuel_at = None
        self._refuel_count = 0
        self._manual_active = False

    def log_refuel(self, now: datetime) -> StoveStatus:
        """Manually register newly added firewood (or start a session)."""
        primary = self._stove_temp if (self._source == "stove" and self._stove_temp is not None) else self._room_temp
        if self._phase in (PHASE_OFF, PHASE_COOLING):
            if primary is not None:
                if self._phase == PHASE_OFF:
                    self._baseline_temp = primary
                self._start_session(now, primary, manual=True)
            else:
                self._session_started_at = now
                self._cooling_started_at = None
                self._manual_active = True
                self._refuel_count = 1
                self._last_refuel_at = now
            self._phase = PHASE_LIGHTING
        else:
            self._manual_active = True
            self._refuel_count += 1
            self._last_refuel_at = now
            self._cooling_started_at = None
            if primary is not None:
                self._peak_temp = primary
            if self._phase == PHASE_REFUEL:
                self._phase = PHASE_BURNING
        return self.status(now)

    def stop_session(self, now: datetime) -> StoveStatus:
        """Manually stop the active wood stove session."""
        self._reset_session()
        primary = self._stove_temp if (self._source == "stove" and self._stove_temp is not None) else self._room_temp
        if primary is not None:
            self._baseline_temp = primary
        return self.status(now)

    def update(
        self,
        now: datetime,
        room_temp: float | None = None,
        stove_temp: float | None = None,
    ) -> StoveStatus:
        """Ingest new temperature readings and advance the state machine."""
        if room_temp is not None:
            self._room_temp = room_temp
        if stove_temp is not None:
            self._stove_temp = stove_temp

        use_stove = self._stove_temp is not None
        new_source = "stove" if use_stove else "room"
        if new_source != self._source:
            self._samples.clear()
            self._source = new_source

        primary = self._stove_temp if use_stove else self._room_temp
        if primary is None:
            return self.status(now)

        # Keep samples monotonic and avoid duplicating identical timestamps
        if self._samples and now < self._samples[-1][0]:
            self._samples.clear()
        if self._samples and self._samples[-1][0] == now:
            self._samples[-1] = (now, primary)
        else:
            self._samples.append((now, primary))

        self._rise_rate = self._compute_rise_rate(now)

        # Track ambient baseline while idle
        if self._phase == PHASE_OFF and (self._baseline_temp is None or self._rise_rate <= 0.2):
            self._baseline_temp = primary

        if self._phase != PHASE_OFF:
            if self._peak_temp is None or primary > self._peak_temp:
                self._peak_temp = primary
            if self._room_temp is not None and (
                self._room_peak_temp is None or self._room_temp > self._room_peak_temp
            ):
                self._room_peak_temp = self._room_temp

        if use_stove:
            self._step_stove_mode(now, primary)
        else:
            self._step_room_mode(now, primary)

        return self.status(now)

    def _step_stove_mode(self, now: datetime, temp: float) -> None:
        cfg = self._config
        active_temp = cfg.stove_active_temp
        off_temp = max(25.0, active_temp - 10.0)
        drop = (self._peak_temp - temp) if self._peak_temp is not None else 0.0

        if self._phase == PHASE_OFF:
            if temp >= active_temp + 15.0:
                self._start_session(now, temp)
                self._phase = PHASE_BURNING
            elif temp >= active_temp and self._rise_rate >= cfg.rise_rate_threshold:
                self._start_session(now, temp)
                self._phase = PHASE_LIGHTING
            elif temp >= active_temp:
                self._start_session(now, temp)
                self._phase = PHASE_BURNING
            return

        if self._phase == PHASE_LIGHTING:
            if temp >= active_temp + 15.0 or (temp >= active_temp and self._rise_rate < cfg.rise_rate_threshold):
                self._phase = PHASE_BURNING
            elif temp < off_temp and not self._in_manual_grace(now):
                self._reset_session()
            return

        if self._phase == PHASE_BURNING:
            if temp < active_temp and not self._in_manual_grace(now):
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            elif drop >= cfg.refuel_drop_c and not self._in_manual_grace(now):
                self._phase = PHASE_REFUEL
            return

        if self._phase == PHASE_REFUEL:
            if self._rise_rate >= cfg.rise_rate_threshold:
                self._phase = PHASE_BURNING
            elif temp < active_temp:
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            return

        if self._phase == PHASE_COOLING:
            if temp >= active_temp and self._rise_rate >= cfg.rise_rate_threshold:
                self._cooling_started_at = None
                self._phase = PHASE_LIGHTING
            elif temp < off_temp or (
                self._cooling_started_at is not None
                and (now - self._cooling_started_at) >= timedelta(minutes=cfg.cooling_timeout_minutes)
                and self._rise_rate <= 0.1
            ):
                self._reset_session()

    def _step_room_mode(self, now: datetime, temp: float) -> None:
        cfg = self._config
        baseline = self._baseline_temp if self._baseline_temp is not None else temp
        drop = (self._peak_temp - temp) if self._peak_temp is not None else 0.0

        if self._phase == PHASE_OFF:
            if self._rise_rate >= cfg.rise_rate_threshold:
                # Use oldest sample in window as baseline so the pre-fire temperature is preserved
                self._baseline_temp = self._samples[0][1] if self._samples else temp
                self._start_session(now, temp)
                self._phase = PHASE_LIGHTING
            return

        if self._phase == PHASE_LIGHTING:
            gained = temp - baseline
            if gained >= 0.5 or temp >= cfg.overtemp_threshold:
                self._phase = PHASE_BURNING
            elif self._rise_rate < 0.0 and not self._in_manual_grace(now):
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            return

        if self._phase == PHASE_BURNING:
            if self._in_manual_grace(now):
                return
            if drop >= cfg.refuel_drop_c * 2.0 and self._rise_rate <= 0.0:
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            elif drop >= cfg.refuel_drop_c and temp > baseline + 0.2:
                self._phase = PHASE_REFUEL
            elif temp <= baseline + 0.2 and self._rise_rate <= 0.0:
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            return

        if self._phase == PHASE_REFUEL:
            if self._rise_rate >= cfg.rise_rate_threshold * 0.7:
                self._phase = PHASE_BURNING
            elif temp <= baseline + 0.2 or (drop >= cfg.refuel_drop_c * 2.0 and self._rise_rate <= 0.0):
                self._phase = PHASE_COOLING
                self._cooling_started_at = now
            return

        if self._phase == PHASE_COOLING:
            if self._rise_rate >= cfg.rise_rate_threshold:
                self._cooling_started_at = None
                self._phase = PHASE_LIGHTING
            elif (temp <= baseline + 0.1 and self._rise_rate <= 0.1) or (
                self._cooling_started_at is not None
                and (now - self._cooling_started_at) >= timedelta(minutes=cfg.cooling_timeout_minutes)
                and self._rise_rate <= 0.1
            ):
                self._reset_session()

    def status(self, now: datetime) -> StoveStatus:
        """Build a StoveStatus snapshot."""
        duration = 0.0
        if self._session_started_at is not None and self._phase != PHASE_OFF:
            duration = round(max(0.0, (now - self._session_started_at).total_seconds() / 60.0), 1)
        return StoveStatus(
            phase=self._phase,
            active=self._phase in ACTIVE_PHASES,
            needs_refuel=self._phase == PHASE_REFUEL,
            source=self._source,
            room_temp=self._room_temp,
            stove_temp=self._stove_temp,
            rise_rate_c_per_h=self._rise_rate,
            peak_temp=round(self._peak_temp, 2) if self._peak_temp is not None else None,
            room_peak_temp=round(self._room_peak_temp, 2) if self._room_peak_temp is not None else None,
            baseline_temp=round(self._baseline_temp, 2) if self._baseline_temp is not None else None,
            duration_minutes=duration,
            refuel_count=self._refuel_count,
            manual_active=self._manual_active,
            session_started_at=self._session_started_at,
            last_refuel_at=self._last_refuel_at,
        )
