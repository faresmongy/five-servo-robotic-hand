"""Calibrate the finger-to-angle mapping against a real hand.

The mapping starts from the distance between a fingertip and the base of the
finger, measured in pixels. That distance depends on the camera: its lens, its
distance from the hand, and how far the hand is from it. One fixed scale per
finger is therefore only roughly right.

Calibration measures the two ends of each finger's travel on this machine:
the distance with the hand closed and the distance with it open wide. Angles
then come from where the distance sits between those two ends, which is
independent of the camera and of how far away the hand is.

``python roput.py --calibrate`` runs it and writes the result into the config
file, under ``servos.calibration``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .mapping import FINGERS, MAX_ANGLE, MIN_ANGLE, clamp


#: A finger has to travel at least this many pixels between the two steps.
MIN_TRAVEL_PX = 10.0


class CalibrationError(Exception):
    """The samples do not describe a usable range."""


@dataclass(frozen=True)
class FingerRange:
    """The tip-to-base distance with the finger closed and open wide, in pixels."""

    closed: float
    open: float

    def angle(self, dist: float) -> float:
        """Where ``dist`` sits between closed and open, as an angle."""
        span = self.open - self.closed
        if span <= 0:
            raise CalibrationError(
                f"finger range closed={self.closed:.1f} open={self.open:.1f} is empty; "
                "run the calibration again"
            )
        fraction = clamp((dist - self.closed) / span, 0.0, 1.0)
        return clamp(MAX_ANGLE - fraction * MAX_ANGLE, MIN_ANGLE, MAX_ANGLE)


@dataclass
class CalibrationSession:
    """Collects closed and open samples and turns them into ranges."""

    closed_samples: dict[str, list[float]] | None = None
    open_samples: dict[str, list[float]] | None = None
    margin: float = 0.1

    def __post_init__(self) -> None:
        if self.closed_samples is None:
            self.closed_samples = {finger: [] for finger in FINGERS}
        if self.open_samples is None:
            self.open_samples = {finger: [] for finger in FINGERS}
        if not 0 <= self.margin < 0.5:
            raise ValueError(f"margin must be in [0, 0.5), got {self.margin}")

    def add(self, distances: Mapping[str, float], phase: str) -> None:
        """Record one frame's distances for ``phase`` ('closed' or 'open')."""
        if phase == "closed":
            samples = self.closed_samples
        elif phase == "open":
            samples = self.open_samples
        else:
            raise ValueError(f"phase must be 'closed' or 'open', got {phase!r}")
        for finger in FINGERS:
            samples[finger].append(float(distances[finger]))

    def counts(self) -> tuple[int, int]:
        """How many frames were collected for each phase."""
        first = FINGERS[0]
        return len(self.closed_samples[first]), len(self.open_samples[first])

    def result(self) -> dict[str, FingerRange]:
        """The measured range per finger, or :class:`CalibrationError` if unusable."""
        ranges = {}
        problems = []
        for finger in FINGERS:
            closed_frames = self.closed_samples[finger]
            open_frames = self.open_samples[finger]
            if not closed_frames or not open_frames:
                problems.append(f"{finger} ({len(closed_frames)} closed, {len(open_frames)} open)")
                continue
            # Percentiles rather than min/max, so one stray frame at the start
            # or the end of a step does not set the range.
            closed = _percentile(closed_frames, self.margin)
            opened = _percentile(open_frames, 1 - self.margin)
            if opened - closed < MIN_TRAVEL_PX:
                problems.append(f"{finger} ({closed:.1f} px closed, {opened:.1f} px open)")
                continue
            ranges[finger] = FingerRange(closed=round(closed, 2), open=round(opened, 2))

        if problems:
            raise CalibrationError(
                "these fingers were not usable: "
                + "; ".join(problems)
                + f". Each finger needs at least {MIN_TRAVEL_PX:.0f} px of travel between the "
                "closed and the open step, and samples from both steps. Hold the whole hand in "
                "view, move the finger further, and run the calibration again."
            )
        return ranges


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = fraction * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def angles_from_calibration(
    distances: Mapping[str, float], ranges: Mapping[str, FingerRange]
) -> dict[str, float]:
    """Per-finger angles using the measured ranges."""
    return {finger: ranges[finger].angle(distances[finger]) for finger in FINGERS}


def ranges_from_json(data: Mapping[str, Mapping[str, float]]) -> dict[str, FingerRange]:
    """Read ``servos.calibration`` from parsed JSON."""
    ranges = {}
    for finger, pair in data.items():
        if finger not in FINGERS:
            raise CalibrationError(f"unknown finger {finger!r} in the calibration")
        try:
            closed = float(pair["closed"])
            opened = float(pair["open"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CalibrationError(
                f"servos.calibration.{finger} needs numeric 'closed' and 'open' values"
            ) from exc
        ranges[finger] = FingerRange(closed=closed, open=opened)
    missing = [finger for finger in FINGERS if finger not in ranges]
    if missing:
        raise CalibrationError(
            f"servos.calibration is missing {', '.join(missing)}; run 'python roput.py --calibrate'"
        )
    return ranges


def save_calibration(path: str | Path, ranges: Mapping[str, FingerRange]) -> Path:
    """Write the ranges into ``path``, keeping any other settings already there."""
    path = Path(path)
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CalibrationError(f"{path} is not valid JSON, fix it first: {exc}") from exc
        if not isinstance(data, dict):
            raise CalibrationError(f"{path} does not hold a JSON object")
    servos = data.setdefault("servos", {})
    if not isinstance(servos, dict):
        raise CalibrationError(f"{path}: 'servos' is not a JSON object")
    servos["calibration"] = {
        finger: {"closed": round(ranges[finger].closed, 2), "open": round(ranges[finger].open, 2)}
        for finger in FINGERS
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path
