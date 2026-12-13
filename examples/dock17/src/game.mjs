import { createVisual } from "./visual.mjs";
import { createControls } from "./controls.mjs";
import { autoDrive, createRace, nextTurnDistance, sampleTrack, stepRace, TICK, TRACK_LENGTH } from "./simulation.mjs";
import { brakingCue } from "./braking-cue.mjs";
import { runtimeText } from "./words.mjs";
import boostSample from "../audio/boost_pad_whoosh.wav";
import coolingSample from "../audio/brake_vent_hiss.wav";

const id = (name) => document.getElementById(name);
const frame = id("racer");
const canvas = id("course");
const status = id("ready");
const copy = runtimeText[document.documentElement.lang] ?? runtimeText.en;
const clock = new Intl.NumberFormat("en", { minimumIntegerDigits: 2, useGrouping: false });
let visual, previousFrame, countdownStarted, priorCount, accumulator = 0;
let stage = "menu", resumeStage = "race", settingsFrom = "menu";
let race = createRace(), mode = "race";
let sound = null, driveMs = null, previewMs = null;
let lastPadSignalTick = -1;
const recordKey = (mode) => "dock17.slipstream-v1.best." + mode;
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
id("less-motion").checked = reducedMotion.matches;

function duration(sec) {
    const milliseconds = Math.max(0, Math.round(sec * 1000));
    return Math.floor(milliseconds/60_000) + ":" + clock.format(Math.floor(milliseconds/1000) % 60)
        + "." + String(milliseconds % 1000).padStart(3, "0");
}

function stageTo(next) {
    if (stage === "race" && next !== "race") controls.clearManual();
    stage = next;
    frame.dataset.stage = stage;
    id("menu").hidden = stage !== "menu";
    id("settings").hidden = stage !== "settings";
    id("paused").hidden = stage !== "paused";
    id("result").hidden = stage !== "result";
    id("hud").hidden = stage !== "race" && stage !== "countdown";
    id("touch").hidden = stage !== "race";
    id("count").hidden = stage !== "countdown";
    if (stage !== "race") frame.dataset.boost = "false";
}

function stopDriving(reason) {
    if (stage !== "race" && stage !== "countdown") return;
    resumeStage = stage;
    id("pause-title").textContent = reason === "sensor" ? copy.checkInput : copy.pause;
    stageTo("paused");
    id("resume").focus({ preventScroll: true });
}

const controls = createControls({
    onMessage: (message) => { id("input-message").textContent = message; },
    onPause: (reason) => stopDriving(reason),
    acceptsGameInput: () => stage === "race" || stage === "countdown",
    copy,
    onTiltState: (state) => {
        const button = id("enable-tilt");
        button.disabled = state === "unavailable" || state === "requesting" || state === "calibrating";
        const active = state === "requesting" || state === "calibrating" || state === "listening";
        button.textContent = active ? copy[state] : copy.tilt;
    },
});

function enableAudio() {
    if (!id("sound").checked) return;
    if (sound) { void sound.ctx.resume().catch(() => {}); return; }
    const Audio = window.AudioContext ?? window.webkitAudioContext;
    if (!Audio) return;
    try {
        const ctx = new Audio();
        const output = ctx.createGain();
        output.gain.value = .16;
        output.connect(ctx.destination);
        const engine = ctx.createOscillator(), engineGain = ctx.createGain(), filter = ctx.createBiquadFilter();
        engine.type = "sawtooth";
        engine.frequency.value = 52;
        engineGain.gain.value = 0;
        filter.type = "lowpass";
        filter.frequency.value = 230;
        engine.connect(filter).connect(engineGain).connect(output);
        engine.start();
        const bank = { ctx, output, engine, engineGain, samples: {} };
        sound = bank;
        void ctx.resume().catch(() => {});
        for (const [name, url] of [["boost",boostSample],["cooling",coolingSample]]) {
            void fetch(url).then(r => r.arrayBuffer()).then(bytes => ctx.decodeAudioData(bytes))
                .then(buffer => { bank.samples[name] = buffer; }).catch(() => {});
        }
    } catch {
        sound = null;
    }
}

function signal(frequency, seconds) {
    if (!sound || !id("sound").checked || sound.ctx.state !== "running") return;
    const { ctx, output } = sound;
    const tone = ctx.createOscillator(), envelope = ctx.createGain();
    tone.type = "sine";
    const now = ctx.currentTime;
    tone.frequency.value = frequency;
    envelope.gain.setValueAtTime(.002, now);
    envelope.gain.exponentialRampToValueAtTime(.54, now+.014);
    envelope.gain.exponentialRampToValueAtTime(.002, now+seconds);
    tone.connect(envelope).connect(output);
    tone.start(now);
    tone.stop(now+seconds+.008);
}

