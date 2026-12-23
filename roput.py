"""Robotic arm that copies your hand.

A webcam feed goes to MediaPipe's hand tracking, which gives 21 landmarks per
hand. For each of the five fingers the distance between the fingertip and the
base of that finger becomes a 0-180 degree value, and the five values go to an
Arduino as one line of text over a serial port.

The work is split into modules so each side can be changed on its own:

    roput_arm.vision       camera and hand tracking; knows nothing about servos
    roput_arm.mapping      landmarks to angles; pure geometry
    roput_arm.serial_link  the serial port; knows nothing about the camera

The serial port is not hard-coded: it comes from ``roput.config.json`` (or the
``--port`` flag). ``--list-ports`` shows what is plugged in, ``--show-config``
shows the settings in use.

Press q in the camera window to stop.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace

from roput_arm import mapping
from roput_arm.protocol import ProtocolError
from roput_arm.config import Config, ConfigError, load_config
from roput_arm.ports import PortNotFound, describe_ports, list_ports, resolve_port
from roput_arm.serial_link import LinkError, SerialLink
from roput_arm.vision import HandTracker, VisionUnavailable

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
    return parser


def print_config(config: Config) -> None:
    print(f"Settings from: {config.source}")
    print(f"  serial.port        {config.serial.port}")
    print(f"  serial.baudrate    {config.serial.baudrate}")
    print(f"  serial.port_match  {config.serial.port_match}")
    print(f"  servos.safe_range  {config.servos.safe_min}..{config.servos.safe_max}")
    print(f"  camera.index       {config.camera_index}")


def run_arm(config: Config, port: str) -> int:
    """Open the serial port and the camera, and follow the hand until q is pressed."""
    link = SerialLink(config.serial, port=port)
    tracker = HandTracker(camera_index=config.camera_index)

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
            distances = mapping.distances(frame.points)
            angles = mapping.angles_from_distances(distances, config.servos.scale)
            safe = mapping.clamp_angles(angles, config.servos.safe_min, config.servos.safe_max)
            link.send_angles(safe, (config.servos.safe_min, config.servos.safe_max))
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
