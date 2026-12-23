"""Settings for the robotic arm, loaded from a JSON file.

Which serial port the Arduino is on, and which camera to open, depend on the
machine the script runs on, so they are not in the code. They come from
``roput.config.json``.

Lookup order when no path is given on the command line:

1. the file named by the ``ROPUT_CONFIG`` environment variable, if it is set
2. ``roput.config.json`` in the current directory, if it exists
3. built-in defaults: port ``auto``, camera 0

``python roput.py --show-config`` prints what was loaded and from where.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Mapping

from .calibration import CalibrationError, FingerRange, ranges_from_json
from .mapping import DEFAULT_SCALE, FINGERS, MAX_ANGLE, MIN_ANGLE

DEFAULT_CONFIG_NAME = "roput.config.json"
ENV_VAR = "ROPUT_CONFIG"


class ConfigError(Exception):
    """The configuration file is missing, unreadable or malformed."""


@dataclass(frozen=True)
class SerialSettings:
    """How to reach the Arduino."""

    #: ``auto`` finds a port, anything else must match a port the system reports.
    port: str = "auto"
    baudrate: int = 115200
    #: Case-insensitive regex matched against the port name and description
    #: when ``port`` is ``auto``; empty means "take the first port".
    port_match: str = "Arduino|CH340|CH341|USB Serial|usbmodem|ttyACM"
    #: Seconds a read may wait for a line before it gives up.
    read_timeout: float = 1.0
    #: Seconds a write may block before it is treated as a dead link.
    write_timeout: float = 0.5
    #: The board resets when the port opens; wait this long before sending.
    settle_seconds: float = 2.0
    #: How many times to reopen the port after the connection drops.
    reconnect_attempts: int = 3
    #: Seconds to wait between reconnect attempts.
    reconnect_delay: float = 1.0


@dataclass(frozen=True)
class ServoSettings:
    """The angle range each servo may be driven to, and the mapping scale."""

    #: Angles outside this range are clamped to it before anything is sent.
    safe_min: int = 10
    safe_max: int = 170
    #: Degrees per pixel of fingertip-to-base distance, per finger.
    scale: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SCALE))
    #: Measured closed/open distances per finger, when the arm has been
    #: calibrated with ``python roput.py --calibrate``.
    calibration: dict[str, FingerRange] | None = None


@dataclass(frozen=True)
class SmoothingSettings:
    """Jitter control: how much of each new reading to believe."""

    #: Weight of the new reading in the moving average, 0 < factor <= 1.
    factor: float = 0.4
    #: Changes smaller than this many degrees are ignored completely.
    deadband: float = 1.0


@dataclass(frozen=True)
class Config:
    serial: SerialSettings = SerialSettings()
    servos: ServoSettings = ServoSettings()
    smoothing: SmoothingSettings = SmoothingSettings()
    camera_index: int = 0
    #: Where the settings came from, for ``--show-config`` and error messages.
    source: str = "defaults"


def _reject_unknown(where: str, given: Mapping[str, Any], known: set[str]) -> None:
    unknown = sorted(set(given) - known)
    if unknown:
        raise ConfigError(
            f"{where}: unknown setting(s) {', '.join(unknown)}; "
            f"known settings are {', '.join(sorted(known))}"
        )


def _as_int(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{where}: expected a whole number, got {value!r}")
    return value


def _as_number(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{where}: expected a number, got {value!r}")
    return float(value)


def _as_text(value: Any, where: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{where}: expected text, got {value!r}")
    return value


def parse_config(data: Any, source: str = "<memory>") -> Config:
    """Turn already-parsed JSON into a :class:`Config`."""
    if not isinstance(data, dict):
        raise ConfigError(f"{source}: expected a JSON object at the top level")

    _reject_unknown(source, data, {"serial", "camera", "servos", "smoothing"})

    serial_data = data.get("serial", {})
    if not isinstance(serial_data, dict):
        raise ConfigError(f"{source}: 'serial' must be a JSON object")
    serial_known = {f.name for f in fields(SerialSettings)}
    _reject_unknown(f"{source}: serial", serial_data, serial_known)

    defaults = SerialSettings()
    serial = SerialSettings(
        port=_as_text(serial_data.get("port", defaults.port), f"{source}: serial.port"),
        baudrate=_as_int(serial_data.get("baudrate", defaults.baudrate), f"{source}: serial.baudrate"),
        port_match=_as_text(
            serial_data.get("port_match", defaults.port_match), f"{source}: serial.port_match"
        ),
        read_timeout=_as_number(
            serial_data.get("read_timeout", defaults.read_timeout),
            f"{source}: serial.read_timeout",
        ),
        write_timeout=_as_number(
            serial_data.get("write_timeout", defaults.write_timeout),
            f"{source}: serial.write_timeout",
        ),
        settle_seconds=_as_number(
            serial_data.get("settle_seconds", defaults.settle_seconds),
            f"{source}: serial.settle_seconds",
        ),
        reconnect_attempts=_as_int(
            serial_data.get("reconnect_attempts", defaults.reconnect_attempts),
            f"{source}: serial.reconnect_attempts",
        ),
        reconnect_delay=_as_number(
            serial_data.get("reconnect_delay", defaults.reconnect_delay),
            f"{source}: serial.reconnect_delay",
        ),
    )
    if serial.baudrate <= 0:
        raise ConfigError(f"{source}: serial.baudrate must be positive, got {serial.baudrate}")
    if serial.port.strip() == "":
        raise ConfigError(f"{source}: serial.port is empty; use 'auto' or a port name like COM4")
    if serial.read_timeout <= 0:
        raise ConfigError(f"{source}: serial.read_timeout must be more than zero")
    if serial.write_timeout <= 0:
        raise ConfigError(f"{source}: serial.write_timeout must be more than zero")
    if serial.settle_seconds < 0:
        raise ConfigError(f"{source}: serial.settle_seconds must be zero or more")
    if serial.reconnect_attempts < 0:
        raise ConfigError(f"{source}: serial.reconnect_attempts must be zero or more")
    if serial.reconnect_delay < 0:
        raise ConfigError(f"{source}: serial.reconnect_delay must be zero or more")

    camera_data = data.get("camera", {})
    if not isinstance(camera_data, dict):
        raise ConfigError(f"{source}: 'camera' must be a JSON object")
    _reject_unknown(f"{source}: camera", camera_data, {"index"})
    camera_index = _as_int(camera_data.get("index", 0), f"{source}: camera.index")
    if camera_index < 0:
        raise ConfigError(f"{source}: camera.index must be zero or more, got {camera_index}")

    servos = _parse_servos(data.get("servos", {}), source)
    smoothing = _parse_smoothing(data.get("smoothing", {}), source)

    return Config(
        serial=serial,
        servos=servos,
        smoothing=smoothing,
        camera_index=camera_index,
        source=source,
    )


def _parse_servos(data: Any, source: str) -> ServoSettings:
    where = f"{source}: servos"
    if not isinstance(data, dict):
        raise ConfigError(f"{where} must be a JSON object")
    _reject_unknown(where, data, {"safe_range", "scale", "calibration"})

    defaults = ServoSettings()
    safe_range = data.get("safe_range", [defaults.safe_min, defaults.safe_max])
    if not isinstance(safe_range, list) or len(safe_range) != 2:
        raise ConfigError(f"{where}.safe_range must be two whole numbers, e.g. [10, 170]")
    low = _as_int(safe_range[0], f"{where}.safe_range[0]")
    high = _as_int(safe_range[1], f"{where}.safe_range[1]")
    if not MIN_ANGLE <= low < high <= MAX_ANGLE:
        raise ConfigError(
            f"{where}.safe_range must satisfy {int(MIN_ANGLE)} <= min < max <= "
            f"{int(MAX_ANGLE)}, got [{low}, {high}]"
        )

    scale_data = data.get("scale", {})
    if not isinstance(scale_data, dict):
        raise ConfigError(f"{where}.scale must be a JSON object")
    _reject_unknown(f"{where}.scale", scale_data, set(FINGERS))
    scale = dict(defaults.scale)
    for finger, value in scale_data.items():
        scale[finger] = _as_number(value, f"{where}.scale.{finger}")
        if scale[finger] <= 0:
            raise ConfigError(f"{where}.scale.{finger} must be more than zero")

    calibration = None
    calibration_data = data.get("calibration")
    if calibration_data is not None:
        if not isinstance(calibration_data, dict):
            raise ConfigError(f"{where}.calibration must be a JSON object")
        try:
            calibration = ranges_from_json(calibration_data)
        except CalibrationError as exc:
            raise ConfigError(f"{where}.calibration: {exc}") from exc

    return ServoSettings(safe_min=low, safe_max=high, scale=scale, calibration=calibration)


def _parse_smoothing(data: Any, source: str) -> SmoothingSettings:
    where = f"{source}: smoothing"
    if not isinstance(data, dict):
        raise ConfigError(f"{where} must be a JSON object")
    _reject_unknown(where, data, {"factor", "deadband"})

    defaults = SmoothingSettings()
    factor = _as_number(data.get("factor", defaults.factor), f"{where}.factor")
    deadband = _as_number(data.get("deadband", defaults.deadband), f"{where}.deadband")
    if not 0 < factor <= 1:
        raise ConfigError(f"{where}.factor must be more than 0 and at most 1, got {factor}")
    if deadband < 0:
        raise ConfigError(f"{where}.deadband must be zero or more, got {deadband}")
    return SmoothingSettings(factor=factor, deadband=deadband)


def config_path(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """Which file to read, or ``None`` to use the defaults."""
    if explicit is not None:
        return Path(explicit)
    from_env = os.environ.get(ENV_VAR)
    if from_env:
        return Path(from_env)
    default = Path(DEFAULT_CONFIG_NAME)
    return default if default.exists() else None


def load_config(explicit: str | os.PathLike[str] | None = None) -> Config:
    """Read the settings, falling back to the defaults when there is no file."""
    path = config_path(explicit)
    if path is None:
        return Config()

    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(
            f"config file {path} does not exist; copy roput.config.example.json to {path} "
            "or pass --config with a path that exists"
        ) from exc
    except OSError as exc:
        raise ConfigError(f"config file {path} could not be read: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file {path} is not valid JSON: {exc}") from exc

    return parse_config(data, source=str(path))
