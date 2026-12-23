"""The geometry: landmarks to distances to angles, and the clamp."""

import pytest

from roput_arm import mapping


def landmarks(**positions):
    """21 landmarks, with the named indices moved to the given points."""
    points = [(0, 0)] * 21
    for index, position in positions.items():
        points[int(index.lstrip("p"))] = position
    return points


def test_distance_is_euclidean():
    assert mapping.distance((0, 0), (3, 4)) == pytest.approx(5)
    assert mapping.distance((10, 10), (10, 10)) == 0


def test_distances_measures_tip_to_base_for_each_finger():
    points = landmarks(p4=(100, 100), p2=(100, 120), p8=(200, 100), p5=(200, 180))
    measured = mapping.distances(points)
    assert measured["thumb"] == pytest.approx(20)
    assert measured["index"] == pytest.approx(80)
    assert measured["middle"] == pytest.approx(0)


def test_distances_rejects_a_short_landmark_list():
    with pytest.raises(ValueError, match="21 landmarks"):
        mapping.distances([(0, 0)] * 20)


@pytest.mark.parametrize(
    "dist, scale, expected",
    [
        (0, 2.5, 180),
        (40, 2.5, 80),
        (72, 2.5, 0),
        (100, 2.5, 0),  # past the end of the travel: clamped, not negative
        (-5, 2.5, 180),  # impossible distance: clamped to the top
    ],
)
def test_angle_from_distance_inverts_and_clamps(dist, scale, expected):
    assert mapping.angle_from_distance(dist, scale) == pytest.approx(expected)


def test_angles_from_distances_uses_a_scale_per_finger():
    distances = {finger: 40.0 for finger in mapping.FINGERS}
    angles = mapping.angles_from_distances(distances, mapping.DEFAULT_SCALE)
    assert angles["thumb"] == pytest.approx(180 - 40 * 3.5)
    assert angles["index"] == pytest.approx(80)


def test_angles_from_distances_falls_back_to_the_default_scale():
    distances = {finger: 40.0 for finger in mapping.FINGERS}
    assert mapping.angles_from_distances(distances) == mapping.angles_from_distances(
        distances, mapping.DEFAULT_SCALE
    )


def test_clamp_angles_keeps_the_servo_inside_its_range():
    angles = {"thumb": 0.0, "index": 180.0, "middle": 175.6, "ring": 4.2, "pinky": 90.0}
    assert mapping.clamp_angles(angles, 10, 170) == {
        "thumb": 10,
        "index": 170,
        "middle": 170,
        "ring": 10,
        "pinky": 90,
    }


def test_clamp_angles_returns_whole_degrees():
    angles = {finger: 90.4 for finger in mapping.FINGERS}
    assert all(isinstance(value, int) for value in mapping.clamp_angles(angles, 10, 170).values())
