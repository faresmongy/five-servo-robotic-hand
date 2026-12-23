"""The smoothing filter that keeps the servos from buzzing."""

import pytest

from roput_arm.filtering import AngleSmoother
from roput_arm.mapping import FINGERS


def frame(value):
    return {finger: value for finger in FINGERS}


def test_the_first_frame_is_passed_through():
    smoother = AngleSmoother(factor=0.4, deadband=1.0)
    assert smoother.update(frame(120))["index"] == pytest.approx(120)


def test_a_change_smaller_than_the_deadband_is_ignored():
    smoother = AngleSmoother(factor=0.4, deadband=2.0)
    smoother.update(frame(90))
    assert smoother.update(frame(91))["index"] == pytest.approx(90)


def test_a_large_change_moves_by_the_factor_only():
    smoother = AngleSmoother(factor=0.4, deadband=1.0)
    smoother.update(frame(90))
    assert smoother.update(frame(170))["index"] == pytest.approx(90 + 0.4 * 80)


def test_the_filter_reduces_jitter_on_a_noisy_signal():
    smoother = AngleSmoother(factor=0.4, deadband=1.0)
    raw = [90, 94, 86, 93, 87, 92, 88, 91]
    smoothed = [smoother.update(frame(value))["index"] for value in raw]
    assert max(smoothed) - min(smoothed) < max(raw) - min(raw)


def test_reset_forgets_the_history():
    smoother = AngleSmoother(factor=0.4, deadband=1.0)
    smoother.update(frame(90))
    smoother.reset()
    assert smoother.update(frame(30))["index"] == pytest.approx(30)


@pytest.mark.parametrize("factor", [0, -0.1, 1.5])
def test_a_factor_outside_the_usable_range_is_rejected(factor):
    with pytest.raises(ValueError, match="factor"):
        AngleSmoother(factor=factor)


def test_a_negative_deadband_is_rejected():
    with pytest.raises(ValueError, match="deadband"):
        AngleSmoother(deadband=-1)
