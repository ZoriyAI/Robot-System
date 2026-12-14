import { runtimeText } from "./words.mjs";
import { createGravityFilter } from "./gravity-filter.mjs";

// W3C intrinsic Z-X'-Y'' gravity, transformed into the actual screen basis.
// https://www.w3.org/TR/orientation-event/#deviceorientation
// Screen angle is counter-clockwise from natural: https://www.w3.org/TR/screen-orientation/#concepts
export function screenGravity(beta, gamma, angle) {
  const b = beta * Math.PI / 180, g = gamma * Math.PI / 180;
  return rotateGravity({x:Math.cos(b)*Math.sin(g),y:-Math.sin(b),z:-Math.cos(b)*Math.cos(g)},angle);
}
function rotateGravity({x,y,z},angle) {
  const a=angle*Math.PI/180;
  return {x:x*Math.cos(a)-y*Math.sin(a),y:x*Math.sin(a)+y*Math.cos(a),z};
}
const touchActions = new Set(['left', 'right', 'gas', 'brake', 'boost', 'stick']);
const clamp = (x) => Math.max(-1, Math.min(1, x));
const tiltAxis = (x, gain) => Math.abs(x) < .06 ? 0 : clamp((x - Math.sign(x) * .06) * gain / .34);
const progressive = (input, weight) => input * (weight + (1 - weight) * input * input);
const tiltGain = (percent) => Number.isFinite(percent) ? Math.min(150, Math.max(60, percent)) / 100 : 1;
// Small rest zone, then progressive full travel: precise corrections without an
// early full-lock rail. Independent axes keep throttle steady while steering.
const stickAxis = (x, weight) => {
  const magnitude = Math.min(1, Math.max(0, (Math.abs(x) - .06) / .94));
  return progressive(Math.sign(x) * magnitude, weight);
};
// Full-travel, continuously rescaled deadzone for a standard gamepad.
const gamepadAxis = (x) => Number.isFinite(x) && Math.abs(x) > .12 ? clamp((x - Math.sign(x) * .12) / .88) : 0;
const pose = (v) => ({ roll: Math.asin(clamp(v.x)), pitch: Math.atan2(v.y, -v.z) });
const delta = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
const HOLD_STILL_MS = 650;
const CALIBRATION_TIMEOUT_MS = 4500;
const CALIBRATION_TOLERANCE = .05;
const INPUT_TIMEOUT_MS = 4500;
const STALE_MOTION_MS = 700;
const ROTATION_SETTLE_MS = 250;

