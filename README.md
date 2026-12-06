# Robot Controller

A web server (meant to run on a Raspberry Pi) that serves a control page. Open
it from any computer on the same network and drive the robot with the
**arrow keys / WASD**, the on-screen buttons, or a **gamepad plugged into that
computer** (read with the browser Gamepad API).

## Setup

### On your computer (development, mock robot)

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -e ".[dev]"
```

### On the Raspberry Pi

```bash
sudo apt install python3-gpiozero python3-lgpio   # usually preinstalled on Raspberry Pi OS
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -e .
```

`--system-site-packages` is required: it lets the venv use the system's `lgpio`
pin library, which gpiozero needs to control the pins (and which can't easily be
installed with pip). gpiozero itself is installed automatically on a Pi.

If you already created `.venv` without that flag, delete it (`rm -rf .venv`) and
run the commands above again.

## Run

```bash
python -m robot_controller            # or: robot-controller
python -m robot_controller --port 8080   # overrides config.toml
```

Then browse to `http://<pi-ip-address>:8000` (or `http://localhost:8000` locally).
Find the Pi's address with `hostname -I`.

## Controls

| Input              | Action                         |
|--------------------|--------------------------------|
| Arrow keys / WASD  | Drive / turn                   |
| Space              | Stop                           |
| Gamepad left stick | Forward / backward (press a button once to activate) |
| Gamepad right stick | Rotate                        |
| Gamepad D-pad      | Drive / turn                   |
| Speed slider       | Scales the maximum speed       |

## How it works

- [robot_controller/robot.py](robot_controller/robot.py): the `Robot` interface
  (`drive(linear, angular)`, `stop()`, plus `forward()`, `backward()`,
  `turn_left()`, `turn_right()`). `MockRobot` just logs commands.
- [robot_controller/server.py](robot_controller/server.py): FastAPI app. The page
  sends JSON over the `/ws` WebSocket:
  - `{"type": "drive", "linear": -1..1, "angular": -1..1}`
  - `{"type": "stop"}`
- **Safety:** the robot stops when the client disconnects, and a watchdog stops
  it if no command arrives for 0.5 s (e.g. Wi-Fi drops). The browser resends
  commands at 20 Hz while moving.

## Running on the Raspberry Pi

`PiRobot` ([robot_controller/pi_robot.py](robot_controller/pi_robot.py)) drives two
DC motors through an H-bridge (L298N, DRV8833, TB6612FNG, ...) using `gpiozero`.
gpiozero is only imported when `--robot pi` is used, so everything else runs anywhere.
After following the [Raspberry Pi setup](#on-the-raspberry-pi) above:

```bash
python -m robot_controller --robot pi
```

Motor pins and server settings live in [config.toml](config.toml). Set
`robot = "pi"` there, or pass `--robot pi`. Pins are BCM numbers; add `enable`
for drivers with a separate PWM speed pin (ENA/ENB on an L298N). If a wheel
spins the wrong way, swap its `forward` and `backward` values instead of rewiring:

```toml
[motors]
min_speed = 0.2   # lowest power for a moving motor (0 disables)

[motors.left]
forward = 5
backward = 6
enable = 12
trim = 1.0        # lower the faster wheel (e.g. 0.95) if the robot drifts
```

- **`min_speed`**: motors usually don't turn at very low power, so any non-zero
  speed is rescaled into `min_speed`..1. Zero still means stopped.
- **`trim`**: if the robot pulls to one side when driving straight, lower the
  `trim` of the wheel on the *opposite* side (the faster one) a little at a time.

Use a different file with `--config path/to/file.toml`. `--robot`, `--host` and
`--port` on the command line override the file.

To support other hardware, subclass `Robot` and implement `drive()` and `stop()`.

## Tests

```bash
pytest
```
