# Five-servo robotic hand

A five-servo robotic hand that mirrors the movement of a human hand in real time: five servos, one per finger.

A webcam feed goes to MediaPipe's hand tracking. For each of the five fingers the script measures the distance between the fingertip and the base of that finger, turns it into a 0-180 degree value, smooths it so the servos do not jitter, and writes the five values as one line over the serial port. An Arduino reads that line and drives the servos.

## Demo

![The printed hand on a lace tablecloth beside the laptop running the script](docs/demo/preview.gif)

[Watch the demo video](docs/demo/demo.mp4) (22 seconds, 1.7 MB). The GIF above is
a six-second close crop of the same recording.

What is on screen, and nothing more: a white printed five-fingered hand lying on
a lace tablecloth, a breadboard with the servo wiring and a servo beside it, and
a laptop above them running the Python script. The laptop's screen shows the
webcam feed with MediaPipe's 21 landmarks drawn over the hand, and the console
output scrolling below it. The printed fingers move as the hand on the webcam
feed moves. The face visible in the laptop's camera window is blurred on
purpose - it is the person holding the hand to the camera, and the blur should
stay.

The clip shows the loop running on the real arm. It is not a measurement: there
is no terminal close-up, no slow sweep and no pan across the wiring, and nothing
in it says how closely the arm follows the hand. The recording is cropped to the
build and re-encoded for size, and the action runs continuously with no cuts. A
still of the same build is in [`docs/HARDWARE.md`](docs/HARDWARE.md).

## What you need

- Python 3 with `opencv-python`, `mediapipe` and `pyserial` (`pip install -r requirements.txt`)
- An Arduino with five servos, running the sketch in `arduino/roput_arm/roput_arm.ino`
- A supply for the servos, separate from the board (hobby servos usually take 5-6 V; the right supply depends on the servos you use, and is not specified here)
- A webcam

[`docs/HARDWARE.md`](docs/HARDWARE.md) covers the parts, what they cost, and what is still missing from the record: the demo and the build photo show the real arm, but there is no schematic and no copy of the sketch that runs on it.

## Run it

```bash
pip install -r requirements.txt
python roput.py
```

Install from `requirements.txt` rather than naming the packages: the mediapipe
pin in that file is what keeps `mp.solutions.hands` available.

The serial port is not hard-coded. Copy the example settings file and edit it if you need to:

```bash
cp roput.config.example.json roput.config.json
```

`serial.port` is `auto` by default, which picks the first port whose name or description looks like an Arduino (`Arduino`, `CH340`, `USB Serial`, `usbmodem`, `ttyACM`). To name the port yourself, set it to `COM4`, `/dev/ttyACM0`, or whatever your board shows:

```json
{ "serial": { "port": "COM4", "baudrate": 115200 } }
```

Two commands help when the port is wrong:

```bash
python roput.py --list-ports     # what the system reports
python roput.py --show-config    # what the script will use, and from which file
```

Every read and write has a timeout: `serial.write_timeout` (0.5s by default) is how long a write may block before it is treated as a dead link, and `serial.read_timeout` (1s) is how long a read waits for a line before giving up. The script never sits waiting on the port forever.

If the USB cable is pulled while the script is running, the link closes the dead port and tries to reopen it (`serial.reconnect_attempts` times, `serial.reconnect_delay` seconds apart). When that fails it stops with a message naming the port and the reason, instead of freezing. `serial.settle_seconds` is how long to wait after opening the port before sending, because the board resets when the port opens.

`--port COM4` overrides the file for one run, and `ROPUT_CONFIG=/path/to/settings.json` points at a different file. If the chosen port is not there, the script stops with a message that lists the ports it did find instead of failing with a traceback.

Press `q` in the camera window to stop.

## How it works

The script is split into modules, so the camera side and the Arduino side do not
know about each other:

```
roput.py              the loop: read a frame, get angles, send them
roput_arm/vision.py   camera and MediaPipe hand tracking
roput_arm/mapping.py  landmarks to angles (pure geometry, no camera, no port)
roput_arm/serial_link.py  open the port, write one line
roput_arm/config.py   settings from roput.config.json
roput_arm/ports.py    which serial port to use
```

### Confirm against your hardware

