# Assembly and run, in order

![The finished build: printed hand, breadboard with servo wiring, laptop running the script](demo/build-still.png)

A numbered procedure from parts on the table to a hand moving five servos. It
assumes the reference build: example pins, a separate servo supply, an
Uno-class board. Change the pins to match your own wiring and keep the sketch
and `roput.config.json` in step.

## Build

1. **Mount the five servos** so each one can move one finger of the hand
   mechanism through its travel without hitting a stop. Note which servo is
   thumb, index, middle, ring and pinky; the order matters for the wiring.
2. **Wire the signal wires.** Each servo's signal wire (orange or yellow) goes to
   a PWM pin: D3, D5, D6, D9, D10 for thumb, index, middle, ring and pinky in
   the example build. See [WIRING.md](WIRING.md).
3. **Wire the servo power.** All five red wires go to the positive terminal of a
   separate supply (example: 5 V 2 A). Do not use the board's 5 V pin.
4. **Join the grounds.** The supply's negative terminal, the servos' ground wires
   and the board's `GND` all connect together.
5. **Check the pin table against the sketch** before powering anything: the
   `PINS` array in `arduino/roput_arm/roput_arm.ino` has to match what you just
   wired, in the same order.
6. **Set the safe range.** In the sketch, `SAFE_MIN` and `SAFE_MAX` (example 10
   and 170) have to be inside what your servos can reach without pressing
   against their stops.

## Flash

7. **Connect the board** to the computer with a data USB cable.
8. **Flash the sketch** following [FLASHING.md](FLASHING.md): Arduino IDE or
   arduino-cli, correct board and port, then upload.
9. **Test the board alone** in the serial monitor at 115200 baud: type
   `90,90,90,90,90` and press Enter. All five servos should move to the middle
   of their travel. Type `300,90,90,90,90` and nothing should move, because 300
   is outside the safe range.
10. **Close the serial monitor.** Only one program can hold the port.

## Run the computer side

11. **Install the Python dependencies:**

    ```bash
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    ```

12. **Find the port:**

    ```bash
    python roput.py --list-ports
    ```

13. **Configure it.** Copy the example settings and set the port if `auto` does
    not find the board:

    ```bash
    cp roput.config.example.json roput.config.json
    python roput.py --show-config
    ```

14. **Calibrate against your camera** (recommended, no board needed):

    ```bash
    python roput.py --calibrate
    ```

    Hold the hand closed for three seconds, then open wide for three seconds.

15. **Run it:**

    ```bash
    python roput.py
    ```

16. **Try the hand**: fingers curled should drive the servos one way, an open
    hand the other. Press **q** in the camera window to stop.

## If it does not work

| symptom | first thing to check |
| --- | --- |
| `Serial port problem: ... is not available` | the port name in `roput.config.json`, and `--list-ports` |
| `could not open serial port ... Access is denied` | another program holds the port - the Arduino IDE serial monitor is the usual one |
| the script runs, nothing moves | the sketch is flashed, the baud rate matches, and the signal wires are on the pins in `PINS` |
| the servos twitch and reset the board | the servos are drawing power from the board instead of their own supply |
| the arm moves the wrong way or the wrong finger | the order of `PINS` and the order of the serial line (thumb to pinky) |
| movement is jerky | raise `smoothing.factor` toward 1 for a smoother, slower follow, or raise `smoothing.deadband` |
