# The serial protocol between Python and the Arduino

One frame of hand data is one line of ASCII text, sent from the computer to the
board at **115200 baud**, 8 data bits, no parity, 1 stop bit (the Arduino
default).

```
90,90,90,90,90\n
```

Five whole numbers from 0 to 180, comma separated, newline at the end, in this
order:

| position | finger |
| --- | --- |
| 1 | thumb |
| 2 | index |
| 3 | middle |
| 4 | ring |
| 5 | pinky |

`0` and `180` are the ends of the servo's travel; the angle is the commanded
position, not a measurement, because these are hobby servos with no feedback.

## What the board does with a line

The sketch reads up to the newline (`Serial.readStringUntil('\n')`), splits the
line on commas, checks that it has five whole numbers inside the safe range,
and writes them to the five servos. A line that fails any of those checks is
**ignored**: the arm stays where it was. That means a line cut in half by a
board reset, or a stray character from a noisy cable, cannot move the arm to a
random position.

## What the board sends back

Nothing. The protocol is one-way, which keeps the sketch small and the loop
fast. `SerialLink.read_line()` exists for a sketch that does answer (an `OK`
after each command, or a status line), and gives up after
`serial.read_timeout` seconds instead of blocking.

## What the computer guarantees before it writes

Validation happens on the Python side first (`roput_arm/protocol.py`):

- every value must be a real number; text, `None`, `NaN` and infinity are
  rejected
- every value must be a whole number inside `servos.safe_range` from the
  config file (the default is `[10, 170]`, an example with a margin at each end;
  set it for the servos you use)
- exactly five values, one per finger, no extras

A rejected value raises `ProtocolError` and **nothing is written**, so a bug in
the mapping cannot drive a servo into its stop.

## Timing

| setting | default | what it does |
| --- | --- | --- |
| `serial.baudrate` | 115200 | must match `Serial.begin()` in the sketch |
| `serial.read_timeout` | 1.0 s | longest a read waits for a line |
| `serial.write_timeout` | 0.5 s | longest a write may block before the link counts as dead |
| `serial.settle_seconds` | 2.0 s | wait after opening the port, because opening it resets the board |
| `serial.reconnect_attempts` | 3 | reopen attempts after a dropped connection |
| `serial.reconnect_delay` | 1.0 s | wait between those attempts |

The script sends one line per camera frame, so roughly 15-30 lines a second
depending on the camera. The board does not need every line: it uses the last
one it accepted.

## Dropped connection

A failed write (a pulled USB cable, a board that resets) closes the port, tries
to reopen it `serial.reconnect_attempts` times, and writes the line once more on
the fresh connection. If that fails the script stops with the port name and the
reason rather than looping on a port that is gone. A write that hits
`serial.write_timeout` is not retried, because a board that is not reading its
serial line needs the sketch or the baud rate fixed, not a reconnect.
