"""The serial link to the Arduino.

This module answers one question: get one line of text to the board. It knows
nothing about the camera, landmarks or how the angles were worked out, so the
transport can be tested against a mock instead of real hardware.

A USB cable can be pulled, a board can reset, and a laptop can wake up with the
port gone. When a write fails, the link closes the dead port, tries to reopen
it, and only gives up with a message that says what happened instead of
freezing on a port that is not there any more.
"""

from __future__ import annotations

import time

from .config import SerialSettings

try:  # pyserial is a dependency; the import stays soft so tests can inject a fake
    import serial
    from serial import SerialException
except ImportError:  # pragma: no cover - pyserial is in requirements.txt
    serial = None

    class SerialException(OSError):
        """Stand-in so the except clauses still work when pyserial is missing."""


class LinkError(RuntimeError):
    """The serial link could not be opened or used."""


class LinkLost(LinkError):
    """The port was open and stopped working, and reopening it did not help."""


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
        """Resolve the port, open it, and wait for the board to boot."""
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
        except (SerialException, OSError) as exc:
            raise LinkError(f"could not open serial port {self._port!r}: {exc}") from exc

        if self._settings.settle_seconds:
            self._sleep(self._settings.settle_seconds)

    def write_line(self, text: str) -> None:
        """Send one line of text, adding the newline.

        A failed write means the connection dropped: the port is closed, opened
        again, and the line is written once more. If that fails too the link is
        left closed and :class:`LinkLost` is raised.
        """
        payload = f"{text}\n".encode("ascii")

        for attempt in (1, 2):
            if self._handle is None:
                raise LinkError("serial port is not open; call open() first")
            try:
                self._handle.write(payload)
                return
            except (SerialException, OSError) as exc:
                if attempt == 2:
                    self.close()
                    raise LinkLost(
                        f"the serial connection to {self._port!r} stopped working while writing "
                        f"({exc}), and the retry after reconnecting failed as well"
                    ) from exc
                self._reconnect(exc)

    def _reconnect(self, cause: Exception) -> None:
        """Close the dead port and try to open it again."""
        self.close()
        attempts = max(1, self._settings.reconnect_attempts)
        last_error = None
        for attempt in range(1, attempts + 1):
            self._sleep(self._settings.reconnect_delay)
            try:
                self.open()
                return
            except LinkError as exc:
                last_error = exc
        raise LinkLost(
            f"lost the serial connection to {self._port!r} ({cause}); tried to reopen it "
            f"{attempts} time(s) and failed ({last_error}). Check the USB cable and that the "
            "board is still plugged in, then start the script again."
        ) from cause

    def close(self) -> None:
        """Close the port, tolerating a port that is already gone."""
        handle, self._handle = self._handle, None
        if handle is None:
            return
        try:
            handle.close()
        except (SerialException, OSError):
            pass  # a disconnected device cannot be closed; nothing left to do
