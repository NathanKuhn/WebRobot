import importlib.util
import sys
import types

import pytest

from robot_controller import pi_robot
from robot_controller.config import MotorPins
from robot_controller.pi_robot import PiRobot, mix


def test_module_imports_without_gpiozero():
    # Importing pi_robot must not require gpiozero.
    assert pi_robot.PiRobot is not None


def test_mix():
    assert mix(1, 0) == (1, 1)
    assert mix(0, 1) == (1, -1)          # spin right
    assert mix(-1, 0) == (-1, -1)
    assert mix(1, 1) == (1, 0)           # scaled, ratio preserved
    assert mix(0.5, 0.25) == (0.75, 0.25)


@pytest.mark.skipif(importlib.util.find_spec("gpiozero") is not None, reason="gpiozero installed")
def test_helpful_error_without_gpiozero():
    with pytest.raises(RuntimeError, match="gpiozero"):
        PiRobot(MotorPins(1, 2), MotorPins(3, 4))


class FakeMotor:
    def __init__(self, forward, backward, enable=None):
        self.pins = (forward, backward, enable)
        self.value = 0.0
        self.closed = False

    def stop(self):
        self.value = 0.0

    def close(self):
        self.closed = True


@pytest.fixture
def fake_gpiozero(monkeypatch):
    monkeypatch.setitem(sys.modules, "gpiozero", types.SimpleNamespace(Motor=FakeMotor))


def test_drive_with_fake_gpiozero(fake_gpiozero):
    bot = PiRobot(left=MotorPins(1, 2, 3), right=MotorPins(4, 5))
    assert bot.left_motor.pins == (1, 2, 3)
    assert bot.right_motor.pins == (4, 5, None)
    bot.drive(0.5, 0.25)
    assert bot.left_motor.value == 0.75
    assert bot.right_motor.value == 0.25
    bot.close()
    assert bot.left_motor.value == bot.right_motor.value == 0.0
    assert bot.left_motor.closed and bot.right_motor.closed
