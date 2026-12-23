# From hand landmarks to servo angles

This is the part of the script that turns what the camera sees into the five
numbers that go to the board. It is deliberately the simplest thing that works,
and the limits below are the price of that.

## 1. Landmarks

MediaPipe returns 21 landmarks per hand, numbered like this:

```
        8   12  16  20        fingertips
        |   |   |   |
    4   |   |   |   |
    |   7   11  15  19
    3   6   10  14  18
    2   5   9   13  17      knuckles
      \  |   |   |  /
          0  wrist
```

The script uses ten of them: the tip and the base of each finger.

| finger | tip | base |
| --- | --- | --- |
| thumb | 4 | 2 |
| index | 8 | 5 |
| middle | 12 | 9 |
| ring | 16 | 13 |
| pinky | 20 | 17 |

Landmarks arrive in normalised coordinates (0..1 across the image) and are
turned into pixels, because the angle comes from a distance in pixels.

## 2. Distance to angle

For each finger the script measures the straight-line distance between the tip
and the base, in pixels:

```
dist = hypot(tip.x - base.x, tip.y - base.y)
```

A closed finger brings the tip close to the base, an open finger pushes it far
away. The angle is inverted so that closed means a large angle:

```
angle = clamp(180 - dist * scale, 0, 180)
```

`scale` is degrees per pixel, per finger, and it is in the config file under
`servos.scale`. The default gives the thumb a larger scale (3.5) than the other
fingers (2.5), because the thumb covers a shorter distance and would otherwise
never reach the end of the servo travel.

This is why the mapping is approximate: the distance between two landmarks is
not the joint angle, and the same hand at a different distance from the camera
gives a different distance in pixels.

## 3. Calibration, when you want it better

`python roput.py --calibrate` measures the two ends of each finger's travel on
your own camera:

1. hold the hand closed for three seconds,
2. open it wide for three seconds.

For each finger it keeps the distance at the 10th percentile of the closed
frames and the 90th percentile of the open frames, so one stray frame at the
start or end of a step does not set the range. The angle then comes from where
the distance sits between those two ends:

```
fraction = (dist - closed) / (open - closed)      clamped to 0..1
angle    = 180 - fraction * 180
```

Calibration removes most of the dependence on the camera and on how far the
hand is from it. It is written to `servos.calibration` in the config file, and
from then on it is used instead of `servos.scale`.

The calibration refuses a finger that moved less than 10 px between the two
steps, and says which finger, because a range that narrow would make that
finger jump between 0 and 180.

## 4. Filtering

MediaPipe jitters a few pixels between frames, and the mapping turns a couple of
pixels into several degrees. Two filters run before anything is sent:

- an exponential moving average: `new = previous + factor * (target - previous)`,
  with `smoothing.factor` = 0.4 by default, so one noisy frame moves the arm
  less than half of the way;
- a deadband: a change smaller than `smoothing.deadband` (1 degree by default)
  is ignored completely, so a still hand sends no new command.

On a synthetic signal with ±4 degrees of noise, the spread of the value went
from 7.3 degrees to 3.4.

## 5. Safe range

The result is clamped to `servos.safe_range` (default `[10, 170]`) and rounded
to whole degrees. That range is what the servo can reach without pressing
against its own stop; keeping a margin at each end is what stops a hand at the
edge of the camera frame from grinding a servo. The value is checked again
before it is written to the port, and anything outside the range stops the
script instead of going to the board.

## What this mapping cannot do

- It does not know the real joint angle, only the distance between two points.
- It cannot tell the hand's distance from the camera, so without calibration a
  hand closer to the lens reads as a different angle.
- It reads one hand. A second hand in frame is ignored.
- It has no feedback: the servo is commanded, not measured, so a servo that
  stalls or is pushed by hand is not noticed.
