"""The vision side, run against a fake camera. Skipped when the camera
libraries are not installed, which is the case in CI."""

import pytest

pytest.importorskip("cv2")
pytest.importorskip("mediapipe")
np = pytest.importorskip("numpy")

from roput_arm.vision import HandTracker  # noqa: E402


class FakeFrames:
    def __init__(self, frames):
        self.frames = frames
        self.released = False

    def read(self):
        if not self.frames:
            return False, None
        return True, self.frames.pop(0)

    def release(self):
        self.released = True


def blank_frame():
    return np.zeros((240, 320, 3), dtype=np.uint8)


def test_a_frame_without_a_hand_reports_no_points():
    frames = FakeFrames([blank_frame()])
    with HandTracker(frame_source=frames, show_window=False) as tracker:
        hand_frame = tracker.read()
    assert hand_frame is not None
    assert hand_frame.points is None
    assert frames.released is True


def test_a_camera_that_stops_ends_the_loop():
    frames = FakeFrames([])
    with HandTracker(frame_source=frames, show_window=False) as tracker:
        assert tracker.read() is None


def test_reading_before_opening_is_an_error():
    with pytest.raises(Exception, match="open"):
        HandTracker(frame_source=FakeFrames([]), show_window=False).read()
