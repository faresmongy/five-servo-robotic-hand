# From the camera to servo angles

This page follows one camera frame all the way to the five numbers that go to
the board: what MediaPipe is, what the 21 landmarks are, which ten of them the
script uses, and how a distance becomes an angle.

## 1. What MediaPipe does

[MediaPipe](https://github.com/google-ai-edge/mediapipe) is Google's library of
on-device machine-learning pipelines. Its **hands** solution takes a normal
camera image and returns the position of a hand in it, with no training and no
model files to download on our side.

Inside, it runs two models:

1. a **palm detector** on the whole image, which finds a bounding box around a
   hand (this is what makes it work without knowing where the hand is);
2. a **landmark model** on that crop, which regresses **21 landmarks** of the
   hand - the wrist, the joints of each finger, and the fingertips - as
   `(x, y, z)`.

The script uses the `solutions` API, which wraps both models:

```python
hands = mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
result = hands.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
```

- `max_num_hands=1`: a second hand in frame is ignored.
- `min_detection_confidence=0.7`: how sure the palm detector has to be before it
  reports a hand.
- `x` and `y` come back normalised to `0..1` across the image, so they are
  multiplied by the frame's width and height to get pixels. `z` is depth
  relative to the wrist, and the script does not use it.

This API was removed in mediapipe 0.10.30 and in 1.x, which is why
`requirements.txt` pins `mediapipe<0.10.30`.

## 2. The 21 landmarks

MediaPipe numbers the landmarks like this, and the numbers are what the code
refers to:

```
        8    12    16    20        fingertips
        |     |     |     |
        7    11    15    19        DIP joints
        |     |     |     |
    4   |     |     |     |
    |   6    10    14    18        PIP joints
    3   |     |     |     |
    |   5     9    13    17        knuckles (MCP)
    2    \    |     |    /
     \    \   |     |   /
      1    \  |     |  /
        \    \|_____|/
         0  wrist
```

| index | MediaPipe name | what it is |
| --- | --- | --- |
| 0 | `WRIST` | the wrist |
| 1-4 | `THUMB_CMC`, `THUMB_MCP`, `THUMB_IP`, `THUMB_TIP` | thumb, base to tip |
| 5-8 | `INDEX_FINGER_MCP`, `_PIP`, `_DIP`, `_TIP` | index finger, base to tip |
| 9-12 | `MIDDLE_FINGER_MCP`, `_PIP`, `_DIP`, `_TIP` | middle finger |
| 13-16 | `RING_FINGER_MCP`, `_PIP`, `_DIP`, `_TIP` | ring finger |
| 17-20 | `PINKY_MCP`, `_PIP`, `_DIP`, `_TIP` | pinky |

`MCP` is the knuckle, `PIP` and `DIP` the two joints in the finger, `TIP` the
end.

## 3. The ten landmarks the script uses

One tip and one base per finger. The base is the knuckle the tip curls toward:

| finger | tip | base | why that base |
| --- | --- | --- | --- |
| thumb | 4 | 2 | the thumb has no PIP/DIP in the same line; 2 is its knuckle |
| index | 8 | 5 | `INDEX_FINGER_MCP` |
| middle | 12 | 9 | `MIDDLE_FINGER_MCP` |
| ring | 16 | 13 | `RING_FINGER_MCP` |
| pinky | 20 | 17 | `PINKY_MCP` |

## 4. Distance to angle

For each finger, the straight-line distance in pixels between tip and base:

```
dist = hypot(tip.x - base.x, tip.y - base.y)
```

A closed finger brings the tip close to the base (short distance), an open finger
pushes it far away (long distance). The angle is inverted so that closed means a
large angle:

```
angle = clamp(180 - dist * scale, 0, 180)
```

`scale` is degrees per pixel, per finger, from `servos.scale` in the config file.
The default gives the thumb a larger scale (3.5) than the other fingers (2.5),
because the thumb covers a shorter distance and would otherwise never reach the
end of the servo travel.

**Worked example.** A thumb tip at `(100, 100)` and its base at `(100, 120)` is
20 px apart. With `scale = 3.5`: `180 - 20 × 3.5 = 110`. An index tip 80 px from
its base with `scale = 2.5` gives `180 - 200 = -20`, which the clamp turns into
`0`.

## 5. The whole pipeline, in order

1. `HandTracker.read()` grabs a frame from the camera (`camera.index`).
2. The frame is converted BGR to RGB and handed to MediaPipe.
3. If a hand is found, the 21 landmarks are converted from `0..1` to pixels.
   If not, the loop skips this frame and the arm holds its last position.
4. `mapping.distances()` measures the five tip-to-base distances.
5. `mapping.angles_from_distances()` (or `calibration.angles_from_calibration()`
   when the arm has been calibrated) turns each distance into an angle.
6. `AngleSmoother.update()` smooths it: a moving average plus a deadband, so a
   still hand stops sending new commands.
7. `mapping.clamp_angles()` clamps into `servos.safe_range` and rounds to whole
   degrees.
8. `protocol.encode_angles()` checks the five values again and formats the line.
9. `SerialLink.send_angles()` writes it to the board.

## 6. Calibration, when you want it better

`python roput.py --calibrate` measures the two ends of each finger's travel on
your own camera: hold the hand closed for three seconds, then open wide for
three seconds. For each finger it keeps the distance at the 10th percentile of
the closed frames and the 90th percentile of the open frames, so one stray frame
does not set the range. The angle then comes from where the distance sits
between those two ends:

```
fraction = (dist - closed) / (open - closed)      clamped to 0..1
angle    = 180 - fraction * 180
```

It is written to `servos.calibration` and used instead of `servos.scale` from
then on. A finger that moved less than 10 px between the two steps is refused,
by name, because a range that narrow would make it jump between 0 and 180.

## 7. Filtering

- **Moving average:** `new = previous + factor × (target - previous)`, with
  `smoothing.factor` = 0.4, so one noisy frame moves the arm less than half of
  the way.
- **Deadband:** a change smaller than `smoothing.deadband` (1 degree) is ignored
  completely, so a still hand sends no new command at all.

On a synthetic signal with ±4 degrees of noise, the spread of the value went
from 7.3 degrees to 3.4.

## 8. What this mapping cannot do

- It does not know the real joint angle, only the distance between two points.
- It cannot tell the hand's distance from the camera, so without calibration a
  hand closer to the lens reads as a different angle.
- It reads one hand. A second hand in frame is ignored.
- It has no feedback: the servo is commanded, not measured, so a servo that
  stalls or is pushed by hand is not noticed.
