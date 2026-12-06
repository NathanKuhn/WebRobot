"""Load settings from a TOML config file (see config.toml in the project root)."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Optional

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

DEFAULT_CONFIG_PATH = Path("config.toml")


@dataclass
class MotorConfig:
    """BCM GPIO pins and tuning for one motor."""

    forward: int
    backward: int
    enable: Optional[int] = None
    trim: float = 1.0  # speed multiplier (0, 1]; lower the faster wheel to fix drift


@dataclass
class ServerConfig:
    robot: str = "mock"
    host: str = "0.0.0.0"
    port: int = 8000


@dataclass
class Config:
    server: ServerConfig = field(default_factory=ServerConfig)
    left: MotorConfig = field(default_factory=lambda: MotorConfig(forward=4, backward=14))
    right: MotorConfig = field(default_factory=lambda: MotorConfig(forward=17, backward=18))
    # Lowest non-zero motor output; below this most motors just hum without turning.
    min_speed: float = 0.2


def _build(cls, data: dict, section: str):
    allowed = {f.name for f in fields(cls)}
    unknown = set(data) - allowed
    if unknown:
        raise ValueError(f"unknown key(s) in [{section}]: {', '.join(sorted(unknown))}")
    try:
        return cls(**data)
    except TypeError as exc:
        raise ValueError(f"invalid [{section}] section: {exc}") from exc


def load_config(path: Path | str | None = None) -> Config:
    """Load config from `path`. If no path is given and config.toml doesn't exist, use defaults."""
    if path is None:
        path = DEFAULT_CONFIG_PATH
        if not path.exists():
            return Config()
    path = Path(path)
    with path.open("rb") as f:
        data = tomllib.load(f)

    config = Config()
    if "server" in data:
        config.server = _build(ServerConfig, data["server"], "server")
    motors = dict(data.get("motors", {}))
    if "left" in motors:
        config.left = _build(MotorConfig, motors.pop("left"), "motors.left")
    if "right" in motors:
        config.right = _build(MotorConfig, motors.pop("right"), "motors.right")
    if "min_speed" in motors:
        config.min_speed = float(motors.pop("min_speed"))
    if motors:
        raise ValueError(f"unknown key(s) in [motors]: {', '.join(sorted(motors))}")

    if config.server.robot not in ("mock", "pi"):
        raise ValueError(f'[server] robot must be "mock" or "pi", got {config.server.robot!r}')
    if not 0.0 <= config.min_speed < 1.0:
        raise ValueError(f"[motors] min_speed must be between 0 and 1, got {config.min_speed}")
    for side, motor in (("left", config.left), ("right", config.right)):
        if not 0.0 < motor.trim <= 1.0:
            raise ValueError(f"[motors.{side}] trim must be > 0 and <= 1, got {motor.trim}")
    return config
