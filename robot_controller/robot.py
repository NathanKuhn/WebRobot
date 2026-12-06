"""Robot hardware interface.

`Robot` is the abstract interface the web server talks to. `MockRobot` is a
stand-in that only logs commands, so the project runs on any machine. When
you're ready for real hardware, subclass `Robot` (e.g. `PiRobot` using gpiozero)
and implement `drive()` and `stop()`; the convenience methods come for free.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

log = logging.getLogger(__name__)


def _clamp(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


class Robot(ABC):
    """Abstract robot with differential-style movement.

    All speeds are normalized to the range [-1.0, 1.0].
    """

    @abstractmethod
    def drive(self, linear: float, angular: float) -> None:
        """Move the robot.

        Args:
            linear: forward (+) / backward (-) speed.
            angular: turn right (+) / left (-) rate.
        """

    @abstractmethod
    def stop(self) -> None:
        """Immediately stop all motion."""

    def close(self) -> None:
        """Release hardware resources. Override if needed."""
        self.stop()

    # --- Convenience commands -------------------------------------------
    def forward(self, speed: float = 1.0) -> None:
        self.drive(abs(speed), 0.0)

    def backward(self, speed: float = 1.0) -> None:
        self.drive(-abs(speed), 0.0)

    def turn_left(self, speed: float = 1.0) -> None:
        self.drive(0.0, -abs(speed))

    def turn_right(self, speed: float = 1.0) -> None:
        self.drive(0.0, abs(speed))


class MockRobot(Robot):
    """Placeholder robot that logs commands instead of moving motors."""

    def __init__(self) -> None:
        self.linear = 0.0
        self.angular = 0.0

    def drive(self, linear: float, angular: float) -> None:
        linear, angular = _clamp(linear), _clamp(angular)
        if (linear, angular) != (self.linear, self.angular):
            log.info("drive linear=%+.2f angular=%+.2f", linear, angular)
        self.linear, self.angular = linear, angular

    def stop(self) -> None:
        if (self.linear, self.angular) != (0.0, 0.0):
            log.info("stop")
        self.linear = self.angular = 0.0
