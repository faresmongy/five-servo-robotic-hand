"""The serial link to the Arduino.

This module answers one question: get one line of text to the board. It knows
nothing about the camera, landmarks or how the angles were worked out, so the
transport can be tested against a mock instead of real hardware.
"""

from __future__ import annotations

import time

from .config import SerialSettings

try:  # pyserial is a dependency; the import stays soft so tests can inject a fake
    import serial
except ImportError:  # pragma: no cover - pyserial is in requirements.txt
    serial = None


class LinkError(RuntimeError):
    """The serial link could not be opened or used."""


class SerialLink:
    """Wraps a pyserial port in the two operations the arm needs: open and write."""

    def __init__(
        self,
        settings: SerialSettings,
        port: str | None = None,
        serial_factory=None,
        sleep=time.sleep,
    ) -> None:
        self._settings = settings
        self._port = port
        self._serial_factory = serial_factory
        self._sleep = sleep
        self._handle = None

    @property
    def port(self) -> str | None:
        return self._port

    @property
    def is_open(self) -> bool:
        return self._handle is not None

    def open(self) -> None:
        """Resolve the port and open it."""
        if self._handle is not None:
            return

        if self._port is None:
            from .ports import PortNotFound, resolve_port

            try:
                self._port = resolve_port(self._settings)
            except PortNotFound as exc:
                raise LinkError(str(exc)) from exc

        factory = self._serial_factory
        if factory is None:
            if serial is None:  # pragma: no cover - pyserial is in requirements.txt
                raise LinkError("pyserial is not installed; run: pip install pyserial")
            factory = serial.Serial

        try:
            self._handle = factory(self._port, self._settings.baudrate)
        except Exception as exc:  # pyserial raises SerialException and OSError
            raise LinkError(f"could not open serial port {self._port!r}: {exc}") from exc

    def write_line(self, text: str) -> None:
        """Send one line of text, adding the newline."""
        if self._handle is None:
            raise LinkError("serial port is not open; call open() first")
        try:
            self._handle.write(f"{text}\n".encode("ascii"))
        except Exception as exc:  # pyserial raises SerialException, OSError on a dead port
            raise LinkError(f"could not write to serial port {self._port!r}: {exc}") from exc

    def close(self) -> None:
        if self._handle is None:
            return
        try:
            self._handle.close()
        finally:
            self._handle = None

    def __enter__(self) -> SerialLink:
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
