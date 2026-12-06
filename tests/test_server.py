import time

from fastapi.testclient import TestClient

from robot_controller import server
from robot_controller.robot import MockRobot


def make_client():
    robot = MockRobot()
    return robot, TestClient(server.create_app(robot))


def test_index_served():
    _, client = make_client()
    with client:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "Robot Controller" in resp.text


def test_drive_and_stop():
    robot, client = make_client()
    with client, client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "drive", "linear": 0.5, "angular": -0.25})
        ws.send_json({"type": "drive", "linear": 0.5, "angular": -0.25})  # round-trip sync
        time.sleep(0.05)
        assert (robot.linear, robot.angular) == (0.5, -0.25)
        ws.send_json({"type": "stop"})
        time.sleep(0.05)
        assert (robot.linear, robot.angular) == (0.0, 0.0)


def test_values_are_clamped():
    robot = MockRobot()
    robot.drive(5, -5)
    assert (robot.linear, robot.angular) == (1.0, -1.0)


def test_disconnect_stops_robot():
    robot, client = make_client()
    with client:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "drive", "linear": 1, "angular": 0})
            time.sleep(0.05)
            assert robot.linear == 1.0
        time.sleep(0.1)
        assert robot.linear == 0.0


def test_watchdog_stops_robot(monkeypatch):
    monkeypatch.setattr(server, "WATCHDOG_TIMEOUT", 0.1)
    robot, client = make_client()
    with client, client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "drive", "linear": 1, "angular": 0})
        time.sleep(0.05)
        assert robot.linear == 1.0
        time.sleep(0.4)
        assert robot.linear == 0.0
