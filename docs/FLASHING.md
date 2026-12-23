# Flashing the Arduino

The sketch is `arduino/roput_arm/roput_arm.ino`. It needs the `Servo` library,
which ships with the Arduino IDE.

## With the Arduino IDE

1. Install the Arduino IDE (2.x) and open it.
2. **Tools > Board**: pick your board. On an Uno-class board choose *Arduino
   Uno*; on a Nano choose *Arduino Nano* and the right processor.
3. **Tools > Port**: pick the port the board is on. On Windows it looks like
   `COM4`, on Linux `/dev/ttyACM0`, on macOS `/dev/cu.usbmodem...`. If no port
   shows up, the cable may be a charge-only cable, or the board's USB driver is
   missing.
4. Open `arduino/roput_arm/roput_arm.ino`.
5. Change the example values at the top of the sketch to match your build:
   `PINS` to the pins your servo signal wires are on, and `SAFE_MIN` / `SAFE_MAX`
   to the range your servos reach without pressing against their stops. Keep
   `servos.safe_range` in `roput.config.json` the same as those two numbers. The
   sketch ships with example values, not with your wiring.
6. **Sketch > Verify** to compile, then **Sketch > Upload**.
7. Open **Tools > Serial Monitor** at **115200 baud**. Type `90,90,90,90,90`
   and press Enter: all five servos should move to the middle of their travel.
   Type `300,90,90,90,90`: nothing should move, because the value is outside
   the safe range.

**Close the Serial Monitor before running `python roput.py`.** Only one program
can hold a serial port, and the Python script is the one that needs it while the
arm is running.

## With arduino-cli

```bash
arduino-cli core install arduino:avr
arduino-cli lib install Servo
arduino-cli compile --fqbn arduino:avr:uno arduino/roput_arm
arduino-cli upload  --fqbn arduino:avr:uno -p /dev/ttyACM0 arduino/roput_arm
```

The compile line above was run against this repository and succeeds: 5378 bytes
of program storage (16% of an Uno) and 264 bytes of dynamic memory (12%). That
was checked with arduino-cli 1.6.1, platform `arduino:avr` 1.8.8 and `Servo`
1.3.0. The upload was not run, because it needs the board.

## After flashing

```bash
python roput.py --list-ports     # confirm the board is there
python roput.py --show-config    # confirm the settings
python roput.py                  # run the arm, press q in the window to stop
```
