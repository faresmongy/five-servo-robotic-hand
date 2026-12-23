"""Measuring the finger ranges, and refusing measurements that are no use."""

import json

import pytest

from roput_arm import calibration
from roput_arm.calibration import CalibrationError, CalibrationSession, FingerRange
from roput_arm.mapping import FINGERS


def frame(value):
    return {finger: value for finger in FINGERS}


def session_with(closed, open_, frames=20):
    session = CalibrationSession()
    for _ in range(frames):
        session.add(frame(closed), "closed")
        session.add(frame(open_), "open")
    return session


def test_a_measured_range_maps_its_two_ends_to_the_two_ends():
    measured = FingerRange(closed=20, open=80)
    assert measured.angle(20) == pytest.approx(180)
    assert measured.angle(80) == pytest.approx(0)
    assert measured.angle(50) == pytest.approx(90)


def test_a_distance_outside_the_range_is_clamped():
    measured = FingerRange(closed=20, open=80)
    assert measured.angle(5) == pytest.approx(180)
    assert measured.angle(200) == pytest.approx(0)


def test_an_empty_range_is_rejected():
    with pytest.raises(CalibrationError, match="empty"):
        FingerRange(closed=50, open=50).angle(50)


def test_a_session_summarises_its_samples():
    session = session_with(20, 80)
    assert session.counts() == (20, 20)
    ranges = session.result()
    assert ranges["index"].closed == pytest.approx(20)
    assert ranges["index"].open == pytest.approx(80)


def test_one_stray_frame_does_not_set_the_range():
    session = session_with(20, 80)
    session.add(frame(3), "closed")
    session.add(frame(300), "open")
    ranges = session.result()
    assert 15 < ranges["index"].closed < 25
    assert 70 < ranges["index"].open < 90


def test_every_finger_that_barely_moved_is_named_in_the_error():
    session = session_with(50, 52)
    with pytest.raises(CalibrationError) as caught:
        session.result()
    message = str(caught.value)
    for finger in FINGERS:
        assert finger in message
    assert "10 px" in message


def test_a_missing_step_is_reported():
    session = CalibrationSession()
    for _ in range(5):
        session.add(frame(20), "closed")
    with pytest.raises(CalibrationError, match="thumb"):
        session.result()


def test_an_unknown_phase_is_rejected():
    with pytest.raises(ValueError, match="phase"):
        CalibrationSession().add(frame(20), "halfway")


def test_angles_from_calibration_uses_every_finger():
    ranges = {finger: FingerRange(closed=20, open=80) for finger in FINGERS}
    distances = {"thumb": 20, "index": 50, "middle": 80, "ring": 65, "pinky": 35}
    angles = calibration.angles_from_calibration(distances, ranges)
    assert angles["thumb"] == pytest.approx(180)
    assert angles["index"] == pytest.approx(90)
    assert angles["middle"] == pytest.approx(0)
    assert angles["ring"] == pytest.approx(45)


def test_a_calibration_survives_a_round_trip_through_the_file(tmp_path):
    path = tmp_path / "roput.config.json"
    ranges = {finger: FingerRange(closed=20, open=80) for finger in FINGERS}
    calibration.save_calibration(path, ranges)

    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["servos"]["calibration"]["thumb"] == {"closed": 20, "open": 80}
    assert calibration.ranges_from_json(stored["servos"]["calibration"]) == ranges


def test_saving_keeps_the_other_settings(tmp_path):
    path = tmp_path / "roput.config.json"
    path.write_text(json.dumps({"serial": {"port": "COM4"}}), encoding="utf-8")
    ranges = {finger: FingerRange(closed=20, open=80) for finger in FINGERS}
    calibration.save_calibration(path, ranges)
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["serial"]["port"] == "COM4"
    assert "calibration" in stored["servos"]


def test_saving_over_a_broken_file_says_so(tmp_path):
    path = tmp_path / "roput.config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(CalibrationError, match="not valid JSON"):
        calibration.save_calibration(path, {finger: FingerRange(20, 80) for finger in FINGERS})


@pytest.mark.parametrize(
    "data",
    [
        {"thumb": {"closed": 1, "open": 2}},
        {"thumb": {"closed": 1, "open": 2}, "wrong": {"closed": 1, "open": 2}},
        {"thumb": {"closed": "x", "open": 2}},
    ],
)
def test_bad_calibration_json_is_rejected(data):
    with pytest.raises(CalibrationError):
        calibration.ranges_from_json(data)
