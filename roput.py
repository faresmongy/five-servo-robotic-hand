"""Robotic arm that copies your hand.

A webcam feed goes to MediaPipe's hand tracking, which gives 21 landmarks per
hand. For each of the five fingers the distance between the fingertip and the
base of that finger becomes an angle, and the five angles go to an Arduino as
one line of text over a serial port.

The work is split into modules so each side can be changed on its own:

    roput_arm.vision       camera and hand tracking; knows nothing about servos
    roput_arm.mapping      landmarks to angles; pure geometry
    roput_arm.filtering    smoothing, so the servos do not buzz
    roput_arm.protocol     the wire format, and what may be sent
    roput_arm.serial_link  the serial port; knows nothing about the camera
    roput_arm.calibration  measuring the mapping against a real hand

Settings come from ``roput.config.json`` (or ``--config``, or ``ROPUT_CONFIG``).

    python roput.py --list-ports      what is plugged in
    python roput.py --show-config     what the script will use
    python roput.py --calibrate       measure the finger ranges on this camera
    python roput.py                   run the arm

Press q in the camera window to stop.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

from roput_arm import calibration, mapping
from roput_arm.config import (
    DEFAULT_CONFIG_NAME,
    Config,
    ConfigError,
    config_path,
    load_config,
)
from roput_arm.filtering import AngleSmoother
from roput_arm.ports import PortNotFound, describe_ports, list_ports, resolve_port
from roput_arm.protocol import ProtocolError
from roput_arm.serial_link import LinkError, SerialLink
from roput_arm.vision import HandTracker, VisionUnavailable

#: Seconds spent collecting samples in each calibration step.
CALIBRATION_SECONDS = 3.0
#: Seconds of countdown before each calibration step.
CALIBRATION_COUNTDOWN = 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Mirror your hand on a five-servo robotic arm.")
    parser.add_argument(
        "--config",
        help="settings file to read (default: roput.config.json when it exists)",
    )
    parser.add_argument(
        "--port",
        help="serial port to open, e.g. COM4 or /dev/ttyACM0 (overrides the config file)",
    )
    parser.add_argument(
        "--list-ports",
        action="store_true",
        help="list the serial ports the system reports, then exit",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="print the settings in use, then exit",
    )
    parser.add_argument(
        "--calibrate",
        action="store_true",
        help="measure the closed and open finger distances with the camera, then save them",
    )
    return parser


def print_config(config: Config) -> None:
    print(f"Settings from: {config.source}")
    print(f"  serial.port        {config.serial.port}")
    print(f"  serial.baudrate    {config.serial.baudrate}")
    print(f"  serial.port_match  {config.serial.port_match}")
    print(f"  serial.timeouts    read {config.serial.read_timeout}s, "
          f"write {config.serial.write_timeout}s")
    print(f"  servos.safe_range  {config.servos.safe_min}..{config.servos.safe_max}")
    if config.servos.calibration:
        print("  servos.calibration measured for all five fingers")
    else:
        print("  servos.calibration not set: run --calibrate for a better mapping")
    print(f"  smoothing          factor {config.smoothing.factor}, "
          f"deadband {config.smoothing.deadband} deg")
    print(f"  camera.index       {config.camera_index}")


def countdown(seconds: int, message: str) -> None:
    print(message)
    for remaining in range(seconds, 0, -1):
        print(f"  starting in {remaining}...", flush=True)
        time.sleep(1)


def collect_samples(tracker: HandTracker, session: calibration.CalibrationSession, phase: str,
                    seconds: float) -> int:
    """Record distances for ``seconds`` and return how many frames had a hand in them."""
    frames = 0
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        frame = tracker.read()
        if frame is None:
            raise VisionUnavailable("the camera stopped during calibration")
        if frame.points is None:
            continue
        session.add(mapping.distances(frame.points), phase)
        frames += 1
    return frames


def run_calibration(config: Config, path: Path) -> int:
    """Measure the closed and open distance of each finger and save them."""
    session = calibration.CalibrationSession()

    with HandTracker(camera_index=config.camera_index) as tracker:
        countdown(
            CALIBRATION_COUNTDOWN,
            "Step 1: hold your hand CLOSED, fingers curled, in front of the camera.",
        )
        closed_frames = collect_samples(tracker, session, "closed", CALIBRATION_SECONDS)
        countdown(
            CALIBRATION_COUNTDOWN,
            "Step 2: open your hand wide, palm to the camera, and hold it there.",
        )
        open_frames = collect_samples(tracker, session, "open", CALIBRATION_SECONDS)

    print(f"Collected {closed_frames} closed and {open_frames} open frames.")

    try:
        ranges = session.result()
    except calibration.CalibrationError as exc:
        print(f"Calibration failed: {exc}", file=sys.stderr)
        return 2

    written = calibration.save_calibration(path, ranges)
    for finger in mapping.FINGERS:
        measured = ranges[finger]
        print(f"  {finger:<7} closed {measured.closed:6.1f} px   open {measured.open:6.1f} px")
    print(f"Saved to {written}. Run the script again to use it.")
    return 0


def angles_for_frame(config: Config, points) -> dict[str, int]:
    """Landmarks in, safe whole angles out."""
    distances = mapping.distances(points)
    if config.servos.calibration:
        angles = calibration.angles_from_calibration(distances, config.servos.calibration)
    else:
        angles = mapping.angles_from_distances(distances, config.servos.scale)
    return mapping.clamp_angles(angles, config.servos.safe_min, config.servos.safe_max)


def run_arm(config: Config, port: str) -> int:
    """Open the serial port and the camera, and follow the hand until q is pressed."""
    link = SerialLink(config.serial, port=port)
    tracker = HandTracker(camera_index=config.camera_index)
    smoother = AngleSmoother(config.smoothing.factor, config.smoothing.deadband)
    safe_range = (config.servos.safe_min, config.servos.safe_max)

    try:
        link.open()
        print(f"Connected to {link.port} at {config.serial.baudrate} baud")

        tracker.open()
        while True:
            frame = tracker.read()
            if frame is None:
                break
            if frame.points is None:
                continue  # no hand in this frame: hold the last position
            smoothed = smoother.update(angles_for_frame(config, frame.points))
            safe = mapping.clamp_angles(smoothed, *safe_range)
            link.send_angles(safe, safe_range)
    finally:
        tracker.close()
        link.close()

    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_ports:
        print(f"Serial ports: {describe_ports(list_ports())}")
        return 0

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Configuration problem: {exc}", file=sys.stderr)
        return 2

    if args.port:
        config = replace(config, serial=replace(config.serial, port=args.port))

    if args.show_config:
        print_config(config)
        return 0

    if args.calibrate:
        target = config_path(args.config) or Path(DEFAULT_CONFIG_NAME)
        try:
            return run_calibration(config, target)
        except VisionUnavailable as exc:
            print(f"Problem: {exc}", file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            print("Stopped.")
            return 0

    try:
        port = resolve_port(config.serial)
    except PortNotFound as exc:
        print(f"Serial port problem: {exc}", file=sys.stderr)
        return 2

    try:
        return run_arm(config, port)
    except ProtocolError as exc:
        print(f"Refusing to send an invalid command: {exc}", file=sys.stderr)
        return 2
    except (LinkError, VisionUnavailable) as exc:
        print(f"Problem: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
