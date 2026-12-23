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

## The two directions

The protocol is one-way by design: the computer sends commands, the board sends
nothing. Both directions are documented here, because a sketch that answers is
easy to add and the Python side already supports it.

```mermaid
sequenceDiagram
    participant P as roput.py
    participant L as SerialLink
    participant A as Arduino
    participant S as Servos

    P->>L: open()
    L->>A: open the port at 115200
    A->>A: the board resets, boots, runs Serial.begin(115200)
    L->>L: wait serial.settle_seconds (2s) for the boot
    loop every camera frame with a hand in it
        P->>P: landmarks to angles, filter, clamp
        P->>L: send_angles(safe angles)
        L->>L: encode_angles() validates; nothing is sent if it fails
        L->>A: "90,90,90,90,90\n"
        A->>A: readStringUntil('\n'), split, check five whole numbers in range
        alt the line is valid
            A->>S: write the five angles
        else the line is malformed or out of range
            A->>A: ignore it, the arm holds its position
        end
    end
    opt only if the sketch replies (the reference sketch does not)
        A-->>L: "OK" or an angles line
        L-->>P: read_line(timeout) returns it, or raises after read_timeout
    end
    P->>L: close() on quit
    L->>A: close the port
```

### Computer to board

| what | detail |
| --- | --- |
| when | once per camera frame that has a hand in it, about 15-30 times a second |
| what | one ASCII line, `thumb,index,middle,ring,pinky` and a newline |
| values | whole numbers, `servos.safe_range` (default 10..170) |
| on a bad value | `ProtocolError`, nothing is written, the script stops with the message |
| on a write failure | the port is closed, reopened up to `serial.reconnect_attempts` times, and the line is written once more |

### Board to computer

| what | detail |
| --- | --- |
| the reference sketch | sends nothing at all |
| if your sketch replies | `SerialLink.read_line(timeout=None)` reads one line, waiting `serial.read_timeout` (1s) by default |
| a reply that never comes | `LinkError` saying no reply arrived, so a loop cannot block for ever |
| reply format | free text; `protocol.parse_line()` reads a line in the same five-number format if the sketch echoes the angles |
| a reply that is an angles line | `parse_line` returns `{"thumb": .., "index": .., ...}`, validated against the same rules |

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
