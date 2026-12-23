"""Robotic arm that copies your hand.

A webcam feed goes to MediaPipe's hand tracking. For each of the five fingers
the script measures the distance between the fingertip and the base of that
finger, turns it into a 0-180 degree value, smooths it, and writes the five
values as one line over the serial port. An Arduino reads that line and drives
the servos.

The serial port is not hard-coded: it comes from ``roput.config.json`` (or the
``--port`` flag). Run ``python roput.py --list-ports`` to see what is plugged
in, and ``python roput.py --show-config`` to see the settings in use.

Press q in the camera window to stop.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from dataclasses import replace

from roput_arm.config import Config, ConfigError, load_config
from roput_arm.ports import PortNotFound, describe_ports, list_ports, resolve_port

# ============================
# رقم كل landmark
# ============================
THUMB_TIP = 4
INDEX_TIP = 8
MIDDLE_TIP = 12
RING_TIP = 16
PINKY_TIP = 20

THUMB_BASE = 2
INDEX_BASE = 5
MIDDLE_BASE = 9
RING_BASE = 13
PINKY_BASE = 17


def calc_angle(tip, base, scale=2.5):
    """Turn the distance between two landmarks into a 0-180 servo angle."""
    dx = tip[0] - base[0]
    dy = tip[1] - base[1]
    dist = math.sqrt(dx * dx + dy * dy)
    angle = int(180 - dist * scale)  # Flip الحركة
    if angle < 0:
        angle = 0
    if angle > 180:
        angle = 180
    return angle


def smooth(a, b, factor=0.4):
    return int(a * (1 - factor) + b * factor)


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


def load_vision_libraries():
    """Import the camera and hand-tracking libraries, with a clear message if missing."""
    try:
        import cv2
        import mediapipe as mp
    except ImportError as exc:
        raise SystemExit(
            f"Missing library: {exc.name}. Install the dependencies with "
            "'pip install -r requirements.txt', then run the script again."
        ) from exc
    return cv2, mp


def run_arm(config: Config, port: str) -> int:
    """Open the camera and the serial port, and mirror the hand until q is pressed."""
    import serial

    cv2, mp = load_vision_libraries()

    print(f"Opening {port} at {config.serial.baudrate} baud")
    arduino = serial.Serial(port, config.serial.baudrate)
    time.sleep(2)  # the Arduino resets when the port opens

    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
    mp_draw = mp.solutions.drawing_utils

    cap = cv2.VideoCapture(config.camera_index)
    prev_angles = [90, 90, 90, 90, 90]

    try:
        while True:
            ret, img = cap.read()
            if not ret:
                print("Camera stopped sending frames", file=sys.stderr)
                break
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            results = hands.process(img_rgb)

            if results.multi_hand_landmarks:
                hand = results.multi_hand_landmarks[0]
                h, w, _ = img.shape
                lm = [(int(point.x * w), int(point.y * h)) for point in hand.landmark]

                thumb_angle = calc_angle(lm[THUMB_TIP], lm[THUMB_BASE], scale=3.5)
                index_angle = calc_angle(lm[INDEX_TIP], lm[INDEX_BASE])
                middle_angle = calc_angle(lm[MIDDLE_TIP], lm[MIDDLE_BASE])
                ring_angle = calc_angle(lm[RING_TIP], lm[RING_BASE])
                pinky_angle = calc_angle(lm[PINKY_TIP], lm[PINKY_BASE])

                angles = [
                    smooth(prev_angles[0], thumb_angle),
                    smooth(prev_angles[1], index_angle),
                    smooth(prev_angles[2], middle_angle),
                    smooth(prev_angles[3], ring_angle),
                    smooth(prev_angles[4], pinky_angle),
                ]
                prev_angles = angles.copy()

                data = f"{angles[0]},{angles[1]},{angles[2]},{angles[3]},{angles[4]}\n"
                arduino.write(data.encode())

                mp_draw.draw_landmarks(img, hand, mp_hands.HAND_CONNECTIONS)

            cv2.imshow("Hand Control", img)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        arduino.close()
        cv2.destroyAllWindows()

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
        print(f"Settings from: {config.source}")
        print(f"  serial.port        {config.serial.port}")
        print(f"  serial.baudrate    {config.serial.baudrate}")
        print(f"  serial.port_match  {config.serial.port_match}")
        print(f"  camera.index       {config.camera_index}")
        return 0

    try:
        port = resolve_port(config.serial)
    except PortNotFound as exc:
        print(f"Serial port problem: {exc}", file=sys.stderr)
        return 2

    return run_arm(config, port)


if __name__ == "__main__":
    raise SystemExit(main())
