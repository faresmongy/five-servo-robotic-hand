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
// This is a reference implementation written to match this repository's
// protocol. It is NOT the sketch that runs on the physical arm: the repository
// has no record of that sketch, so the pins, the angle limits and the servo
// order below are a starting point to check against your own wiring.

#include <Servo.h>
#include <string.h>

// Servo signal pins. Change these to the pins your servos are on.
const uint8_t PINS[5] = {3, 5, 6, 9, 10};

// Keep in step with servos.safe_range in roput.config.json. The board refuses
// anything outside this range even if the Python side lets it through.
const int SAFE_MIN = 10;
const int SAFE_MAX = 170;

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