function padSignal(kind) {
    if (!sound || !id("sound").checked || sound.ctx.state !== "running") return;
    const buffer = sound.samples[kind];
    if (!buffer) return signal(kind === "boost" ? 735 : 518,.15);
    const source = sound.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(sound.output);
    source.start();
}

function launch(selected) {
    if (!visual) return;
    mode = selected;
    race = createRace(mode === "trial" ? { opponents: 0, laps: 1 } : { opponents: 3, laps: 2 });
    enableAudio();
    accumulator = 0;
    lastPadSignalTick = -1;
    countdownStarted = performance.now();
    priorCount = null;
    performance.mark("dock17:start-click");
    stageTo("countdown");
    id("count").textContent = "3";
    id("course").focus({ preventScroll: true });
}

const map = id("minimap");
const map2d = map.getContext("2d");
const route = Array.from({ length: 122 }, (_, index) => sampleTrack(index / 121 * TRACK_LENGTH));
const extents = route.reduce((a, p) => [
    Math.min(a[0], p.x), Math.min(a[1], p.z), Math.max(a[2], p.x), Math.max(a[3], p.z),
], [Infinity, Infinity, -Infinity, -Infinity]);
const mapScale = Math.min(153/(extents[2]-extents[0]), 90/(extents[3]-extents[1]));
const plot = (point) => [10+(point.x-extents[0])*mapScale, 12+(point.z-extents[1])*mapScale];

function drawMap() {
    if (!map2d) return;
    map2d.clearRect(0, 0, 172, 110);
    map2d.lineWidth = 2.7;
    map2d.strokeStyle = "#688894";
    map2d.beginPath();
    map2d.moveTo(...plot(route[0]));
    for (const p of route.slice(1)) map2d.lineTo(...plot(p));
    map2d.stroke();
    for (const car of [...race.cars].reverse()) {
        map2d.beginPath();
        map2d.arc(...plot(sampleTrack(car.s)), car.id === "player" ? 4.1 : 2.9, 0, Math.PI*2);
        map2d.fillStyle = car.color;
        map2d.fill();
    }
}

function drawHUD() {
    const p = race.player;
    id("speed").textContent = Math.round(p.speed*3.6);
    id("position").textContent = mode === "trial" ? copy.solo : race.position + " / " + race.cars.length;
    id("lap").textContent = p.lap + " / " + race.lapTarget;
    id("elapsed").textContent = duration(race.time);
    id("boost-meter").value = p.boost;
    id("heat-meter").value = p.heat;
    frame.dataset.boost = String(p.boosting && !id("less-motion").checked);
    const pad = p.lastPad;
    const freshPad = pad && race.tick - pad.tick < 180;
    if (pad && pad.tick !== lastPadSignalTick) {
        lastPadSignalTick = pad.tick;
        padSignal(pad.kind);
    }
    const approachingTurn = !sampleTrack(p.s).curvature && brakingCue(p.speed, nextTurnDistance(p.s));
    const callout = id("race-callout");
    const drafting = p.draft > .15;
    callout.dataset.signal = approachingTurn || p.heat > .89 ? "caution" :
        freshPad ? pad.kind : drafting ? "boost" : "";
    callout.textContent = approachingTurn ? copy.brakeCue :
        p.heat > .89 ? copy.overheating :
            freshPad ? pad.kind === "boost" ? copy.boostRefilled : copy.cooled :
                drafting ? copy.draft : "";
    drawMap();
}

function finish() {
    stageTo("result");
    const p = race.player, time = p.finishTime;
    signal(880,.33);
    id("result-time").textContent = mode === "trial" ? duration(time) : copy.raceResult(race.position, duration(time));
    let best = time;
    try {
        const key = recordKey(mode);
        const saved = Number(localStorage.getItem(key)) || time;
        best = Math.min(saved, time);
        localStorage.setItem(key, String(best));
    } catch {
        // Results remain usable when storage partitioning blocks persistence.
    }
    id("best").textContent = copy.bestTime + " " + duration(best) +
        (p.bestLap === null ? "" : " · " + copy.bestLap + " " + duration(p.bestLap));
    id("retry").focus({ preventScroll: true });
}

function menu() {
    race = createRace();
    stageTo("menu");
    id("start").focus({ preventScroll: true });
}

function settings() {
    settingsFrom = stage;
    stageTo("settings");
    id("controls-title").focus({ preventScroll: true });
}

