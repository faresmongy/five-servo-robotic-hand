"""Turn hand landmarks into servo angles.

Pure geometry: nothing here touches a camera or a serial port, so the mapping
can be tested, printed and reasoned about on its own.

MediaPipe numbers the 21 landmarks of a hand like this:

    0 wrist
    1-4   thumb  (4 is the tip)
    5-8   index  (8 is the tip)
    9-12  middle (12 is the tip)
    13-16 ring   (16 is the tip)
    17-20 pinky  (20 is the tip)

For each finger we take the distance between its tip and the base of the
finger, and turn that distance into an angle: a closed finger has the tip close
to the base (short distance, large angle), an open finger has it far away
(long distance, small angle). The distance is measured in pixels of the camera
frame, so it depends on how far the hand is from the camera, which is why the
result is calibrated rather than exact.
"""

from __future__ import annotations

import math

FINGERS = ("thumb", "index", "middle", "ring", "pinky")

#: Landmark index of each fingertip.
TIP = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}

#: Landmark index of the base of each finger (the knuckle the tip curls toward).
BASE = {"thumb": 2, "index": 5, "middle": 9, "ring": 13, "pinky": 17}

#: How many degrees one pixel of distance is worth. The thumb moves through a
#: shorter distance than the other fingers, so it gets a larger scale and still
#: spans the servo travel.
DEFAULT_SCALE = {"thumb": 3.5, "index": 2.5, "middle": 2.5, "ring": 2.5, "pinky": 2.5}

MIN_ANGLE = 0.0
MAX_ANGLE = 180.0


def clamp(value: float, low: float = MIN_ANGLE, high: float = MAX_ANGLE) -> float:
    """Keep ``value`` inside ``low``..``high``."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Euclidean distance between two landmarks, in pixels."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def distances(points) -> dict[str, float]:
    """Tip-to-base distance for each finger.

    ``points`` is the 21 landmarks in order, as returned by the hand tracker.
    """
    if len(points) < 21:
        raise ValueError(f"expected 21 landmarks, got {len(points)}")
    return {finger: distance(points[TIP[finger]], points[BASE[finger]]) for finger in FINGERS}


def angle_from_distance(dist: float, scale: float) -> float:
    """A tip-to-base distance in pixels, as an angle in degrees.

    The mapping is the one the original script used: ``180 - dist * scale``,
    clamped to 0..180.
    """
    return clamp(MAX_ANGLE - dist * scale)


def angles_from_distances(
    finger_distances: dict[str, float], scale: dict[str, float] | None = None
) -> dict[str, float]:
    """Per-finger distances, as per-finger angles."""
    scale = DEFAULT_SCALE if scale is None else scale
    return {
        finger: angle_from_distance(finger_distances[finger], scale[finger]) for finger in FINGERS
    }


def clamp_angles(angles: dict[str, float], low: float, high: float) -> dict[str, int]:
    """Clamp each angle into the servo's safe range, as whole degrees.

    The safe range is what the servo can physically reach without pressing
    against its stop, so this is where the arm is protected from a hand at the
    edge of the camera frame.
    """
    return {finger: int(round(clamp(angles[finger], low, high))) for finger in FINGERS}
