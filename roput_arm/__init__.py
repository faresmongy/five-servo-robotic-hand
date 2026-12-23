"""Support modules for the hand-tracking robotic arm.

The script ``roput.py`` stays the entry point; the work is split up here:

- ``config``   settings loaded from ``roput.config.json``
- ``ports``    finding the serial port the Arduino is on

Later modules (``vision``, ``mapping``, ``serial_link``, ``protocol``,
``calibration``) follow the same rule: each one owns one job.
"""

__all__ = ["config", "ports"]
