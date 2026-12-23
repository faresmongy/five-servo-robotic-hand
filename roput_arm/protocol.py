"""The wire format between Python and the Arduino.

One command is one ASCII line:

    90,90,90,90,90\\n

Five whole numbers from 0 to 180, comma separated, newline at the end, in the
order thumb, index, middle, ring, pinky. Nothing else goes over the wire: no
checksum and no reply, which keeps the sketch small. A line cut in half by a
board reset is simply ignored by the sketch.

Validation lives here, at the edge, so a bad value can never reach the servos:

- a value that is not a real number (text, ``None``, NaN, infinity) is rejected
- a value outside the servo's configured safe range is rejected
- a missing or an extra finger is rejected

The mapping stage clamps angles into the safe range, so anything rejected here
is a bug rather than a rounding error, and it is better to stop than to drive a
servo past its stop.
"""

from __future__ import annotations

import math
from typing import Mapping

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
MIN_ANGLE = 0
MAX_ANGLE = 180


class ProtocolError(ValueError):
    """A value that must not be sent to the board."""


def coerce_angle(value, low: int = MIN_ANGLE, high: int = MAX_ANGLE) -> int:
    """``value`` as a whole angle inside ``low``..``high``, or :class:`ProtocolError`."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProtocolError(f"servo angle must be a number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ProtocolError(f"servo angle must be a finite number, got {value!r}")
    angle = int(round(value))
    if angle < low or angle > high:
        raise ProtocolError(f"servo angle {angle} is outside the safe range {low}..{high}")
    return angle


def as_finger_list(angles) -> list:
    """The five angles as a list in wire order, from a mapping or a sequence."""
    if isinstance(angles, Mapping):
        missing = [finger for finger in FINGERS if finger not in angles]
        extra = [key for key in angles if key not in FINGERS]
        if missing or extra:
            raise ProtocolError(
                f"expected the fingers {', '.join(FINGERS)}; "
                f"missing: {', '.join(missing) or 'none'}; unknown: {', '.join(extra) or 'none'}"
            )
        return [angles[finger] for finger in FINGERS]
    values = list(angles)
    if len(values) != len(FINGERS):
        raise ProtocolError(f"expected {len(FINGERS)} angles, got {len(values)}")
    return values


def encode_angles(angles, safe_range: tuple[int, int] = (MIN_ANGLE, MAX_ANGLE)) -> str:
    """The line to send, without the newline."""
    low, high = int(safe_range[0]), int(safe_range[1])
    values = [coerce_angle(value, low, high) for value in as_finger_list(angles)]
    return ",".join(str(value) for value in values)


def parse_line(line: str) -> dict[str, int]:
    """Read a line in the same format, for boards whose sketch replies."""
    parts = [part.strip() for part in line.strip().split(",")]
    if len(parts) != len(FINGERS):
        raise ProtocolError(f"expected {len(FINGERS)} values, got {len(parts)}: {line!r}")
    parsed = {}
    for finger, part in zip(FINGERS, parts):
        try:
            value = int(part)
        except ValueError as exc:
            raise ProtocolError(f"{finger} is not a whole number: {part!r}") from exc
        parsed[finger] = coerce_angle(value)
    return parsed
