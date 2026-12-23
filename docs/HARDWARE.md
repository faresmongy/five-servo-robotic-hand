# The hardware, and what this repository does not record

## What the project needs

Nothing on this page is a record of a particular arm. The repository names no
servo model, no battery and no board model, and the values in the sketch are
example values chosen so it compiles, not Fares's wiring. Everything below is
what the code implies a build needs, and what to check against your own.

From the code and the sketch, the arm is:

- **one Arduino board** with a USB connection to the computer, since the script
  talks to it over a serial port at 115200 baud;
- **five hobby servos**, one per finger, driven by the board's servo library;
- **a separate supply for the servos**, with its ground connected to the
  board's ground (hobby servos usually take 5-6 V; the right voltage and current
  depend on the servos, and no part is named here). A USB port cannot supply the current five servos draw when
  they move together, and powering them from the board's 5 V pin browns out the
  board mid-move;
- **a webcam** the computer can open with OpenCV (index 0 by default, see
  `camera.index`).

That is the whole bill of materials this repository supports. Nothing here
needs a sensor on the arm itself: the servos are commanded open loop, with no
position feedback.

## What is missing from this repository

This is worth saying plainly, because the honest state of a hardware project is
part of its documentation:

- **No circuit diagram or schematic.** There is no wiring drawing in the repo.
- **No photographs** of the arm, the wiring, or the board.
- **No record of the sketch that actually runs on the arm.** The repository had
  no `.ino` file at all; `arduino/roput_arm/roput_arm.ino` was added as a
  reference implementation of the protocol in [PROTOCOL.md](PROTOCOL.md), not as
  a copy of a sketch that was flashed and tested on hardware.
- **No servo model, no torque rating, no board model.** "Five hobby servos" and
  "an Arduino" is as specific as the repository gets.
- **No pin assignment.** The reference sketch uses pins 3, 5, 6, 9 and 10 for
  thumb, index, middle, ring and pinky. Those are placeholders chosen to be
  PWM-capable on an Uno-class board; they have to match the real wiring.
- **No measured accuracy.** The README calls the tracking "approximate"; there
  is no test on real hardware that says how close the arm follows the hand.

The three things that would make this documentation complete, in order of
usefulness: a photograph of the wiring, a schematic or a pin table, and the
sketch that is actually on the board.

## If you are wiring it from scratch

1. Servo signal wires to the five pins in the sketch.
2. Servo power (red) to the external 5-6 V supply, not to the board.
3. Servo ground (brown or black) and the supply's ground to the board's ground.
4. Board to the computer over USB, which is also how the script reaches it.
5. Run `python roput.py --list-ports` to see the port the board appears on.

Keep the servos' mechanical range in mind: set `servos.safe_range` to the range
your arm can physically reach, not to 0..180, unless the arm really can.
