"""Camera and hand tracking.

This module answers one question: where is the hand in the current frame? It
knows nothing about servos, angles or serial ports, so the camera side can be
swapped or tested without an Arduino.

MediaPipe returns the 21 landmarks in normalised image coordinates (0..1); they
are converted to pixels here, because the angle mapping compares distances in
pixels.
"""

from __future__ import annotations

from dataclasses import dataclass


class VisionUnavailable(RuntimeError):
    """The camera or the hand-tracking library is not available."""


@dataclass(frozen=True)
class HandFrame:
    """One camera frame and the landmarks found in it.

    ``points`` is ``None`` when no hand was detected, so the caller can keep
    the arm where it is instead of jumping to a default position.
    """

    image: object
    points: tuple[tuple[int, int], ...] | None


class HandTracker:
    """A webcam plus MediaPipe's hand landmarker.

    ``frame_source`` can be any object with ``read()`` (returning ``(ok, image)``)
    and ``release()``, which is how the tracker is tested without a camera, and
    ``show_window=False`` runs without opening a window, for a machine with no
    display.
    """

    def __init__(
        self,
        camera_index: int = 0,
        min_detection_confidence: float = 0.7,
        frame_source=None,
        window_name: str = "Hand Control",
        show_window: bool = True,
    ) -> None:
        self._camera_index = camera_index
        self._min_detection_confidence = min_detection_confidence
        self._frame_source = frame_source
        self._window_name = window_name
        self._show_window = show_window
        self._cv2 = None
        self._mp = None
        self._hands = None
        self._open = False

    def open(self) -> None:
        try:
            import cv2
            import mediapipe as mp
        except ImportError as exc:
            raise VisionUnavailable(
                f"missing library {exc.name!r}: install the dependencies with "
                "'pip install -r requirements.txt'"
            ) from exc

        self._cv2 = cv2
        self._mp = mp
        self._hands = mp.solutions.hands.Hands(
            max_num_hands=1, min_detection_confidence=self._min_detection_confidence
        )

        if self._frame_source is None:
            self._frame_source = cv2.VideoCapture(self._camera_index)
            if not self._frame_source.isOpened():
                raise VisionUnavailable(
                    f"camera {self._camera_index} did not open: check that no other program is "
                    "using it, and set camera.index in the config file if you have more than one"
                )
        self._open = True

    def read(self) -> HandFrame | None:
        """Grab a frame, find the hand, draw it, and return it.

        Returns ``None`` when the camera stops sending frames or the user
        presses q in the window.
        """
        if not self._open:
            raise VisionUnavailable("open() the tracker before reading frames")

        cv2 = self._cv2
        ok, image = self._frame_source.read()
        if not ok or image is None:
            return None

        result = self._hands.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        points = None
        if result.multi_hand_landmarks:
            hand = result.multi_hand_landmarks[0]
            height, width = image.shape[:2]
            points = tuple((int(p.x * width), int(p.y * height)) for p in hand.landmark)
            self._mp.solutions.drawing_utils.draw_landmarks(
                image, hand, self._mp.solutions.hands.HAND_CONNECTIONS
            )

        if self._show_window:
            cv2.imshow(self._window_name, image)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                return None
        return HandFrame(image=image, points=points)

    def close(self) -> None:
        if self._hands is not None:
            self._hands.close()
            self._hands = None
        if self._frame_source is not None and hasattr(self._frame_source, "release"):
            self._frame_source.release()
            self._frame_source = None
        if self._cv2 is not None and self._show_window:
            self._cv2.destroyAllWindows()
        self._open = False

    def __enter__(self) -> HandTracker:
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
