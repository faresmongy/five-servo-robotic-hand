"""Find the serial port the Arduino is on.

The port name differs from machine to machine (``COM9`` on Windows,
``/dev/ttyACM0`` on Linux, ``/dev/cu.usbmodem1101`` on macOS), so it is not
hard-coded. Name it in the config file, or leave it as ``auto`` and let the
system's port list decide.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import SerialSettings


class PortNotFound(Exception):
    """No usable serial port: none reported, no match, or the named one is gone."""


@dataclass(frozen=True)
class PortInfo:
    device: str
    description: str = ""

    def __str__(self) -> str:
        return f"{self.device} ({self.description})" if self.description else self.device


def list_ports() -> list[PortInfo]:
    """The ports the operating system reports."""
    try:
        from serial.tools import list_ports as list_ports_tool
    except ImportError as exc:  # pragma: no cover - pyserial is a dependency
        raise PortNotFound("pyserial is not installed; run: pip install pyserial") from exc
    return [PortInfo(port.device, port.description or "") for port in list_ports_tool.comports()]


def describe_ports(ports: list[PortInfo]) -> str:
    """A readable list for error messages."""
    if not ports:
        return "none"
    return ", ".join(str(port) for port in ports)


def resolve_port(settings: SerialSettings, ports: list[PortInfo] | None = None) -> str:
    """Return the device to open, or raise :class:`PortNotFound` with the reason.

    ``ports`` can be passed in so the lookup can be tested without hardware.
    """
    ports = list_ports() if ports is None else list(ports)
    wanted = (settings.port or "auto").strip()

    if wanted.lower() == "auto":
        if not ports:
            raise PortNotFound(
                "no serial ports found: plug the Arduino in with a data cable, then run "
                "'python roput.py --list-ports' to see what the system reports"
            )
        match = settings.port_match.strip()
        if not match:
            return ports[0].device
        try:
            pattern = re.compile(match, re.IGNORECASE)
        except re.error as exc:
            raise PortNotFound(f"serial.port_match {match!r} is not a valid regex: {exc}") from exc
        hits = [
            port for port in ports if pattern.search(port.device) or pattern.search(port.description)
        ]
        if not hits:
            raise PortNotFound(
                f"no serial port matched serial.port_match {match!r}; found: {describe_ports(ports)}. "
                "Set serial.port in the config file to pick one of those."
            )
        return hits[0].device

    for port in ports:
        if port.device == wanted:
            return wanted
    raise PortNotFound(
        f"serial port {wanted!r} is not available; found: {describe_ports(ports)}. "
        "Fix serial.port in the config file, or use 'auto'."
    )
