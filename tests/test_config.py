from pathlib import Path

import pytest

from robot_controller.config import Config, MotorPins, load_config

PROJECT_CONFIG = Path(__file__).parent.parent / "config.toml"


def test_project_config_loads():
    config = load_config(PROJECT_CONFIG)
    assert config.server.robot == "mock"
    assert config.left == MotorPins(forward=4, backward=14)
    assert config.right == MotorPins(forward=17, backward=18)


def test_missing_default_config_uses_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert load_config() == Config()


def test_custom_values(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text(
        '[server]\nrobot = "pi"\nport = 9000\n'
        "[motors.left]\nforward = 5\nbackward = 6\nenable = 12\n"
        "[motors.right]\nforward = 20\nbackward = 21\ninvert = true\n"
    )
    config = load_config(path)
    assert config.server.robot == "pi" and config.server.port == 9000
    assert config.left == MotorPins(5, 6, 12, False)
    assert config.right == MotorPins(20, 21, None, True)


def test_unknown_key_rejected(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text("[motors.left]\nforward = 5\nbackward = 6\nfwd = 7\n")
    with pytest.raises(ValueError, match="fwd"):
        load_config(path)


def test_missing_pin_rejected(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text("[motors.left]\nforward = 5\n")
    with pytest.raises(ValueError, match="motors.left"):
        load_config(path)


def test_bad_robot_rejected(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text('[server]\nrobot = "lego"\n')
    with pytest.raises(ValueError, match="robot"):
        load_config(path)
