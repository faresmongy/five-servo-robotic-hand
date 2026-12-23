"""Support modules for the hand-tracking robotic arm.

``roput.py`` is the entry point; the work is split up here so each side can be
changed and tested on its own:

- ``config``       settings loaded from ``roput.config.json``
- ``ports``        finding the serial port the Arduino is on
- ``vision``       camera and hand tracking; knows nothing about servos
- ``mapping``      landmarks to servo angles; pure geometry, no camera, no port
- ``serial_link``  the serial port; knows nothing about the camera
"""

__all__ = ["config", "ports", "vision", "mapping", "serial_link"]
