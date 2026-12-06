// Robot controller client: reads keyboard / on-screen buttons / gamepad and
// streams drive commands to the server over a WebSocket.

const SEND_HZ = 20;          // command rate while moving (keeps server watchdog fed)
const DEADZONE = 0.15;       // ignore small stick drift

const connEl = document.getElementById("conn");
const padEl = document.getElementById("pad");
const speedEl = document.getElementById("speed");
const speedValEl = document.getElementById("speed-val");
const readoutEl = document.getElementById("readout");

// ---- WebSocket -----------------------------------------------------------
let ws = null;
function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => setPill(connEl, "Connected", "good");
  ws.onclose = () => {
    setPill(connEl, "Disconnected", "bad");
    setTimeout(connect, 1000);
  };
}
function send(msg) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
}
function setPill(el, text, cls) {
  el.textContent = text;
  el.className = "pill " + (cls || "");
}

// ---- Keyboard + on-screen buttons -----------------------------------------
const held = { up: false, down: false, left: false, right: false };
const KEYMAP = {
  ArrowUp: "up", KeyW: "up",
  ArrowDown: "down", KeyS: "down",
  ArrowLeft: "left", KeyA: "left",
  ArrowRight: "right", KeyD: "right",
};

function setHeld(dir, on) {
  held[dir] = on;
  document.querySelector(`.key[data-key="${dir}"]`)?.classList.toggle("active", on);
}
function releaseAll() {
  Object.keys(held).forEach((d) => setHeld(d, false));
}

window.addEventListener("keydown", (e) => {
  if (e.code === "Space") { e.preventDefault(); releaseAll(); send({ type: "stop" }); return; }
  const dir = KEYMAP[e.code];
  if (dir) { e.preventDefault(); setHeld(dir, true); }
});
window.addEventListener("keyup", (e) => {
  const dir = KEYMAP[e.code];
  if (dir) { e.preventDefault(); setHeld(dir, false); }
});
// Stop if the window loses focus while a key is held.
window.addEventListener("blur", releaseAll);

document.querySelectorAll(".key[data-key]").forEach((el) => {
  const dir = el.dataset.key;
  el.addEventListener("pointerdown", (e) => { el.setPointerCapture(e.pointerId); setHeld(dir, true); });
  el.addEventListener("pointerup", () => setHeld(dir, false));
  el.addEventListener("pointercancel", () => setHeld(dir, false));
});
document.getElementById("stop-btn").addEventListener("pointerdown", () => { releaseAll(); send({ type: "stop" }); });
// On iPhone, a long press or double tap on the pad would otherwise select text,
// open the callout menu, or zoom. Cancelling touchstart prevents all of those.
const dpadEl = document.querySelector(".dpad");
dpadEl.addEventListener("touchstart", (e) => e.preventDefault(), { passive: false });
dpadEl.addEventListener("contextmenu", (e) => e.preventDefault());

speedEl.addEventListener("input", () => { speedValEl.textContent = speedEl.value + "%"; });

// ---- Gamepad --------------------------------------------------------------
window.addEventListener("gamepadconnected", (e) => setPill(padEl, e.gamepad.id.slice(0, 30), "good"));
window.addEventListener("gamepaddisconnected", () => setPill(padEl, "No gamepad"));

function applyDeadzone(v) {
  if (Math.abs(v) < DEADZONE) return 0;
  return Math.sign(v) * (Math.abs(v) - DEADZONE) / (1 - DEADZONE);
}
// Returns D-pad direction as {x, y} (each -1, 0 or 1; y = +1 is up).
// Browsers report the D-pad in different ways depending on the controller:
//   - "standard" mapping: buttons 12-15 (up, down, left, right)
//   - hat switch: a single axis (often axes[9]) stepping through 8 directions,
//     with a value outside [-1, 1] when released
//   - two axes (often axes[6]/axes[7]) for X/Y
function readDpad(pad) {
  const b = pad.buttons;
  if (pad.mapping === "standard") {
    return {
      x: (b[15]?.pressed ? 1 : 0) - (b[14]?.pressed ? 1 : 0),
      y: (b[12]?.pressed ? 1 : 0) - (b[13]?.pressed ? 1 : 0),
    };
  }
  const hat = pad.axes[9];
  if (hat !== undefined && hat >= -1.05 && hat <= 1.05) {
    // -1 = up, then clockwise in steps of 2/7: up-right, right, down-right, down, ...
    const idx = Math.round((hat + 1) * 3.5) % 8;
    const DIRS = [[0, 1], [1, 1], [1, 0], [1, -1], [0, -1], [-1, -1], [-1, 0], [-1, 1]];
    return { x: DIRS[idx][0], y: DIRS[idx][1] };
  }
  if (pad.axes.length >= 8) {
    return { x: Math.round(pad.axes[6]), y: -Math.round(pad.axes[7]) };
  }
  return { x: 0, y: 0 };
}

// Left stick Y = forward/back, right stick X = rotation, D-pad overrides both.
function readGamepad() {
  for (const pad of navigator.getGamepads()) {
    if (!pad) continue;
    showPadDebug(pad);
    // Standard mapping: axes[1] = left stick Y (up is negative), axes[2] = right stick X.
    let linear = -applyDeadzone(pad.axes[1] ?? 0);
    let angular = applyDeadzone(pad.axes[2] ?? 0);
    const dpad = readDpad(pad);
    if (dpad.y) linear = dpad.y;
    if (dpad.x) angular = dpad.x;
    if (linear || angular) return { linear, angular };
  }
  return null;
}

// Raw gamepad values, shown in the "Gamepad debug" panel to help diagnose mappings.
const padDebugEl = document.getElementById("pad-debug");
function showPadDebug(pad) {
  if (!padDebugEl.parentElement.open) return;
  const axes = pad.axes.map((v, i) => `${i}:${v.toFixed(2)}`).join("  ");
  const pressed = pad.buttons.map((btn, i) => (btn.pressed ? i : null)).filter((i) => i !== null);
  padDebugEl.textContent =
    `mapping: ${pad.mapping || "(none)"}\naxes:    ${axes}\nbuttons: ${pressed.join(", ") || "-"}`;
}

// ---- Main loop ------------------------------------------------------------
let lastSent = { linear: 0, angular: 0 };
let lastSendTime = 0;

function tick(now) {
  let cmd = readGamepad();
  if (!cmd) {
    cmd = {
      linear: (held.up ? 1 : 0) - (held.down ? 1 : 0),
      angular: (held.right ? 1 : 0) - (held.left ? 1 : 0),
    };
  }
  const scale = speedEl.value / 100;
  const linear = +(cmd.linear * scale).toFixed(2);
  const angular = +(cmd.angular * scale).toFixed(2);
  const moving = linear !== 0 || angular !== 0;
  const changed = linear !== lastSent.linear || angular !== lastSent.angular;

  // Send on change, and repeatedly while moving so the server watchdog stays happy.
  if (changed || (moving && now - lastSendTime >= 1000 / SEND_HZ)) {
    send(moving ? { type: "drive", linear, angular } : { type: "stop" });
    lastSent = { linear, angular };
    lastSendTime = now;
  }

  const fmt = (v) => (v >= 0 ? "+" : "") + v.toFixed(2);
  readoutEl.textContent = `linear  ${fmt(linear)}\nangular ${fmt(angular)}`;
  requestAnimationFrame(tick);
}

connect();
requestAnimationFrame(tick);
