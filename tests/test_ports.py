"""Choosing the serial port, without any hardware attached."""

import pytest

from roput_arm.config import SerialSettings
from roput_arm.ports import PortInfo, PortNotFound, describe_ports, resolve_port

ARDUINO = PortInfo("/dev/ttyACM0", "Arduino Uno")
BLUETOOTH = PortInfo("COM3", "Standard Serial over Bluetooth link")
MODEM = PortInfo("/dev/ttyS0", "n/a")


def test_a_named_port_is_used_when_it_is_there():
    assert resolve_port(SerialSettings(port="COM3"), [ARDUINO, BLUETOOTH]) == "COM3"


def test_a_named_port_that_is_missing_lists_the_ports_that_exist():
    with pytest.raises(PortNotFound) as caught:
        resolve_port(SerialSettings(port="COM9"), [ARDUINO, BLUETOOTH])
    message = str(caught.value)
    assert "COM9" in message
    assert "/dev/ttyACM0" in message


def test_auto_picks_the_port_that_matches_the_pattern():
    assert resolve_port(SerialSettings(), [BLUETOOTH, ARDUINO]) == "/dev/ttyACM0"


def test_auto_without_a_match_says_so():
    with pytest.raises(PortNotFound, match="no serial port matched"):
        resolve_port(SerialSettings(), [BLUETOOTH, MODEM])


def test_auto_with_no_ports_at_all_says_to_plug_the_board_in():
    with pytest.raises(PortNotFound, match="plug the Arduino in"):
        resolve_port(SerialSettings(), [])


def test_an_empty_pattern_takes_the_first_port():
    assert resolve_port(SerialSettings(port_match=""), [BLUETOOTH, ARDUINO]) == "COM3"


def test_a_broken_pattern_is_reported():
    with pytest.raises(PortNotFound, match="not a valid regex"):
        resolve_port(SerialSettings(port_match="[unclosed"), [ARDUINO])


def test_describe_ports_covers_the_empty_case():
    assert describe_ports([]) == "none"
    assert describe_ports([ARDUINO]) == "/dev/ttyACM0 (Arduino Uno)"
    assert describe_ports([PortInfo("COM1")]) == "COM1"
