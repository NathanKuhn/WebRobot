"""Raspberry Pi robot using gpiozero to drive two DC motors via an H-bridge
(e.g. L298N, DRV8833, TB6612FNG).

gpiozero is imported lazily inside `PiRobot.__init__`, so this module can be
imported (and the rest of the project run) on machines without it.
"""

from __future__ import annotations

import logging

from .config import MotorPins
from .robot import Robot, _clamp

log = logging.getLogger(__name__)


def mix(linear: float, angular: float) -> tuple[float, float]:
    """Convert (linear, angular) into (left, right) motor speeds in [-1, 1].

    Positive angular turns right (left wheel faster). If either side would
    exceed 1, both are scaled down together so the turn ratio is preserved.
    """
    linear, angular = _clamp(linear), _clamp(angular)
    left, right = linear + angular, linear - angular
    biggest = max(abs(left), abs(right), 1.0)
    return left / biggest, right / biggest


class PiRobot(Robot):
    def __init__(
        self,
        left: MotorPins,
        right: MotorPins,
    ) -> None:
        try:
            from gpiozero import Motor
        except ImportError as exc:
            raise RuntimeError(
                "gpiozero is not installed. On the Pi run: "
                "sudo apt install python3-gpiozero python3-lgpio, then recreate the venv with "
                "python3 -m venv --system-site-packages .venv (see README)"
            ) from exc

        self.left_motor = Motor(left.forward, left.backward, enable=left.enable)
        self.right_motor = Motor(right.forward, right.backward, enable=right.enable)
        log.info("PiRobot ready: left=%s right=%s", left, right)

    def drive(self, linear: float, angular: float) -> None:
        left, right = mix(linear, angular)
        self.left_motor.value = left
        self.right_motor.value = right

    def stop(self) -> None:
        self.left_motor.stop()
        self.right_motor.stop()

    def close(self) -> None:
        self.stop()
        self.left_motor.close()
        self.right_motor.close()
