"""FastAPI web server: serves the control page and receives commands over WebSocket."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .robot import MockRobot, Robot

log = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"

# If no command arrives within this many seconds, the robot is stopped.
# Protects against a dropped Wi-Fi connection leaving the robot driving.
WATCHDOG_TIMEOUT = 0.5


def create_app(robot: Robot | None = None) -> FastAPI:
    robot = robot or MockRobot()
    state = {"last_command": 0.0, "moving": False}

    async def watchdog() -> None:
        while True:
            await asyncio.sleep(0.1)
            if state["moving"] and time.monotonic() - state["last_command"] > WATCHDOG_TIMEOUT:
                log.warning("Watchdog: no commands received, stopping robot")
                robot.stop()
                state["moving"] = False

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(watchdog())
        try:
            yield
        finally:
            task.cancel()
            robot.close()

    app = FastAPI(title="Robot Controller", lifespan=lifespan)
    app.state.robot = robot
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.websocket("/ws")
    async def control(ws: WebSocket) -> None:
        await ws.accept()
        log.info("Client connected: %s", ws.client)
        try:
            while True:
                msg = json.loads(await ws.receive_text())
                handle_command(robot, msg, state)
        except WebSocketDisconnect:
            log.info("Client disconnected: %s", ws.client)
        except (ValueError, TypeError) as exc:
            log.warning("Bad message from client: %s", exc)
            await ws.close(code=1003)
        finally:
            robot.stop()
            state["moving"] = False

    return app


def handle_command(robot: Robot, msg: dict, state: dict) -> None:
    """Apply a single client message to the robot.

    Messages:
        {"type": "drive", "linear": float, "angular": float}
        {"type": "stop"}
    """
    state["last_command"] = time.monotonic()
    kind = msg.get("type")
    if kind == "drive":
        linear = float(msg.get("linear", 0.0))
        angular = float(msg.get("angular", 0.0))
        robot.drive(linear, angular)
        state["moving"] = linear != 0.0 or angular != 0.0
    elif kind == "stop":
        robot.stop()
        state["moving"] = False
    else:
        raise ValueError(f"unknown command type: {kind!r}")
