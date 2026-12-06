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
                "gpiozero is not installed. On the Pi, create the venv with "
                "--system-site-packages or run: pip install -e \".[pi]\""
            ) from exc

        self.left_motor = Motor(left.forward, left.backward, enable=left.enable)
        self.right_motor = Motor(right.forward, right.backward, enable=right.enable)
        # Flip a side if it's wired backwards rather than rewiring.
        self.invert_left = left.invert
        self.invert_right = right.invert
        log.info("PiRobot ready: left=%s right=%s", left, right)

    @staticmethod
    def _set(motor, speed: float) -> None:
        motor.value = speed  # gpiozero Motor accepts -1..1 directly

    def drive(self, linear: float, angular: float) -> None:
        left, right = mix(linear, angular)
        self._set(self.left_motor, -left if self.invert_left else left)
        self._set(self.right_motor, -right if self.invert_right else right)

    def stop(self) -> None:
        self.left_motor.stop()
        self.right_motor.stop()

    def close(self) -> None:
        self.stop()
        self.left_motor.close()
        self.right_motor.close()
