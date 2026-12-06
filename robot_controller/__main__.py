"""Entry point: `python -m robot_controller [--config FILE] [--robot mock|pi] [--host HOST] [--port PORT]`."""

import argparse
import logging

import uvicorn

from .config import Config, load_config
from .robot import MockRobot, Robot
from .server import create_app


def build_robot(config: Config) -> Robot:
    if config.server.robot == "pi":
        from .pi_robot import PiRobot

        return PiRobot(left=config.left, right=config.right, min_speed=config.min_speed)
    return MockRobot()


def main() -> None:
    parser = argparse.ArgumentParser(description="Robot controller web server")
    parser.add_argument("--config", help="path to config file (default: ./config.toml if present)")
    parser.add_argument("--robot", choices=["mock", "pi"], help="robot backend (overrides config)")
    parser.add_argument("--host", help="bind address (overrides config)")
    parser.add_argument("--port", type=int, help="port (overrides config)")
    args = parser.parse_args()

    config = load_config(args.config)
    for name in ("robot", "host", "port"):
        if getattr(args, name) is not None:
            setattr(config.server, name, getattr(args, name))

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger(__name__).info("Config: %s", config)
    uvicorn.run(create_app(build_robot(config)), host=config.server.host, port=config.server.port)


if __name__ == "__main__":
    main()
