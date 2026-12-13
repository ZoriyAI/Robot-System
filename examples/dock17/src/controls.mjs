import { runtimeText } from "./words.mjs";

// W3C intrinsic Z-X'-Y'' gravity, transformed into the actual screen basis.
// https://www.w3.org/TR/orientation-event/#deviceorientation
// Screen angle is counter-clockwise from natural: https://www.w3.org/TR/screen-orientation/#concepts
export function screenGravity(beta, gamma, angle) {
  const b = beta * Math.PI / 180, g = gamma * Math.PI / 180, a = angle * Math.PI / 180;
  const x = Math.cos(b) * Math.sin(g), y = -Math.sin(b), z = -Math.cos(b) * Math.cos(g);
  return { x: x * Math.cos(a) - y * Math.sin(a), y: x * Math.sin(a) + y * Math.cos(a), z };
}
const clamp = (x) => Math.max(-1, Math.min(1, x));
const axis = (x) => Math.abs(x) < .06 ? 0 : clamp((x - Math.sign(x) * .06) / .34);
const stickAxis = (x) => Math.abs(x) <= .13 ? 0 : clamp((x - Math.sign(x) * .13) / .57);
const pose = (v) => ({ roll: Math.asin(clamp(v.x)), pitch: Math.atan2(v.y, -v.z) });
const delta = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
const HOLD_STILL_MS = 650;
const CALIBRATION_TIMEOUT_MS = 4500;
const CALIBRATION_TOLERANCE = .05;
const INPUT_TIMEOUT_MS = 4500;

