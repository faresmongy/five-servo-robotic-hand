"""Smoothing, so the arm does not shake.

MediaPipe jitters a few pixels from frame to frame, and the distance-to-angle
mapping turns a couple of pixels into several degrees, which makes a servo
buzz. Two things fix that:

- an exponential moving average, so a single noisy frame only moves the arm a
  fraction of the way to the new value
- a deadband, so a change smaller than a few degrees is ignored completely and
  the servo gets no new command at all

Both are configurable: ``smoothing.factor`` (0.4 by default) and
``smoothing.deadband`` in degrees.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .mapping import FINGERS


@dataclass
class AngleSmoother:
    """Exponential smoothing with a deadband, one state per finger."""

    factor: float = 0.4
    deadband: float = 1.0
    _previous: dict[str, float] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if not 0 < self.factor <= 1:
            raise ValueError(f"smoothing.factor must be in (0, 1], got {self.factor}")
        if self.deadband < 0:
            raise ValueError(f"smoothing.deadband must be zero or more, got {self.deadband}")

    def reset(self, angles: Mapping[str, float] | None = None) -> None:
        """Forget the history, optionally starting from ``angles``."""
        self._previous = {} if angles is None else {finger: float(angles[finger]) for finger in FINGERS}

    def update(self, angles: Mapping[str, float]) -> dict[str, float]:
        """The smoothed angles for this frame."""
        if not self._previous:
            self._previous = {finger: float(angles[finger]) for finger in FINGERS}
            return dict(self._previous)

        smoothed = {}
        for finger in FINGERS:
            target = float(angles[finger])
            previous = self._previous[finger]
            if abs(target - previous) < self.deadband:
                smoothed[finger] = previous
            else:
                smoothed[finger] = previous + self.factor * (target - previous)
        self._previous = smoothed
        return dict(smoothed)