export function createControls({
  root = document, onMessage = () => {}, onPause = () => {}, onTiltState = () => {}, copy = runtimeText.ru,
  onOrientation = () => {}, getScreenAngle, getTouchRotation = () => 0,
  acceptsGameInput = () => true, watchOrientation = true,
  hasIndependentPedals = () => false, recoverableMotion = false, onMotionLost = () => {},
  tiltHasPedals = () => true, isAirborne = () => false,
} = {}) {
  const doc = root.ownerDocument || root;
  const win = doc.defaultView || globalThis.window;
  const now = () => win.performance.now();
  const keys = new Set(), pointers = new Map();
  let stickId = null;
  const codes = { KeyW: 'gas', ArrowUp: 'gas', KeyS: 'brake', ArrowDown: 'brake', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'boost', KeyQ:'pitchUp', KeyE:'pitchDown' };
  let epoch = 0, requesting = false, listening = false;
  let neutral = null, latest = null, calibration = null, lastSignal = -Infinity;
  let orientationStableAt = -Infinity;
  let blurTimer;
  let activeSource = null;
  let steeringGain = 1, pedalGain = 1;
  let easedSteer = 0, easedPedal = 0;
  const samples = {orientation:null,motion:null};
  const reference = {orientation:null,motion:null};
  const gravityFilter = createGravityFilter();
  const screenAngle = getScreenAngle ?? (() => Number(win.screen?.orientation?.angle ?? win.orientation ?? 0));
  const unavailable = () => !win.isSecureContext ? copy.tiltHttp : !win.DeviceOrientationEvent && !win.DeviceMotionEvent ? copy.tiltUnsupported : '';
  function setTiltSensitivity({ steering, pedals }) {
    steeringGain = tiltGain(steering);
    pedalGain = tiltGain(pedals);
  }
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
    neutral = latest = activeSource = null;
    reference.orientation = reference.motion = null;
    easedSteer = easedPedal = 0;
    samples.orientation = samples.motion = null;
    gravityFilter.reset();
    lastSignal = -Infinity;
    showTiltState();
  }
  function reset() { clearManual(); disableTilt(); }
  function releaseMotion() {
    clearManual();
    latest = null;
    easedSteer = easedPedal = 0;
    samples.orientation = samples.motion = null;
    gravityFilter.reset();
    if (neutral) lastSignal = now();
  }
  function interrupt(reason) {
    if (recoverableMotion && listening && !calibration) {
      releaseMotion();
      onPause(reason);
      return;
    }
    const hadTilt = listening || requesting;
    reset();
    if (hadTilt) onMessage(reason + ' ' + copy.tiltResume);
    onPause(reason);
  }
  function reorient() {
    win.clearTimeout(blurTimer);
    blurTimer = undefined;
    releaseMotion();
    orientationStableAt = now() + ROTATION_SETTLE_MS;
    if (calibration) {
      clearCalibration();
      calibrate();
    }
    onOrientation();
  }
  const nativeControl = (target) => {
    if (target?.isContentEditable) return true;
    // A touch pedal/wheel can retain focus after a pointer gesture. It is a
    // driving surface, so manual keys must still override tilt from that focus.
    if (target?.tagName === 'BUTTON' && !target.disabled && touchActions.has(target.dataset?.control) &&
        (!root.contains || root.contains(target))) return false;
    return /^(A|BUTTON|INPUT|TEXTAREA|SELECT)$/.test(target?.tagName || '');
  };
  win.addEventListener('keydown', (e) => {
    if (!acceptsGameInput() || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || nativeControl(e.target)) return;
    if (!Object.hasOwn(codes, e.code)) return;
    e.preventDefault();
    keys.add(e.code);
  });
  win.addEventListener('keyup', (e) => { keys.delete(e.code); });
  root.addEventListener('pointerdown', (e) => {
    if (!acceptsGameInput() || doc.hidden) return;
    const element = e.target.closest?.('[data-control], [data-virtual-stick]');
    const action = element?.dataset.control;
    if (!touchActions.has(action) || element.disabled) return;
    if (root.contains && !root.contains(element)) return;
    if (action === 'stick' && stickId !== null) return;
    e.preventDefault();
    try { element.setPointerCapture(e.pointerId); }
    catch { onMessage(copy.pointerUnavailable); return; }
    const item = { action, element };
    if (action === 'stick') {
      stickId = e.pointerId;
      item.bounds = element.getBoundingClientRect();
      // Acquire a neutral thumb origin; landing off-centre must not turn or gas.
      item.originX = e.clientX;
      item.originY = e.clientY;
      moveStick(item, e);
    } else if (action === 'gas') {
      item.originX = e.clientX;
      item.originY = e.clientY;
      item.amount = 1;
    }
    pointers.set(e.pointerId, item);
    element.classList?.add('is-held');
  });
  function moveStick(item, event) {
    if (!item) return;
    const { width, height } = item.bounds;
    const travel = Math.min(width, height) * .35;
    if (!(travel > 0) || !Number.isFinite(event.clientX) || !Number.isFinite(event.clientY)) return;
    const dx = (event.clientX - item.originX) / travel;
    const dy = (event.clientY - item.originY) / travel;
    const rotation = getTouchRotation() * Math.PI / 180;
    const x = dx * Math.cos(rotation) + dy * Math.sin(rotation);
    const y = dx * Math.sin(rotation) - dy * Math.cos(rotation);
    const pedals = !hasIndependentPedals();
    const visualVertical = pedals || isAirborne();
    const radius = Math.max(1, Math.hypot(x, visualVertical ? y : 0));
    const horizontal = x / radius, vertical = y / radius;
    // Clamp the puck visually to its ring only; a hard steering gesture must
    // never reduce the other axis's throttle/brake demand.
    item.steer = stickAxis(x, pedals ? .46 : .64);
    item.pedal = pedals ? stickAxis(y, .65) : 0;
    item.pitch = stickAxis(y,.64);
    item.element.style.setProperty('--stick-x', horizontal * travel + 'px');
    item.element.style.setProperty('--stick-y', (visualVertical ? -vertical * travel : 0) + 'px');
  }
  root.addEventListener('pointermove', (e) => {
    const item = pointers.get(e.pointerId);
    if (item?.action === 'stick') moveStick(item, e);
    else if (item?.action === 'gas' && hasIndependentPedals() &&
        Number.isFinite(item.originX) && Number.isFinite(item.originY)) {
      const angle = getTouchRotation()*Math.PI/180;
      const down = -(e.clientX-item.originX)*Math.sin(angle) + (e.clientY-item.originY)*Math.cos(angle);
      item.amount = Math.max(0,Math.min(1,1-down/64));
    }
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
    clearManual();
    if (requesting) return;
    if (recoverableMotion && win.matchMedia?.('(pointer: coarse)').matches && !doc.hidden) return;
    if (!win.matchMedia?.('(pointer: coarse)').matches) {
      interrupt(copy.lostFocus);
      return;
    }
    // A phone can briefly lose focus while its standalone view is relaid out.
    win.clearTimeout(blurTimer);
    blurTimer = win.setTimeout(() => {
      blurTimer = undefined;
      if (now() >= orientationStableAt && !doc.hasFocus?.()) interrupt(copy.lostFocus);
    }, 350);
  });
  win.addEventListener('focus', () => { win.clearTimeout(blurTimer); blurTimer = undefined; });
  doc.addEventListener('visibilitychange', () => { if (doc.hidden) interrupt(copy.hidden); });
  win.addEventListener('pagehide', () => interrupt(copy.closing));
  if (watchOrientation) {
    win.screen?.orientation?.addEventListener('change', reorient);
    win.addEventListener('orientationchange', reorient);
  }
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
    // Invoke one permission method in the original activation stack. Both W3C
    // methods request accelerometer + gyroscope access; do not await then ask again.
    const Device = typeof win.DeviceOrientationEvent?.requestPermission === 'function'
      ? win.DeviceOrientationEvent : typeof win.DeviceMotionEvent?.requestPermission === 'function'
        ? win.DeviceMotionEvent : win.DeviceOrientationEvent || win.DeviceMotionEvent;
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

  function fresh(source) {
    const sample = samples[source];
    return sample && now() - sample.at <= INPUT_TIMEOUT_MS ? sample : null;
  }
  function selectCalibrationSample() {
    if (!calibration) return;
    const source = fresh('orientation') ? 'orientation' : fresh('motion') ? 'motion' : null;
    if (calibration.source !== source) {
      win.clearTimeout(calibration.holdTimer);
      calibration.anchor = null;
      calibration.source = source;
    }
    const sample = source && fresh(source);
    latest = sample?.pose ?? null;
    lastSignal = sample?.at ?? -Infinity;
    watchStability();
  }
  function watchStability() {
    const current = calibration;
    if (!current || !latest) return;
    const anchor = current.anchor;
    if (anchor && Math.abs(delta(latest.roll, anchor.roll)) <= CALIBRATION_TOLERANCE &&
        Math.abs(delta(latest.pitch, anchor.pitch)) <= CALIBRATION_TOLERANCE) return;
    current.anchor = latest;
    win.clearTimeout(current.holdTimer);
    // A sparse orientation stream can stop while the phone is still.
    current.holdTimer = win.setTimeout(() => {
      if (calibration !== current || doc.hidden || !latest || now()-lastSignal > INPUT_TIMEOUT_MS) return;
      neutral = latest;
      activeSource = current.source;
      if (recoverableMotion) {
        for (const [source,sample] of Object.entries(samples)) {
          reference[source] = sample && now() - sample.at <= STALE_MOTION_MS &&
            Math.abs(delta(sample.pose.roll,neutral.roll)) < .12 &&
            Math.abs(delta(sample.pose.pitch,neutral.pitch)) < .12 ? sample.pose : null;
        }
      }
      clearCalibration();
      showTiltState();
      onMessage(copy.ready);
    }, HOLD_STILL_MS);
  }
  function acceptSample(source, vector) {
    const reading = vector ? pose(vector) : null;
    samples[source] = reading ? {pose:reading,at:now()} : null;
    if (calibration) { selectCalibrationSample(); return; }
    if (source === activeSource) {
      latest = reading;
      if (reading) lastSignal = now();
    } else if (source === 'motion' && activeSource === 'orientation' && reading && latest &&
        Math.abs(delta(reading.roll,latest.roll)) <= CALIBRATION_TOLERANCE &&
        Math.abs(delta(reading.pitch,latest.pitch)) <= CALIBRATION_TOLERANCE) {
      // Motion can prove an unchanged sparse orientation, but cannot keep an
      // unrelated stale steering pose alive or silently take over its neutral.
      lastSignal = now();
    }
  }
  function readOrientation(event) {
    if (doc.hidden) return;
    const valid = Number.isFinite(event.beta) && Number.isFinite(event.gamma) &&
      Math.abs(event.beta) <= 180 && Math.abs(event.gamma) <= 90;
    acceptSample('orientation',valid ? screenGravity(event.beta,event.gamma,screenAngle()) : null);
  }
  function readMotion(event) {
    if (doc.hidden) return;
    const vector = gravityFilter.read(event.accelerationIncludingGravity,event.rotationRate,now());
    acceptSample('motion',vector ? rotateGravity(vector,screenAngle()) : null);
  }
  function calibrate() {
    if (!listening || calibration) return false;
    neutral = latest = activeSource = null;
    reference.orientation = reference.motion = null;
    easedSteer = easedPedal = 0;
    gravityFilter.reset();
    samples.motion = null;
    const current = {anchor:null,source:null,holdTimer:undefined,timeout:undefined};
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
    selectCalibrationSample();
    return true;
  }
  // Poll current snapshots instead of retaining a pad after unplug/reconnect.
  // W3C standard mapping only: unknown controller layouts need explicit mapping.
  function gamepadInput() {
    if (doc.hasFocus && !doc.hasFocus()) return null;
    let pads;
    try { pads = win.navigator?.getGamepads?.(); }
    catch { return null; } // Permissions Policy may block this optional browser API.
    for (const pad of pads || []) {
      if (!pad?.connected || pad.mapping !== 'standard') continue;
      const button = i => {
        const value = pad.buttons?.[i]?.value;
        return Number.isFinite(value) ? Math.max(0, clamp(value)) : 0;
      };
      const digital = i => button(i) > .5;
      const steer = digital(14) || digital(15)
        ? Number(digital(15)) - Number(digital(14)) : gamepadAxis(pad.axes?.[0]);
      const throttle = button(7), brake = button(6), boost = digital(0);
      if (steer || throttle > .03 || brake > .03 || boost) {
        return { steer, throttle: throttle > .03 ? throttle : 0, brake: brake > .03 ? brake : 0, boost };
      }
    }
    return null;
  }
  function sample(dt) {
    if (!acceptsGameInput() || doc.hidden || blurTimer !== undefined || now() < orientationStableAt) {
      return { steer:0, throttle:0, brake:0, boost:false };
    }
    const age = now()-lastSignal;
    if (recoverableMotion && neutral && activeSource && age > STALE_MOTION_MS) {
      const alternative = activeSource === 'orientation' ? 'motion' : 'orientation';
      const available = samples[alternative];
      if (reference[alternative] && available && now()-available.at < STALE_MOTION_MS/2) {
        activeSource = alternative;
        neutral = reference[alternative];
        latest = available.pose;
        lastSignal = available.at;
      }
    }
    if (neutral && activeSource && now()-lastSignal > INPUT_TIMEOUT_MS) {
      disableTilt();
      onMessage(copy.noReadings + ' ' + copy.tiltResume);
      if (recoverableMotion) onMotionLost();
      else {
        clearManual();
        onPause('sensor');
        return {steer:0,throttle:0,brake:0,boost:false};
      }
    }
    const held = new Set([...keys].map((k) => codes[k]));
    let touchGas = null, touchBoost = false;
    for (const p of pointers.values()) {
      held.add(p.action);
      if (p.action === 'gas') touchGas = Math.max(touchGas ?? 0,p.amount);
      if (p.action === 'boost') touchBoost = true;
    }
    let steer = 0, pedal = 0, pitch = 0;
    const haveTilt = neutral && latest && now()-lastSignal <= (recoverableMotion ? STALE_MOTION_MS : INPUT_TIMEOUT_MS);
    if (haveTilt) {
      steer = progressive(tiltAxis(delta(latest.roll, neutral.roll), steeringGain), .75);
      pitch = tiltAxis(delta(latest.pitch, neutral.pitch),pedalGain);
      pedal = tiltHasPedals() ? pitch : 0;
    }
    if (recoverableMotion) {
      // Touch and keyboard remain immediate. Only smooth the noisy orientation signal.
      const blend = 1-Math.exp(-Math.max(0,dt)*25);
      easedSteer = haveTilt ? easedSteer + (steer-easedSteer)*blend : 0;
      easedPedal = haveTilt ? easedPedal + (pedal-easedPedal)*blend : 0;
      steer = easedSteer;
      pedal = easedPedal;
    }
    const pad = gamepadInput();
    // Boost alone mirrors keyboard Space; only directional/pedal activity
    // claims the complete pad axes over the current tilt input.
    if (pad && (pad.steer || pad.throttle || pad.brake)) {
      steer = pad.steer; pedal = pad.brake > 0 ? -pad.brake : pad.throttle;
    }
    const stick = pointers.get(stickId);
    if (stick) {
      steer = stick.steer;
      if (!hasIndependentPedals()) pedal = stick.pedal;
      pitch = stick.pitch;
    }
    if (held.has('left') || held.has('right')) steer = Number(held.has('right')) - Number(held.has('left'));
    // Explicit manual pedals override the sensor; braking wins simultaneous presses.
    if (held.has('brake')) pedal = -1;
    else if (pad?.brake > 0) pedal = Math.min(pedal, -pad.brake);
    else if (keys.has('KeyW') || keys.has('ArrowUp')) pedal = 1;
    else if (touchGas !== null) pedal = touchGas;
    else if (hasIndependentPedals() && touchBoost) pedal = 1;
    const command = { steer, throttle: Math.max(0,pedal), brake: Math.max(0,-pedal), boost: held.has('boost') || !!pad?.boost };
    if (isAirborne()) command.pitch = held.has('pitchUp') || held.has('pitchDown')
      ? Number(held.has('pitchUp'))-Number(held.has('pitchDown')) : pitch;
    return command;
  }
  return { sample, setTiltSensitivity, enableTilt, calibrate, disableTilt, reset, clearManual, reorient };
}