export function createControls({
  root = document, onMessage = () => {}, onPause = () => {}, onTiltState = () => {}, copy = runtimeText.ru,
  acceptsGameInput = () => true,
} = {}) {
  const doc = root.ownerDocument || root;
  const win = doc.defaultView || globalThis.window;
  const now = () => win.performance.now();
  const keys = new Set(), pointers = new Map();
  let stickId = null;
  const codes = { KeyW: 'gas', ArrowUp: 'gas', KeyS: 'brake', ArrowDown: 'brake', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'boost' };
  let epoch = 0, requesting = false, listening = false;
  let neutral = null, latest = null, calibration = null, lastSignal = -Infinity;
  const screenAngle = () => Number(win.screen?.orientation?.angle ?? win.orientation ?? 0);
  const unavailable = () => !win.isSecureContext ? copy.tiltHttp : !win.DeviceOrientationEvent ? copy.tiltUnsupported : '';
  function showTiltState() {
    onTiltState(unavailable() ? 'unavailable' : requesting ? 'requesting' :
      calibration ? 'calibrating' : listening ? 'listening' : 'off');
  }
  function clearCalibration() {
    if (!calibration) return;
    win.clearTimeout(calibration.holdTimer);
    win.clearTimeout(calibration.timeout);
    calibration = null;
  }
  function clearManual() {
    keys.clear();
    for (const pointerId of pointers.keys()) release({ pointerId });
  }
  function disableTilt() {
    epoch++;
    requesting = false;
    clearCalibration();
    if (listening) {
      win.removeEventListener('deviceorientation', readOrientation);
      win.removeEventListener('devicemotion', readMotion);
    }
    listening = false;
    neutral = latest = null;
    lastSignal = -Infinity;
    showTiltState();
  }
  function reset() { clearManual(); disableTilt(); }
  function interrupt(reason) {
    const hadTilt = listening || requesting;
    reset();
    if (hadTilt) onMessage(reason + ' ' + copy.tiltResume);
    onPause(reason);
  }
  const nativeControl = (target) => target?.isContentEditable || /^(A|BUTTON|INPUT|TEXTAREA|SELECT)$/.test(target?.tagName || '');
  win.addEventListener('keydown', (e) => {
    if (!acceptsGameInput() || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || nativeControl(e.target)) return;
    if (!Object.hasOwn(codes, e.code)) return;
    e.preventDefault();
    keys.add(e.code);
  });
  win.addEventListener('keyup', (e) => { keys.delete(e.code); });
  root.addEventListener('pointerdown', (e) => {
    const element = e.target.closest?.('[data-control], [data-virtual-stick]');
    const action = element?.dataset.control;
    if (!['left', 'right', 'gas', 'brake', 'boost', 'stick'].includes(action) || element.disabled) return;
    if (root.contains && !root.contains(element)) return;
    if (action === 'stick' && stickId !== null) return;
    e.preventDefault();
    try { element.setPointerCapture(e.pointerId); }
    catch { onMessage(copy.pointerUnavailable); return; }
    const item = { action, element };
    if (action === 'stick') {
      stickId = e.pointerId;
      item.bounds = element.getBoundingClientRect();
      moveStick(item, e);
    }
    pointers.set(e.pointerId, item);
    element.classList?.add('is-held');
  });
  function moveStick(item, event) {
    const { left, top, width, height } = item.bounds;
    const travel = Math.min(width, height) * .35;
    const x = (event.clientX - left - width / 2) / travel;
    const y = (top + height / 2 - event.clientY) / travel;
    const radius = Math.max(1, Math.hypot(x, y));
    const horizontal = x / radius, vertical = y / radius;
    item.steer = stickAxis(horizontal);
    item.pedal = stickAxis(vertical);
    item.element.style.setProperty('--stick-x', horizontal * travel + 'px');
    item.element.style.setProperty('--stick-y', -vertical * travel + 'px');
  }
  root.addEventListener('pointermove', (e) => {
    if (e.pointerId === stickId) moveStick(pointers.get(stickId), e);
  });
  function release(e) {
    const item = pointers.get(e.pointerId);
    if (!item) return;
    pointers.delete(e.pointerId);
    if (item.action === 'stick') {
      stickId = null;
      item.element.style.removeProperty('--stick-x');
      item.element.style.removeProperty('--stick-y');
    }
    if (![...pointers.values()].some((p) => p.element === item.element)) item.element.classList?.remove('is-held');
    if (item.element.hasPointerCapture?.(e.pointerId)) item.element.releasePointerCapture(e.pointerId);
  }
  for (const event of ['pointerup', 'pointercancel', 'lostpointercapture']) root.addEventListener(event, release);
  win.addEventListener('blur', () => {
    // The browser can take focus to show its native permission dialog.
    if (requesting) clearManual();
    else interrupt(copy.lostFocus);
  });
  doc.addEventListener('visibilitychange', () => { if (doc.hidden) interrupt(copy.hidden); });
  win.addEventListener('pagehide', () => interrupt(copy.closing));
  win.screen?.orientation?.addEventListener('change', () => interrupt(copy.rotated));
  win.addEventListener('orientationchange', () => interrupt(copy.rotated));
  showTiltState();
  const initialMessage = unavailable();
  if (initialMessage) onMessage(initialMessage);

  async function enableTilt() {
    const reason = unavailable();
    if (reason) { onMessage(reason); return false; }
    if (listening) return calibrate();
    if (requesting) return false;
    if (win.navigator?.userActivation && !win.navigator.userActivation.isActive) {
      onMessage(copy.activation);
      return false;
    }
    const token = ++epoch;
    const Device = win.DeviceOrientationEvent;
    requesting = true;
    showTiltState();
    let granted;
    try {
      granted = typeof Device.requestPermission !== 'function' || await Device.requestPermission() === 'granted';
    } catch {
      granted = false;
    }
    if (token !== epoch) return false;
    requesting = false;
    if (!granted || doc.hidden) {
      showTiltState();
      if (!granted) onMessage(copy.denied);
      return false;
    }
    listening = true;
    win.addEventListener('deviceorientation', readOrientation);
    win.addEventListener('devicemotion', readMotion);
    return calibrate();
  }

  function watchStability() {
    const current = calibration;
    if (!current || !latest) return;
    const anchor = current.anchor;
    if (anchor && Math.abs(delta(latest.roll, anchor.roll)) <= CALIBRATION_TOLERANCE &&
        Math.abs(delta(latest.pitch, anchor.pitch)) <= CALIBRATION_TOLERANCE) return;
    current.anchor = latest;
    win.clearTimeout(current.holdTimer);
    // Orientation events can stop while the phone is still. Elapsed time proves the quiet interval.
    current.holdTimer = win.setTimeout(() => {
      if (calibration !== current || doc.hidden || !latest) return;
      neutral = latest;
      clearCalibration();
      showTiltState();
      onMessage(copy.ready);
    }, HOLD_STILL_MS);
  }
  function readOrientation(event) {
    if (doc.hidden) return;
    if (!Number.isFinite(event.beta) || !Number.isFinite(event.gamma)) {
      if (calibration) {
        win.clearTimeout(calibration.holdTimer);
        calibration.anchor = null;
      }
      latest = null;
      return;
    }
    latest = pose(screenGravity(event.beta, event.gamma, screenAngle()));
    lastSignal = now();
    watchStability();
  }
  function readMotion(event) {
    const gravity = event.accelerationIncludingGravity;
    if (doc.hidden || !latest || !gravity) return;
    const { x, y, z } = gravity;
    if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(z) && Math.hypot(x, y, z) > 1) lastSignal = now();
  }
  function calibrate() {
    if (!listening || calibration) return false;
    neutral = null;
    const current = { anchor: null, holdTimer: undefined, timeout: undefined };
    calibration = current;
    current.timeout = win.setTimeout(() => {
      if (calibration !== current) return;
      if (!latest || !current.anchor) {
        disableTilt();
        onMessage(copy.noReadings);
      } else {
        clearCalibration();
        showTiltState();
        onMessage(copy.moving);
      }
    }, CALIBRATION_TIMEOUT_MS);
    showTiltState();
    onMessage(copy.hold);
    if (now() - lastSignal <= INPUT_TIMEOUT_MS) watchStability();
    return true;
  }
  function sample(_dt) {
    const held = new Set([...keys].map((k) => codes[k]));
    for (const p of pointers.values()) held.add(p.action);
    let steer = 0, pedal = 0;
    if (neutral && latest && now() - lastSignal <= INPUT_TIMEOUT_MS) {
      steer = axis(delta(latest.roll, neutral.roll));
      pedal = axis(delta(latest.pitch, neutral.pitch));
    }
    const stick = pointers.get(stickId);
    if (stick) { steer = stick.steer; pedal = stick.pedal; }
    if (held.has('left') || held.has('right')) steer = Number(held.has('right')) - Number(held.has('left'));
    // Explicit manual pedals override the sensor; braking wins simultaneous presses.
    if (held.has('brake')) pedal = -1; else if (held.has('gas')) pedal = 1;
    return { steer, throttle: Math.max(0,pedal), brake: Math.max(0,-pedal), boost: held.has('boost') };
  }
  return { sample, enableTilt, calibrate, disableTilt, reset, clearManual };
}
