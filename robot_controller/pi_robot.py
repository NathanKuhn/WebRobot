"""Raspberry Pi robot using gpiozero to drive two DC motors via an H-bridge
(e.g. L298N, DRV8833, TB6612FNG).

gpiozero is imported lazily inside `PiRobot.__init__`, so this module can be
imported (and the rest of the project run) on machines without it.
"""

from __future__ import annotations

import logging

from .config import MotorConfig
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


def motor_output(speed: float, trim: float = 1.0, min_speed: float = 0.0) -> float:
    """Turn a requested speed in [-1, 1] into the value sent to the motor.

    - trim scales the speed (e.g. 0.95 makes this wheel 5% slower).
    - min_speed: any non-zero speed is mapped into [min_speed, 1] so small
      inputs still turn the wheel instead of stalling. Zero stays zero.
    """
    speed = _clamp(speed) * trim
    if speed == 0.0:
        return 0.0
    magnitude = min_speed + (1.0 - min_speed) * abs(speed)
    return magnitude if speed > 0 else -magnitude


class PiRobot(Robot):
    def __init__(
        self,
        left: MotorConfig,
        right: MotorConfig,
        min_speed: float = 0.0,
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
        self.left_trim = left.trim
        self.right_trim = right.trim
        self.min_speed = min_speed
        log.info("PiRobot ready: left=%s right=%s min_speed=%s", left, right, min_speed)

    def drive(self, linear: float, angular: float) -> None:
        left, right = mix(linear, angular)
        self.left_motor.value = motor_output(left, self.left_trim, self.min_speed)
        self.right_motor.value = motor_output(right, self.right_trim, self.min_speed)

    def stop(self) -> None:
        self.left_motor.stop()
        self.right_motor.stop()

    def close(self) -> None:
        self.stop()
        self.left_motor.close()
        self.right_motor.close()
