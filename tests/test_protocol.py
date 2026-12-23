"""What may be sent to the board, and the line format itself."""

import pytest

from roput_arm import protocol
from roput_arm.protocol import ProtocolError


def middle():
    return {finger: 90 for finger in protocol.FINGERS}


def test_encode_angles_writes_five_values_in_finger_order():
    angles = {"pinky": 5, "ring": 4, "middle": 3, "index": 2, "thumb": 1}
    assert protocol.encode_angles(angles, (0, 180)) == "1,2,3,4,5"


def test_encode_angles_accepts_a_sequence():
    assert protocol.encode_angles([10, 20, 30, 40, 50], (0, 180)) == "10,20,30,40,50"


def test_encode_angles_rounds_fractional_angles():
    assert protocol.encode_angles({finger: 90.4 for finger in protocol.FINGERS}, (0, 180)) == (
        "90,90,90,90,90"
    )


@pytest.mark.parametrize("value", ["90", None, float("nan"), float("inf"), True])
def test_non_numeric_angles_are_rejected(value):
    angles = middle()
    angles["thumb"] = value
    with pytest.raises(ProtocolError):
        protocol.encode_angles(angles, (0, 180))


@pytest.mark.parametrize("value", [-1, 181, 250])
def test_angles_outside_the_safe_range_are_rejected(value):
    angles = middle()
    angles["index"] = value
    with pytest.raises(ProtocolError, match="outside the safe range"):
        protocol.encode_angles(angles, (10, 170))


def test_a_missing_finger_is_rejected():
    angles = middle()
    del angles["pinky"]
    with pytest.raises(ProtocolError, match="missing: pinky"):
        protocol.encode_angles(angles, (0, 180))


def test_an_unknown_finger_is_rejected():
    angles = middle()
    angles["extra"] = 90
    with pytest.raises(ProtocolError, match="unknown: extra"):
        protocol.encode_angles(angles, (0, 180))


def test_the_wrong_number_of_values_is_rejected():
    with pytest.raises(ProtocolError, match="expected 5 angles, got 3"):
        protocol.encode_angles([90, 90, 90], (0, 180))


def test_parse_line_reads_back_what_was_written():
    line = protocol.encode_angles(middle(), (0, 180))
    assert protocol.parse_line(line) == middle()


@pytest.mark.parametrize("line", ["", "90,90,90", "90,90,90,90,ninety", "1,2,3,4,999"])
def test_parse_line_rejects_bad_lines(line):
    with pytest.raises(ProtocolError):
        protocol.parse_line(line)


def test_parse_line_tolerates_spaces_around_values():
    assert protocol.parse_line(" 90, 90 ,90,90,90 \n") == middle()
