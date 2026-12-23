# Wiring

**The pin numbers below are example values, not a record of the arm in the
demo.** They are the ones in the sketch (`arduino/roput_arm/roput_arm.ino`),
chosen because they are PWM-capable on an Uno-class board. The
[demo](../README.md#demo) shows the real build, including the breadboard the
servos are wired to, but no photo in this repository resolves which pin goes to
which servo, so the table stays an example: put your own pins in the sketch and
in this table if your wiring is different.

## The pin table

| what | from | to (example) | notes |
| --- | --- | --- | --- |
| thumb servo signal | board | **D3** | orange or yellow wire |
| index servo signal | board | **D5** | |
| middle servo signal | board | **D6** | |
| ring servo signal | board | **D9** | |
| pinky servo signal | board | **D10** | |
| servo power | external supply `+` | all five servos' red wires | **not** the board's 5 V pin |
| ground | external supply `-` | all five servos' brown/black wires **and** the board's `GND` | the shared ground is what makes the PWM signal readable |
| computer | USB | board's USB socket | this is also the serial port the script opens |

Two rules that matter more than the pin choice:

1. **The servos get their power from the supply, not from the board.** Five
   servos moving together draw more current than a USB port can give, and the
   board will brown out mid-move if they share its 5 V pin.
2. **The grounds are joined.** The supply's negative terminal, the servos'
   ground wires and the board's `GND` have to be the same node, or the PWM signal
   has no reference and the servos twitch or ignore commands.

## The diagram

```mermaid
graph LR
    PC["Computer<br/>roput.py<br/>serial port"]
    UNO["Arduino Uno-class board<br/>USB serial, 5 PWM pins"]
    PSU["Servo supply<br/>example: 5 V 2 A<br/>separate from the board"]
    S1["Thumb servo<br/>signal on D3"]
    S2["Index servo<br/>signal on D5"]
    S3["Middle servo<br/>signal on D6"]
    S4["Ring servo<br/>signal on D9"]
    S5["Pinky servo<br/>signal on D10"]

    PC -->|"USB cable"| UNO
    UNO -->|"D3 (example)"| S1
    UNO -->|"D5 (example)"| S2
    UNO -->|"D6 (example)"| S3
    UNO -->|"D9 (example)"| S4
    UNO -->|"D10 (example)"| S5
    PSU -->|"+ 5-6 V"| S1
    PSU -->|"+ 5-6 V"| S2
    PSU -->|"+ 5-6 V"| S3
    PSU -->|"+ 5-6 V"| S4
    PSU -->|"+ 5-6 V"| S5
    PSU -->|"ground"| UNO
```

Read it as three separate circuits that meet at one point:

- **signal**: board PWM pin to each servo's signal wire, one per finger;
- **power**: the supply's positive terminal to each servo's red wire;
- **ground**: everything joined - supply negative, servo grounds, board `GND`.

## What to check before you power it up

- [ ] Each servo's signal wire is on the pin named in `PINS` in the sketch, in
      the order thumb, index, middle, ring, pinky.
- [ ] No servo's red wire is connected to the board's 5 V pin.
- [ ] The supply's negative terminal is connected to the board's `GND`.
- [ ] `SAFE_MIN` and `SAFE_MAX` in the sketch are inside the range your servos
      can reach without pressing against their own stops, and
      `servos.safe_range` in `roput.config.json` matches them.
- [ ] The board is on the end of a **data** USB cable, not a charge-only one.
