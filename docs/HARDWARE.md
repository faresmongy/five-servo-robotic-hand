# The hardware: what the build needs, what it cost, and what is not recorded

## What the project needs

The [demo](../README.md#demo) and the photo below are the real arm. What this
page still cannot tell you is which servo model, which battery and which board
model it uses, or which pin each servo is on: those were never written down, so
the sketch's pins and safe range stay example values. Everything below is what
the code implies a build needs, and what to check against your own.

![The build: the printed hand on the table, the breadboard with the servo wiring, and the laptop running the script](demo/build-still.png)

The same build as the demo, in one frame: the printed hand on the lace
tablecloth, the breadboard carrying the servo wiring, and the laptop running the
script with the landmark window and the console output. The face in the camera
window is blurred on purpose.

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

## What the servos have to do

The repository names no servo, but it does say what the servos must be able to
do, because that is what the code assumes:

- **five of them**, one per finger, driven by the board's servo library on a PWM
  pin each;
- **positional, roughly 0-180 degrees**, since that is the range the angles are
  clamped into;
- **a supply of their own**, 4.8-6 V is the usual range for this class of servo.

For scale, a common hobby choice in this class is the **SG90 micro servo** (9 g,
4.8-6 V, about 1.8 kg·cm of stall torque at 4.8 V, plastic gears, roughly 180
degrees: [spec sheet, PCBoard.ca](https://www.pcboard.ca/sg90-servo)). It is an
example of the class, not a statement about the servos on the arm.

## What it costs (an estimate, from two shops)

Prices below are what the shops listed on **23 December 2026**, in the shop's own
currency. They change, they do not include shipping or tax, and local prices
where you are will differ. Nothing here is a quote.

| part | example part | quantity | unit price | source |
| --- | --- | --- | --- | --- |
| servos | SG90 mini servo | 5 | €3.25 | [tinytronics.nl, SG90 Mini Servo](https://www.tinytronics.nl/en/mechanics-and-actuators/motors/servomotors/sg90-mini-servo) |
| board | Uno R3 compatible, CH340, USB-B | 1 | €8.50 | [tinytronics.nl, Uno R3 - Compatible](https://www.tinytronics.nl/en/development-boards/microcontroller-boards/arduino-compatible/uno-r3-compatible-usb-b) |
| servo supply | 5 V 2 A switching supply, DC jack | 1 | US$7.95 | [adafruit.com, 5V 2A power supply](https://www.adafruit.com/product/276) |
| jumper wires, headers | not priced here | - | - | - |

That comes to **€24.75** for the five servos and the board (5 × €3.25 + €8.50),
plus **US$7.95** for the supply from a different shop, so there is no single
total in one currency. Wires and a way to mount the servos are extra and not
priced here, because no source was checked for them.

The board is the part worth being flexible about: any Arduino-compatible board
with five PWM pins and a USB serial connection will run the sketch, and a
compatible Uno is cheaper than an official one (the listing above is the
compatible one).

## What is missing from this repository

This is worth saying plainly, because the honest state of a hardware project is
part of its documentation:

- **No circuit diagram or schematic.** There is no wiring drawing in the repo.
- **No copy of the sketch that runs on the arm.** The repository had no `.ino`
  file at all; `arduino/roput_arm/roput_arm.ino` is a reference implementation of
  the protocol in [PROTOCOL.md](PROTOCOL.md), not a copy of the sketch that is
  flashed on the arm in the demo.
- **No servo model, no torque rating, no board model.** "Five hobby servos" and
  "an Arduino" is as specific as the repository gets; the photo shows the build
  but not the part numbers.
- **No pin assignment written down.** The reference sketch uses pins 3, 5, 6, 9
  and 10 for thumb, index, middle, ring and pinky, and the demo shows the servos
  wired to a breadboard, but neither tells you which pin goes to which servo.
  Those are placeholders chosen to be PWM-capable on an Uno-class board; they
  have to match the real wiring.
- **No measured accuracy.** The README calls the tracking "approximate"; there
  is no test on real hardware that says how close the arm follows the hand.

The three things that would make this documentation complete, in order of
usefulness: a schematic or a pin table, the sketch that is actually on the board,
and the part numbers of the servos and the board.

## If you are wiring it from scratch

1. Servo signal wires to the five pins in the sketch.
2. Servo power (red) to the external 5-6 V supply, not to the board.
3. Servo ground (brown or black) and the supply's ground to the board's ground.
4. Board to the computer over USB, which is also how the script reaches it.
5. Run `python roput.py --list-ports` to see the port the board appears on.

Keep the servos' mechanical range in mind: set `servos.safe_range` to the range
your arm can physically reach, not to 0..180, unless the arm really can.
