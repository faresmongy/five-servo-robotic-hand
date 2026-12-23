// roput_arm: reference sketch for the protocol in docs/PROTOCOL.md.
//
// Reads one line per frame from the serial port:
//
//     90,90,90,90,90\n
//
// five whole numbers from 0 to 180, in the order thumb, index, middle, ring,
// pinky, and writes them to five servos. A line that does not parse is ignored,
// so the arm stays where it is instead of jumping.
//
// EXAMPLE VALUES - CHANGE THESE TO MATCH YOUR OWN HARDWARE.
//
// This is a reference implementation written to match this repository's
// protocol. The pins, the angle limits and the start angle below are example
// values chosen so the sketch is complete and compiles; they are not a record
// of any particular arm. The repository names no servo model, no battery and no
// board model, and it does not contain the sketch that runs on the physical arm.
//
// Before flashing, check each of these against your own build:
//   PINS         which pin each servo signal wire is on
//   SAFE_MIN /   the range the servos you are using can reach without pressing
//   SAFE_MAX     against their own stops (keep in step with servos.safe_range
//                in roput.config.json)
//   power        the servos need their own supply and a common ground; what
//                that supply is depends on the servos, and is not specified here

#include <Servo.h>
#include <string.h>

// EXAMPLE VALUES. Servo signal pins, in the order thumb, index, middle, ring,
// pinky. These are PWM-capable pins on an Uno-class board, chosen so the sketch
// is complete; put your own wiring here.
const uint8_t PINS[5] = {3, 5, 6, 9, 10};

// EXAMPLE VALUES. The range the servos may be driven to, chosen with a margin at
// each end. Set it for the servos you actually use, and keep it in step with
// servos.safe_range in roput.config.json: the board refuses anything outside
// this range even if the Python side lets it through.
const int SAFE_MIN = 10;
const int SAFE_MAX = 170;

// EXAMPLE VALUE. Where the servos sit before the first command arrives.
const int START_ANGLE = 90;

Servo servos[5];
int angles[5] = {START_ANGLE, START_ANGLE, START_ANGLE, START_ANGLE, START_ANGLE};

bool parseLine(const String &line, int out[5]) {
  int start = 0;
  for (uint8_t i = 0; i < 5; i++) {
    int comma = line.indexOf(',', start);
    if (i < 4 && comma < 0) {
      return false;
    }
    String part = (i == 4) ? line.substring(start) : line.substring(start, comma);
    part.trim();
    if (part.length() == 0) {
      return false;
    }
    for (unsigned int c = 0; c < part.length(); c++) {
      if (!isDigit(part[c])) {
        return false;
      }
    }
    long value = part.toInt();
    if (value < SAFE_MIN || value > SAFE_MAX) {
      return false;
    }
    out[i] = (int)value;
    start = comma + 1;
  }
  return line.indexOf(',', start) < 0;
}

void setup() {
  Serial.begin(115200);
  for (uint8_t i = 0; i < 5; i++) {
    servos[i].attach(PINS[i]);
    servos[i].write(angles[i]);
  }
}

void loop() {
  if (!Serial.available()) {
    return;
  }
  String line = Serial.readStringUntil('\n');
  int parsed[5];
  if (parseLine(line, parsed)) {
    memcpy(angles, parsed, sizeof(angles));
    for (uint8_t i = 0; i < 5; i++) {
      servos[i].write(angles[i]);
    }
  }
}