The [demo](#demo) shows the real arm, but the values in the sketch are not read
off it. The wiring was never written down as a pin list, and the servo, battery
and board models are not named anywhere, so the pins and the safe range stay
example values chosen to make the sketch complete and compile. Check all of
these before flashing, and change what does not match:

- **Which pin each servo is on.** `PINS` at the top of the sketch is
  `{3, 5, 6, 9, 10}` for thumb, index, middle, ring and pinky: PWM-capable pins
  on an Uno-class board, not your wiring. Put your own pins there.
- **The safe angle range for the servos you actually use.** `SAFE_MIN` and
  `SAFE_MAX` in the sketch (10 and 170) are an example with a margin at each end.
  Set them to the range your servos reach without pressing against their stops,
  and keep `servos.safe_range` in `roput.config.json` the same.
- **The power supply.** The servos need their own supply with a common ground to
  the board, because a USB port cannot feed five of them moving together. The
  voltage and current depend on the servos, and nothing here names a part.
- **The order of the fingers.** The sketch assumes the pins are in the order
  thumb, index, middle, ring, pinky, which is also the order of the serial line.

### Documentation

| document | what it answers |
| --- | --- |
| [`docs/MAPPING.md`](docs/MAPPING.md) | which landmarks are used, how a distance becomes an angle, what calibration changes, why the result is approximate |
| [`docs/PROTOCOL.md`](docs/PROTOCOL.md) | the exact line format, the baud rate, what the board does with a bad line, the timeouts, what happens when the cable is pulled |
| [`docs/HARDWARE.md`](docs/HARDWARE.md) | the parts, an estimate of what they cost with the prices and shops it came from, and the documentation that is missing |
| [`docs/WIRING.md`](docs/WIRING.md) | the pin table and a wiring diagram, labelled as the reference build with example pins |
| [`docs/FLASHING.md`](docs/FLASHING.md) | flashing the sketch with the Arduino IDE or arduino-cli, and the serial-monitor check before running the script |
| [`docs/ASSEMBLY.md`](docs/ASSEMBLY.md) | assembly and run steps in order, from mounting the servos to pressing q, with a symptom table for when something does not move |

### The loop

1. MediaPipe returns 21 hand landmarks per frame.
2. For each finger, `calc_angle` takes the tip and the base landmark, measures the distance between them and maps it to an angle, with a larger scale for the thumb so its shorter range still spans the servo travel.
3. The angles are smoothed (`smooth`, factor 0.4) against the previous frame.
4. The five angles are sent as `thumb,index,middle,ring,pinky` on one line at 115200 baud.

## Calibration and smoothing

The mapping assumes a fixed number of degrees per pixel of fingertip-to-base distance, which depends on the camera and on how far the hand is from it. `python roput.py --calibrate` measures the two ends of each finger's travel on your setup: hold the hand closed for three seconds, then open wide for three seconds. It saves the measured distances under `servos.calibration` in the config file, and from then on angles come from where the distance sits between closed and open. It refuses samples where a finger barely moved, and says which finger.

Jitter is reduced in two ways: an exponential moving average (`smoothing.factor`, 0.4) and a deadband (`smoothing.deadband`, 1 degree) that ignores changes smaller than itself, so a still hand stops sending new commands instead of making the servos buzz.

## Safe angles

Angles are clamped to `servos.safe_range` (default `[10, 170]`) before they are sent, so a hand at the edge of the frame cannot drive a servo into its stop. The layer that writes to the port checks again and refuses to send anything that is not a whole number inside that range: text, `NaN`, a missing finger or a value past the limit raises an error instead of going to the board.

## Honest limits

The angle is estimated from the distance between two landmarks, not from the real joint angle, so the mapping is approximate; `--calibrate` measures the ends of each finger's travel, which helps, but it does not recover the joint angle. These are hobby servos with no position feedback, so the arm follows the hand roughly rather than precisely. Good for a demo, not for anything that needs accuracy.

There is also no measured accuracy: nothing in this repository says how closely the arm follows a hand, and the sketch in `arduino/` is a reference implementation of the protocol rather than a copy of what runs on the physical arm.

## Technical decisions

- **MediaPipe for the hand, plain Python for the geometry.** No training, no dataset, and the angles stay inspectable arithmetic.
- **Angles computed tip-to-base and clamped to a per-finger safe range before they are sent.** A bad landmark must not be able to drive a servo into its own stop.
- **The serial link is a separate module from the vision code**, so it can be tested against a mock port without a board attached.
- **One line of text per frame, five integers**, and anything that does not parse is rejected rather than guessed at.
- **A moving-average filter and a calibration step**, because raw landmarks jitter and every arm has different travel.

## Problems hit and how they were fixed

- Serial reads and writes had no timeouts, so a board that stopped answering could hang the loop. Both now time out.
- A dropped connection was not noticed, and the program kept writing into a closed port. It is now detected, closed and reopened.
- The port was hard-coded to `COM9`. It is now chosen in the config, with auto-detection as the default.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

102 tests, none of which needs a camera, an Arduino or a serial port:

| file | what it checks |
| --- | --- |
| `tests/test_mapping.py` | tip-to-base distances, the distance-to-angle mapping and its clamps, whole-degree output |
| `tests/test_protocol.py` | the line format, finger order, and the rejection of text, `NaN`, out-of-range values, missing and extra fingers |
| `tests/test_serial_link.py` | the serial handler against a mock port: what is written, the timeouts passed to the port, reconnect after a drop, a write timeout that is not retried, reads that time out |
| `tests/test_config.py` | defaults, overrides, and the error for each bad setting, by name |
| `tests/test_filtering.py` | the deadband, the moving average, and that the filter really does reduce jitter |
| `tests/test_calibration.py` | percentile ranges, refusal of a finger that barely moved, save and load round trip |
| `tests/test_ports.py` | auto-detection, a named port that is missing, a pattern that matches nothing |
| `tests/test_vision.py` | the tracker against a fake frame source; skipped when opencv or mediapipe is not installed |

The GitHub workflow runs ruff and pytest on every push.

## Licence

MIT; see [LICENSE](LICENSE).

## Contact

Fares Mongy · [fmongy9@gmail.com](mailto:fmongy9@gmail.com) · [LinkedIn](https://www.linkedin.com/in/fares-mongy-1ba705391)