id("start").addEventListener("click", () => launch("race"));
id("trial").addEventListener("click", () => launch("trial"));
id("retry").addEventListener("click", () => launch(mode));
id("exit-race").addEventListener("click", menu);
id("result-menu").addEventListener("click", menu);
id("open-settings").addEventListener("click", settings);
id("pause-settings").addEventListener("click", settings);
id("close-settings").addEventListener("click", () => {
    stageTo(settingsFrom);
    id(settingsFrom === "paused" ? "pause-settings" : "open-settings").focus({ preventScroll: true });
});
id("sound").addEventListener("change", enableAudio);
id("pause").addEventListener("click", stopDriving);
id("resume").addEventListener("click", () => {
    if (resumeStage === "countdown") countdownStarted = performance.now();
    stageTo(resumeStage);
    id("course").focus({ preventScroll: true });
});
id("enable-tilt").addEventListener("click", () => { void controls.enableTilt(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) stopDriving(); });
document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || event.repeat) return;
    if (stage === "paused") id("resume").click();
    else if (stage === "settings") id("close-settings").click();
    else stopDriving();
});
canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    stopDriving();
    id("pause-title").textContent = copy.graphicsLost;
});
canvas.addEventListener("webglcontextrestored", () => { id("pause-title").textContent = copy.graphicsRestored; });

function firstDrive() {
    stageTo("race");
    performance.mark("dock17:driveable");
    driveMs = performance.measure("dock17:click-to-drive", {
        start: "dock17:start-click", end: "dock17:driveable",
    }).duration;
    signal(740, .24);
}

let lastHud = 0;
function loop(now) {
    const dt = previousFrame === undefined ? 1/60 : Math.min(.10,(now-previousFrame)/1000);
    previousFrame = now;
    if (stage === "countdown") {
        const count = Math.max(0, 3 - Math.floor((now-countdownStarted)/1000));
        if (count === 0) firstDrive();
        else if (count !== priorCount) {
            id("count").textContent = count;
            priorCount = count;
            signal(450,.105);
        }
    }
    if (stage === "race") {
        const command = controls.sample(dt);
        accumulator += dt;
        while (accumulator >= TICK && !race.finished) {
            stepRace(race, command);
            accumulator -= TICK;
        }
        if (race.finished) finish();
    }
    if (now - lastHud > 65 && (stage === "race" || stage === "countdown")) {
        drawHUD();
        lastHud = now;
    }
    if (sound) {
        sound.engine.frequency.setTargetAtTime(45 + race.player.speed*3.7,sound.ctx.currentTime,.1);
        sound.engineGain.gain.setTargetAtTime(
            stage === "race" && id("sound").checked ? .24 + race.player.speed*.003 : 0,
            sound.ctx.currentTime,.08,
        );
    }
    // Keep the last frame behind dialogs so input and permission timers do not compete with WebGL there.
    if (stage === "menu" || stage === "countdown" || stage === "race") {
        visual.render(race, { time: now/1000, dt, state: stage, countdown: priorCount || 3,
            reduced: id("less-motion").checked, quality: id("quality").value });
    }
    requestAnimationFrame(loop);
}

async function boot() {
    stageTo("menu");
    visual = await createVisual(canvas);
    requestAnimationFrame(loop);
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    performance.mark("dock17:menu-ready");
    previewMs = performance.measure("dock17:boot-to-menu", {
        start: "dock17:boot", end: "dock17:menu-ready",
    }).duration;
    status.textContent = "";
    id("start").disabled = false;
    id("trial").disabled = false;
    if (__DOCK17_QA__ && new URLSearchParams(location.search).has("qa")) {
        window.dock17QA = {
            read: () => ({ stage, speed: race.player.speed, progress: race.player.s, raceTime: race.time,
                finishTime: race.player.finishTime, position: race.position, previewMs, driveMs,
                lastPad: race.player.lastPad, padHits: {...race.player.padHits}, samples: Object.keys(sound?.samples ?? {}),
                draft: race.player.draft, recordKey: recordKey(mode),
                draws: visual.info.render.calls, triangles: visual.info.render.triangles }),
            driveToBracket(metres, lane = 0) {
                if (stage !== "race") throw new Error("Start the race first.");
                for (let i = 0; i < 120*150 && race.player.s < metres && !race.finished; i++) {
                    stepRace(race, autoDrive(race,lane));
                }
                return this.read();
            },
            seedDraftCheck() {
                if (stage !== "race" || !race.cars[1]) throw new Error("Start a race with opponents.");
                Object.assign(race.player,{s:132,d:0,speed:44,boost:.3,heading:0});
                Object.assign(race.cars[1],{s:139,d:0,speed:44,heading:0});
            },
            finishThroughControls() {
                if (stage !== "race") throw new Error("Start the race first.");
                for (let i = 0; i < 120*150 && !race.finished; i++) stepRace(race, autoDrive(race));
                if (!race.finished) throw new Error("The QA driver did not finish.");
                finish();
                return this.read();
            },
        };
    }
}

boot().catch((error) => {
    status.textContent = copy.webgl;
    console.error(error);
});
