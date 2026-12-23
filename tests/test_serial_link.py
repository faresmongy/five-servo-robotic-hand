"""The serial handler against a mock port: what goes on the wire, and what happens
when the connection drops."""

import pytest
from serial import SerialException, SerialTimeoutException

from roput_arm.config import SerialSettings
from roput_arm.serial_link import LinkError, LinkLost, SerialLink

ANGLES = {"thumb": 10, "index": 20, "middle": 30, "ring": 40, "pinky": 50}


class FakeSerial:
    """A port that records what it is given."""

    def __init__(self, port, baudrate, timeout=None, write_timeout=None):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.write_timeout = write_timeout
        self.written = []
        self.incoming = b""
        self.closed = False
        self.fail_writes = False
        self.time_out_writes = False

    def write(self, data):
        if self.time_out_writes:
            raise SerialTimeoutException("Write timeout")
        if self.fail_writes:
            raise SerialException("ClearCommError failed (device disconnected)")
        self.written.append(data)

    def readline(self):
        return self.incoming

    def close(self):
        self.closed = True


def build(**overrides):
    settings = SerialSettings(settle_seconds=0, **overrides)
    opened = []

    def factory(port, baudrate, timeout=None, write_timeout=None):
        handle = FakeSerial(port, baudrate, timeout, write_timeout)
        opened.append(handle)
        return handle

    return SerialLink(settings, port="FAKE0", serial_factory=factory), opened


def test_send_angles_writes_one_line():
    link, opened = build()
    link.open()
    assert link.send_angles(ANGLES) == "10,20,30,40,50"
    assert opened[0].written == [b"10,20,30,40,50\n"]


def test_the_port_is_opened_with_the_configured_timeouts():
    link, opened = build(read_timeout=0.25, write_timeout=0.75)
    link.open()
    assert opened[0].timeout == pytest.approx(0.25)
    assert opened[0].write_timeout == pytest.approx(0.75)


def test_a_bad_angle_never_reaches_the_port():
    link, opened = build()
    link.open()
    with pytest.raises(Exception):
        link.send_angles({**ANGLES, "thumb": 900}, (10, 170))
    assert opened[0].written == []


def test_writing_before_opening_is_an_error():
    link, _ = build()
    with pytest.raises(LinkError, match="not open"):
        link.send_angles(ANGLES)


def test_a_dropped_connection_is_reopened_and_the_line_retried():
    link, opened = build(reconnect_attempts=2, reconnect_delay=0)
    link.open()
    opened[0].fail_writes = True
    assert link.send_angles(ANGLES) == "10,20,30,40,50"
    assert len(opened) == 2, "a second connection should have been opened"
    assert opened[0].closed is True
    assert opened[1].written == [b"10,20,30,40,50\n"]
    assert link.is_open is True


def test_a_dropped_connection_that_will_not_come_back_fails_with_a_message():
    settings = SerialSettings(settle_seconds=0, reconnect_attempts=2, reconnect_delay=0)
    opened = []

    def factory(port, baudrate, timeout=None, write_timeout=None):
        if opened:
            raise SerialException("could not open port: no such device")
        handle = FakeSerial(port, baudrate, timeout, write_timeout)
        handle.fail_writes = True
        opened.append(handle)
        return handle

    link = SerialLink(settings, port="FAKE0", serial_factory=factory)
    link.open()
    with pytest.raises(LinkLost) as caught:
        link.send_angles(ANGLES)
    message = str(caught.value)
    assert "FAKE0" in message
    assert "2 time(s)" in message
    assert link.is_open is False


def test_a_write_timeout_is_not_retried():
    link, opened = build()
    link.open()
    opened[0].time_out_writes = True
    with pytest.raises(LinkLost, match="not reading its serial line"):
        link.send_angles(ANGLES)
    assert len(opened) == 1, "a stuck board should not be reconnected"
    assert link.is_open is False


def test_a_port_that_cannot_be_opened_is_a_link_error():
    settings = SerialSettings(settle_seconds=0)

    def factory(port, baudrate, timeout=None, write_timeout=None):
        raise SerialException("Access is denied")

    link = SerialLink(settings, port="FAKE0", serial_factory=factory)
    with pytest.raises(LinkError, match="could not open serial port"):
        link.open()


def test_read_line_returns_the_board_reply():
    link, opened = build()
    link.open()
    opened[0].incoming = b"OK 5\n"
    assert link.read_line(timeout=0.5) == "OK 5"


def test_read_line_times_out_with_a_message():
    link, opened = build(read_timeout=0.2)
    link.open()
    with pytest.raises(LinkError, match="no reply"):
        link.read_line()


def test_read_line_puts_the_configured_timeout_back():
    link, opened = build(read_timeout=0.2)
    link.open()
    opened[0].incoming = b"OK\n"
    link.read_line(timeout=5)
    assert opened[0].timeout == pytest.approx(0.2)


def test_close_is_safe_to_call_twice():
    link, opened = build()
    link.open()
    link.close()
    link.close()
    assert opened[0].closed is True
    assert link.is_open is False
