import { createVisual } from "./visual.mjs";
import { createControls } from "./controls.mjs";
import { createRaceViewport } from "./race-viewport.mjs";
import { autoDrive, COURSE_ID, COURSE_CATALOG, COURSE_VERSION, createRace, nextTurnDistance, sampleTrack, SPACE_RINGS, stepRace, TICK, TRACK_LENGTH } from "./simulation.mjs";
import { brakingCue } from "./braking-cue.mjs";
import { MAP_WIDTH, MAP_HEIGHT, outline, plotTrackPoint } from "./minimap.mjs";
import { createFrameIntervals } from "./frame-intervals.mjs";
import { cornerPracticeProgress, createCornerAttempt, prepareCornerPractice, stepCornerPractice } from "./corner-practice.mjs";
import { completeTrialRecording, decodeTrialTrace, ghostPoseAt, recordTrialStep,
    startTrialRecording, TRIAL_TRACE_KEY } from "./trial-trace.mjs";
import { runtimeText } from "./words.mjs";
import boostSample from "../audio/boost_pad_whoosh.m4a";
import coolingSample from "../audio/brake_vent_hiss.m4a";
import { abandonRun, awardFinish, getBikeStats, purchaseBike, purchaseUpgrade,
    registerRun, selectBike } from "./garage-economy.mjs";
import { createPlayerStore } from "./garage-store.mjs";
import { createGarageUI } from "./garage-ui.mjs";
import { createCampaignUI } from "./campaign-ui.mjs";
import { campaignOutcome, chapterById, chapterUnlocked, EPILOGUE, INTRODUCTION } from "./campaign.mjs";
import mapPlayerImage from "../art/ui/map-player.webp";
import mapRivalImage from "../art/ui/map-rival.webp";

const id = (name) => document.getElementById(name);
const frame = id("racer");
const display = id("game-display");
const canvas = id("course");
const status = id("ready");
const copy = runtimeText[document.documentElement.lang] ?? runtimeText.en;
const language = document.documentElement.lang;
const russian = language === "ru";
const cue = (ru, en) => russian ? ru : en;
const appRoot = new URL(document.querySelector('link[rel="apple-touch-icon"]').href);
const asset = (path) => new URL("assets/" + path, appRoot).href;
const storyFiles = new Set(__DOCK17_STORY_ASSETS__);
const storyAsset = (file) => storyFiles.has(file) ? asset("story/" + file) : null;
const playerStore = createPlayerStore();
let snapshot = playerStore.initial;
let activeMission = null, receiptId = null, nextMission = null, launchPending = false;
let runStats = getBikeStats(snapshot.profile);
let garageUI;
const courseNames = {
    orbital:{ru:"Орбитальная", en:"Orbital"},
    relay:{ru:"Ретранслятор", en:"Relay"},
    eclipse:{ru:"Затмение", en:"Eclipse"},
};
const courseDescriptions = {
    orbital:"Прыжок у дока, четыре виража и вертикальная петля диаметром 44 метра.",
    relay:"Три широких виража, подвесной подъём и петля на обратном участке.",
    eclipse:"Шесть разных прямых, две петли и поздний бросок через разрыв.",
};
const resumeLabel = id("resume").textContent;
const clock = new Intl.NumberFormat("en", { minimumIntegerDigits: 2, useGrouping: false });
const tiltSettingsKey = "dock17.tilt-sensitivity.v1";
const raceSettingsKey = "dock17.rivals.v1";
const tiltSettings = { steering: id("tilt-steering"), pedals: id("tilt-pedals") };
const percentFormat = new Intl.NumberFormat(document.documentElement.lang, { style: "percent" });
let visual, previousFrame, countdownStarted, priorCount, accumulator = 0;
let navigationVersion = 0;
let stage = "menu", resumeStage = "race", settingsFrom = "menu";
let rotationSettlesAt = -Infinity;
let raceViewport;
let graphicsStatus = "ready", graphicsReloadTimer;
let animationFrame = 0, motionNoticeUntil = 0;
let sensorRecovery = false;
let race = createRace(), mode = "race";
let sound = null, driveMs = null, previewMs = null;
let lastPadSignalTick = -1;
let seenRecoveries = 0, lastRecoveryTick = -Infinity;
function loadoutKey(stats = runStats) {
    const multipliers = Object.values(stats);
    return multipliers.every(value => value === 1) ? "" : "." + multipliers.map(value => value.toFixed(2)).join("-");
}
const recordMode = () => activeMission?.id ?? "";
const recordKey = (mode, kit = loadoutKey(), mission = recordMode()) =>
    "dock17." + COURSE_VERSION + ".best." + mode + kit + (mission ? ".mission." + mission : "");
const traceKey = () => COURSE_ID === "orbital" && !loadoutKey() && !activeMission ? TRIAL_TRACE_KEY :
    "dock17." + COURSE_VERSION + ".trace.trial" + loadoutKey() + (activeMission ? ".mission." + activeMission.id : "");
const bonusNumber = new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits:1 });
const sessionRecords = new Map();
let raceTarget = null;
let targetText = "";
const sessionTrialTraces = new Map();
let trialReference = null;
let trialRecording = null;
let preparedCorner = null;
let cornerAttempt = null;
const frameIntervals = __DOCK17_QA__ ? createFrameIntervals() : null;
let lastSampledStage = null;
let firstMenuFrameMs = null;
let firstRaceFrameMs = null;
let tiltActive = false;
let practiceStep = null;
const touchScreen = matchMedia("(pointer: coarse)");
const phone = /\biPhone\b|\biPod\b/.test(navigator.userAgent);
const android = /\bAndroid\b/.test(navigator.userAgent);
const rivalCount = id("rivals"), rivalLevel = id("rival-level");
const makeRivalRace=()=>createRace({opponents:Number(rivalCount.value),difficulty:rivalLevel.value,laps:2,bike:runStats});
function refreshStartingGrid() {
    const count=Number(rivalCount.value)+1;
    id("race-format").textContent=document.documentElement.lang==="ru" ?
        count+(count===4?" пилота":" пилотов")+" · 2 круга" : count+" riders · 2 laps";
    id("grid-format").textContent=id("race-format").textContent;
    if(stage==="grid"){
        race=makeRivalRace();
        id("grid-roster").textContent=race.cars.slice(1).map(car=>car.name).join(" · ");
    }
}
try {
    const saved=JSON.parse(localStorage.getItem(raceSettingsKey));
    if (saved?.count==="3"||saved?.count==="5") rivalCount.value=saved.count;
    if (["rookie","standard","expert"].includes(saved?.level)) rivalLevel.value=saved.level;
} catch { /* The default grid is still available. */ }
refreshStartingGrid();
for(const select of [rivalCount,rivalLevel]){
    select.addEventListener("change",()=>{
        refreshStartingGrid();
        try { localStorage.setItem(raceSettingsKey,JSON.stringify({count:rivalCount.value,level:rivalLevel.value})); }
        catch { /* Keep the active grid for this page. */ }
    });
}

function settleRotation() {
    rotationSettlesAt = performance.now() + 250;
    accumulator = 0;
}

function bestTrialTrace() {
    const key = traceKey();
    try {
        const stored = decodeTrialTrace(localStorage.getItem(key));
        const session = sessionTrialTraces.get(key);
        if (stored && (!session || stored.scoreMs < session.scoreMs)) sessionTrialTraces.set(key, stored);
    } catch { /* The matching session trace remains available. */ }
    return sessionTrialTraces.get(key) ?? null;
}

function retainTrialTrace() {
    if (!trialRecording) return;
    const candidate = completeTrialRecording(trialRecording, race);
    const existing = bestTrialTrace();
    if (!candidate || (existing && candidate.scoreMs >= existing.scoreMs)) return;
    sessionTrialTraces.set(traceKey(), candidate);
    try { localStorage.setItem(traceKey(), JSON.stringify(candidate)); }
    catch { /* Keep the completed trace available for retries in this session. */ }
}

function personalBest(selected, key = recordKey(selected)) {
    let best = sessionRecords.get(key) ?? null;
    try {
        const stored = Number(localStorage.getItem(key));
        if (Number.isFinite(stored) && stored > 0) best = best === null ? stored : Math.min(best, stored);
    } catch {
        // The in-memory record remains available when browser storage is blocked.
    }
    return best;
}

function refreshRecords() {
    for (const selected of ["race", "trial"]) {
        const best = personalBest(selected, recordKey(selected, loadoutKey(getBikeStats(snapshot.profile)), ""));
        const label = id(selected + "-record");
        label.hidden = best === null;
        label.textContent = best === null ? "" : copy.bestTime + " · " + duration(best);
    }
}
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
id("less-motion").checked = reducedMotion.matches;

function duration(sec) {
    const milliseconds = Math.max(0, Math.round(sec * 1000));
    return Math.floor(milliseconds/60_000) + ":" + clock.format(Math.floor(milliseconds/1000) % 60)
        + "." + String(milliseconds % 1000).padStart(3, "0");
}

function splitText(split) {
    if (split.deltaMs === null) return copy.sectorTime(split.index + 1, duration(split.milliseconds / 1000));
    const prefix = split.deltaMs === 0 ? "±" : split.deltaMs < 0 ? "−" : "+";
    return copy.sectorDelta(split.index + 1, prefix + (Math.abs(split.deltaMs) / 1000).toFixed(3));
}

function stepDriving(command) {
    if (cornerAttempt) {
        stepCornerPractice(cornerAttempt, command);
        return;
    }
    if (!trialRecording) {
        stepRace(race, command);
        return;
    }
    const previous = { s: race.player.s, time: race.time };
    stepRace(race, command);
    recordTrialStep(trialRecording, race, previous, trialReference);
    if (practiceStep === null) return;
    const passed = [command.throttle > .35 && race.player.speed >= 8,
        Math.abs(command.steer) > .2, command.brake > .25, race.player.boosting];
    if (passed[practiceStep]) practiceStep++;
}

function runFinished() {
    return cornerAttempt ? cornerAttempt.result !== null : race.finished;
}

function stageTo(next) {
    navigationVersion++;
    if ((stage === "race" || stage === "countdown") && next !== "race" && next !== "countdown") {
        controls.clearManual();
    }
    stage = next;
    raceViewport.setRacingLayout(stage === "race" || stage === "countdown" || stage === "paused" ||
        stage === "result" || (stage === "settings" && settingsFrom === "paused"));
    frame.dataset.stage = stage;
    id("menu").hidden = stage !== "menu";
    id("starting-grid").hidden = stage !== "grid";
    id("settings").hidden = stage !== "settings";
    id("paused").hidden = stage !== "paused";
    id("result").hidden = stage !== "result";
    id("garage-panel").hidden = stage !== "garage";
    id("course-panel").hidden = stage !== "courses";
    id("campaign-panel").hidden = stage !== "campaign";
    if (stage !== "campaign") campaignUI.stop();
    id("mission-hud").hidden = !activeMission || !["countdown", "race"].includes(stage);
    id("hud").hidden = stage !== "race" && stage !== "countdown";
    id("touch").hidden = stage !== "race";
    id("count").hidden = stage !== "countdown";
    if (stage !== "race") frame.dataset.boost = "false";
    if (visual && (stage === "paused" || stage === "result")) renderFrame(performance.now(), 0);
    fullscreenButtons();
}

function stopDriving(reason) {
    if (stage !== "race" && stage !== "countdown") return;
    resumeStage = stage;
    updatePauseCopy(reason === "sensor");
    stageTo("paused");
    id("resume").focus({ preventScroll: true });
}

function updatePauseCopy(sensorLost) {
    sensorRecovery = sensorLost;
    id("pause-title").textContent = sensorLost ? copy.checkInput : copy.pause;
    id("pause-message").textContent = sensorLost ? copy.sensorPaused : "";
    id("pause-message").hidden = !sensorLost;
    id("resume").textContent = sensorLost ? copy.resumeManual : resumeLabel;
}

const controls = createControls({
    onMessage: (message) => {
        id("input-message").textContent = message;
        if (message === copy.ready && sensorRecovery) updatePauseCopy(false);
    },
    onPause: (reason) => stopDriving(reason),
    watchOrientation: false,
    recoverableMotion: true,
    tiltHasPedals: () => id("tilt-pedals-enabled").checked,
    isAirborne: () => race.player.airborne,
    hasIndependentPedals: () => id("touch-layout").value === "wheel",
    onMotionLost: () => { motionNoticeUntil = performance.now() + 5000; },
    onOrientation: settleRotation,
    getScreenAngle: () => raceViewport?.angle ?? 0,
    getTouchRotation: () => raceViewport?.rotation ?? 0,
    acceptsGameInput: () => stage === "race" || stage === "countdown",
    copy,
    onTiltState: (state) => {
        tiltActive = state === "listening";
        const button = id("enable-tilt");
        button.disabled = state === "unavailable" || state === "requesting" || state === "calibrating";
        const active = state === "requesting" || state === "calibrating" || state === "listening";
        button.textContent = active ? copy[state] : copy.tilt;
    },
});
raceViewport = createRaceViewport({ display, frame, safeArea:id("safe-area"), touch:touchScreen, phone,
    onAxisChange: controls.reorient,
    onResize: () => {
        if (visual && (stage === "paused" || stage === "result" || stage === "settings")) {
            renderFrame(performance.now(), 0, stage === "settings" ? (settingsFrom === "paused" ? "race" : "menu") : stage);
        }
    },
});

function applyTiltSettings() {
    const values = {};
    for (const [axis, input] of Object.entries(tiltSettings)) {
        values[axis] = input.valueAsNumber;
        const label = percentFormat.format(values[axis] / 100);
        id(input.id + "-value").value = label;
        input.setAttribute("aria-valuetext", label);
    }
    controls.setTiltSensitivity(values);
    return values;
}

function saveTiltSettings() {
    const values = applyTiltSettings();
    try { localStorage.setItem(tiltSettingsKey, JSON.stringify({...values,tiltPedals:id("tilt-pedals-enabled").checked})); }
    catch { /* The settings still apply for this page. */ }
}

try {
    const saved = JSON.parse(localStorage.getItem(tiltSettingsKey));
    if (typeof saved?.tiltPedals === "boolean") id("tilt-pedals-enabled").checked = saved.tiltPedals;
    for (const [axis, input] of Object.entries(tiltSettings)) {
        if (Number.isFinite(saved?.[axis])) input.valueAsNumber = saved[axis];
    }
} catch { /* Keep the defaults if storage is blocked or the value is corrupt. */ }
applyTiltSettings();
const touchLayout = id("touch-layout");
try {
    if (localStorage.getItem("dock17.touch-layout.v1") === "stick") touchLayout.value = "stick";
} catch { /* The default controls stay available. */ }
function applyTouchLayout() {
    controls.clearManual();
    frame.dataset.touchLayout = touchLayout.value;
    id("touch-gas").hidden = touchLayout.value !== "wheel";
    id("drive-stick").setAttribute("aria-label",touchLayout.value === "wheel" ? copy.wheelLabel : copy.classicStickLabel);
}
applyTouchLayout();
touchLayout.addEventListener("change",() => {
    applyTouchLayout();
    try { localStorage.setItem("dock17.touch-layout.v1",touchLayout.value); } catch {}
});
for (const input of Object.values(tiltSettings)) {
    input.addEventListener("input", applyTiltSettings);
    input.addEventListener("change", saveTiltSettings);
}
id("tilt-pedals-enabled").addEventListener("change",saveTiltSettings);
id("reset-tilt").addEventListener("click", () => {
    id("tilt-pedals-enabled").checked = true;
    for (const input of Object.values(tiltSettings)) input.value = input.defaultValue;
    saveTiltSettings();
});

const cinemaSettingsKey = "dock17.cinema-effects.v1";
const cinemaSettings = [...document.querySelectorAll("[data-cinema]")];
function applyCinema() {
    const values = Object.fromEntries(cinemaSettings.map(input => [input.dataset.cinema,
        input.type === "checkbox" ? input.checked : input.valueAsNumber]));
    visual?.setCinema(values);
    return values;
}
function saveCinema() {
    const values = applyCinema();
    try { localStorage.setItem(cinemaSettingsKey,JSON.stringify(values)); }
    catch { /* Changes still apply to this page. */ }
}
function previewCinema() {
    applyCinema();
    if (visual && stage === "settings") {
        renderFrame(performance.now(),1,settingsFrom === "paused" ? "race" : "menu");
    }
}
try {
    const saved = JSON.parse(localStorage.getItem(cinemaSettingsKey));
    for (const input of cinemaSettings) {
        const value = saved?.[input.dataset.cinema];
        if (input.type === "checkbox" && typeof value === "boolean") input.checked = value;
        else if (Number.isFinite(value) && input.type === "range") input.valueAsNumber = value;
    }
} catch { /* Keep default effects when storage is blocked. */ }
for (const input of cinemaSettings) {
    input.addEventListener("input",previewCinema);
    input.addEventListener("change",saveCinema);
}
id("reset-cinema").addEventListener("click", () => {
    for (const input of cinemaSettings) {
        if (input.type === "checkbox") input.checked = input.defaultChecked;
        else input.value = input.defaultValue;
    }
    previewCinema();
    saveCinema();
});
id("quality").addEventListener("change",previewCinema);

const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
id("iphone-fullscreen-help").hidden = standalone || !phone;
id("iphone-rotation-help").hidden = !phone;

if (!__DOCK17_QA__ && window.isSecureContext && "serviceWorker" in navigator) {
    const offlineNotice = id("offline-ready");
    const workerUrl = new URL("sw.js", appRoot);
    const prepareOffline = async () => {
        try {
            await navigator.serviceWorker.register(workerUrl);
            const registration = await navigator.serviceWorker.ready;
            if (standalone && registration.active?.scriptURL === workerUrl.href) offlineNotice.hidden = false;
        } catch { /* The live game remains playable when offline storage is blocked. */ }
    };
    if (document.readyState === "complete") void prepareOffline();
    else window.addEventListener("load", prepareOffline, { once:true });
}

function canEnterFullscreen() {
    return !phone && document.fullscreenEnabled && !!display.requestFullscreen;
}
function fullscreenButtons() {
    const offer = android && canEnterFullscreen() && !document.fullscreenElement;
    id("menu-fullscreen").hidden = !offer;
    id("pause-fullscreen").hidden = !offer;
}
function enterFullscreen() {
    if (!canEnterFullscreen() || document.fullscreenElement) return;
    const screen = window.screen.orientation;
    const side = screen?.type === "landscape-secondary" ? "landscape-secondary" : "landscape-primary";
    void display.requestFullscreen({ navigationUI:"hide" }).then(async () => {
        if (android && screen?.lock) await screen.lock(side).catch(() => {});
    }).catch(fullscreenButtons);
}
for (const name of ["menu-fullscreen","pause-fullscreen"]) id(name).addEventListener("click",enterFullscreen);
document.addEventListener("fullscreenchange",fullscreenButtons);
fullscreenButtons();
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

async function launch(selected, mission = null) {
    if (!visual || graphicsStatus === "lost" || launchPending) return;
    if (mission && (mission.track !== COURSE_ID || !chapterUnlocked(snapshot.campaign, mission.id))) return;
    enableAudio();
    enterFullscreen();
    launchPending = true;
    const navigation = navigationVersion;
    let registeredRun = null, started = false;
    const cancelled = () => navigation !== navigationVersion || graphicsStatus === "lost";
    try {
        if (receiptId) await updateProfile(current => abandonRun(current.profile, receiptId));
        receiptId = null;
        if (cancelled()) return;
        activeMission = mission;
        mode = selected;
        if (mode !== "practice" && globalThis.crypto?.randomUUID) {
            const runId = crypto.randomUUID();
            const result = await updateProfile(current =>
                registerRun(current.profile, {runId, mode, trackId:COURSE_ID,
                    laps:mission?.laps ?? (mode === "trial" ? 1 : 2),
                    participants:mission ? mission.opponents+1 : mode === "trial" ? 1 : Number(rivalCount.value)+1,
                    difficulty:mission?.difficulty ?? rivalLevel.value, createdAt:Date.now()}));
            if (result.ok) registeredRun = receiptId = runId;
        } else {
            await reloadProfile();
        }
        if (cancelled()) return;
        const profile = snapshot.profile;
        const loaded = await loadBike(profile.selectedBikeId, profile);
        if (cancelled()) return;
        if (loaded?.status !== "ready") {
            throw new Error("The selected bike could not be loaded");
        }
        runStats = getBikeStats(profile);
        status.textContent = "";
        beginRun();
        started = true;
    } catch (error) {
        if (!cancelled()) {
            status.textContent = cue("Не удалось загрузить выбранный байк. Вернись в гараж и попробуй ещё раз.",
                "The selected bike could not be loaded. Return to the garage and try again.");
            console.warn("Dock-17 launch interrupted", error);
        }
    } finally {
        if (!started && registeredRun) {
            if (receiptId === registeredRun) receiptId = null;
            await updateProfile(current => abandonRun(current.profile, registeredRun));
        }
        launchPending = false;
    }
}

function beginRun() {
    const corner = mode === "practice";
    if (corner) preparedCorner ??= prepareCornerPractice();
    cornerAttempt = corner ? createCornerAttempt(preparedCorner) : null;
    raceTarget = corner ? null : personalBest(mode);
    race = cornerAttempt?.race ?? (activeMission ? createRace({
        opponents:activeMission.opponents, laps:activeMission.laps, difficulty:activeMission.difficulty, bike:runStats,
    }) : mode === "trial" ? createRace({opponents:0,laps:1,bike:runStats}) : makeRivalRace());
    trialReference = mode === "trial" ? bestTrialTrace() : null;
    trialRecording = mode === "trial" ? startTrialRecording(race) : null;
    practiceStep = mode === "trial" && raceTarget === null && !trialReference ? 0 : null;
    targetText = trialReference ? copy.ghostTarget + " · " + duration(trialReference.scoreMs / 1000) :
        raceTarget === null ? copy.setRecord : copy.target + " " + duration(raceTarget);
    id("position-label").textContent = corner ? copy.cornerHudLabel : copy.positionHudLabel;
    id("race-lap").hidden = corner;
    seenRecoveries = 0;
    lastRecoveryTick = -Infinity;
    drawHUD();
    nextMission = null;
    id("mission-result").hidden = true;
    id("wallet-result").hidden = true;
    id("next-mission").hidden = true;
    accumulator = 0;
    frameIntervals?.reset();
    firstRaceFrameMs = null;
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
const mapArt = Object.fromEntries(Object.entries({ player:mapPlayerImage, rival:mapRivalImage })
    .map(([key, url]) => { const image = new Image(); image.src = url; return [key, image]; }));

function drawMap() {
    if (!map2d) return;
    map2d.clearRect(0, 0, MAP_WIDTH, MAP_HEIGHT);
    map2d.lineWidth = 2.4;
    map2d.strokeStyle = "#8dafbf";
    map2d.beginPath();
    map2d.moveTo(...outline[0]);
    for (const vertex of outline.slice(1)) map2d.lineTo(...vertex);
    map2d.stroke();
    for (const car of [...race.cars].reverse()) {
        const [x, y] = plotTrackPoint(sampleTrack(car.s));
        const player = car.id === "player";
        const marker = player ? mapArt.player : mapArt.rival;
        const radius = player ? 6 : 4.3;
        if (marker.naturalWidth) {
            map2d.drawImage(marker, x-radius, y-radius, radius*2, radius*2);
        } else {
            map2d.beginPath();
            map2d.arc(x, y, radius*.67, 0, Math.PI*2);
            map2d.fillStyle = car.color;
            map2d.fill();
        }
    }
}

function leaderCue() {
    const leader = race.results[0];
    if (!leader) return targetText;
    if (leader.id === race.player.id) return copy.leading;
    if (leader.finished) return copy.leaderFinished(leader.name);
    const leaderBike = race.cars.find(car => car.id === leader.id);
    const metres = Math.max(0, Math.round(leaderBike.s - race.player.s));
    return metres === 0 ? copy.leaderAlongside(leader.name) : copy.leaderAhead(leader.name, metres);
}

function drawHUD() {
    if (activeMission) {
        const { ringsRequired, positionRequired } = activeMission;
        const ringsDone = ringsRequired && race.ringHits >= ringsRequired;
        const progress = ringsRequired
            ? cue("Кольца ", "Rings ") + Math.min(race.ringHits, ringsRequired) + "/" + ringsRequired +
                (ringsDone ? cue(" · Финишируй", " · Finish the race") : "")
            : cue("Цель · топ‑", "Target · top ") + positionRequired;
        const label = id("mission-hud");
        if (label.textContent !== progress) label.textContent = progress;
    }
    const p = race.player;
    const corner = cornerAttempt ? cornerPracticeProgress(cornerAttempt) : null;
    id("speed").textContent = Math.round(p.speed*3.6);
    id("position").textContent = corner ? copy.cornerLabel :
        mode === "trial" ? copy.solo : race.position + " / " + race.cars.length;
    id("lap").textContent = p.lap + " / " + race.lapTarget;
    id("elapsed").textContent = duration(corner?.elapsed ?? race.time-race.timeBonus);
    id("boost-meter").value = p.boost;
    id("heat-meter").value = p.heat;
    if (corner) {
        id("race-target").textContent = corner.distanceToApex > 0 ? copy.apexAhead(Math.ceil(corner.distanceToApex)) :
            copy.exitAhead(Math.ceil(corner.distanceToExit));
    } else if (trialRecording) {
        const split = trialRecording.sectors.at(-1);
        const fresh = split && race.time * 1000 - split.milliseconds < 3000;
        id("race-target").textContent = fresh ? splitText(split) : targetText;
    } else {
        const target = id("race-target");
        const message = mode === "race" ? leaderCue() : targetText;
        if (target.textContent !== message) target.textContent = message;
    }
    frame.dataset.boost = String(p.boosting && !id("less-motion").checked);
    frame.toggleAttribute("data-airborne",p.airborne===true);
    const pad = p.lastPad;
    const freshPad = pad && race.tick - pad.tick < 180;
    if (pad && pad.tick !== lastPadSignalTick) {
        lastPadSignalTick = pad.tick;
        padSignal(pad.kind);
    }
    const approachingTurn = !sampleTrack(p.s).curvature && brakingCue(p.speed, nextTurnDistance(p.s));
    const callout = id("race-callout");
    if (p.recoveries > seenRecoveries) {
        seenRecoveries = p.recoveries;
        lastRecoveryTick = race.tick;
    }
    const shortJump = (race.tick - lastRecoveryTick) * TICK < 1.8;
    const ring = race.lastRing;
    const recentRing = ring && race.tick-ring.tick < 215;
    const distance = p.s % TRACK_LENGTH;
    // Preview the lane early at racing speed, while preserving the launch/pitch cue close to the ring.
    const guidanceDistance = Math.max(58, Math.min(115, p.speed * 1.55));
    const upcomingRing = SPACE_RINGS.find(gate => gate.s-distance > 8 && gate.s-distance <= guidanceDistance);
    const drafting = p.draft > .15;
    const hints = tiltActive && id("tilt-pedals-enabled").checked ? copy.practiceTilt :
        touchScreen.matches ? (touchLayout.value === "wheel" ? copy.practiceWheel : copy.practiceTouch) : copy.practiceKeys;
    const teaching = practiceStep !== null && race.time < 35 ? hints[practiceStep] : "";
    callout.dataset.signal = shortJump ? "caution" : recentRing ? "boost" : approachingTurn || p.heat > .89 ? "caution" :
        freshPad ? pad.kind : drafting ? "boost" : "";
    callout.textContent = performance.now() < motionNoticeUntil ? copy.motionFallback :
        shortJump ? cue("Короткий прыжок · разгонись до края", "Short jump · build speed before the lip") :
        recentRing ? (ring.kind === "time" ? copy.ringTime(bonusNumber.format(ring.value)) : copy.ringBoost) :
        !p.airborne && approachingTurn ? copy.brakeCue :
        !corner && upcomingRing ? (upcomingRing.d > 0 ? copy.ringRight : copy.ringLeft) :
        p.airborne ? copy.airHint :
        p.heat > .89 ? copy.overheating :
            freshPad ? pad.kind === "boost" ? copy.boostRefilled : copy.cooled :
                drafting ? copy.draft : teaching ?? "";
    drawMap();
}

function finish() {
    stageTo("result");
    showRaceStandings();
    signal(880,.33);
    for (const name of ["result-delta", "result-standing", "record-storage", "record-result-stats"]) {
        id(name).hidden = Boolean(cornerAttempt);
    }
    id("practice-result-stats").hidden = !cornerAttempt;
    const ringSummary = id("result-rings");
    ringSummary.hidden = !!cornerAttempt || !race.ringHits;
    ringSummary.textContent = mode==="trial" ? copy.ringScore(race.ringHits,bonusNumber.format(race.timeBonus)) :
        copy.ringRaceScore(race.ringHits);
    if (cornerAttempt) {
        const result = cornerPracticeProgress(cornerAttempt);
        id("result-time").textContent = duration(result.elapsed);
        id("result-mode").textContent = copy.cornerMode;
        id("result-verdict").textContent = copy.cornerFinish;
        id("result-verdict").dataset.improved = String(result.wallContactTicks === 0);
        id("result-splits").hidden = true;
        id("practice-exit-speed").textContent = String(Math.round(result.exitSpeed * 3.6));
        id("practice-wall-contacts").textContent = result.wallContactTicks ? copy.cornerContact : copy.cornerClear;
        id("retry-hint").textContent = copy.cornerHint;
        id("retry").textContent = copy.cornerRetry;
        id("retry").focus({ preventScroll:true });
        return;
    }
    const p = race.player, time = p.finishTime;
    id("result-time").textContent = duration(time);
    id("result-mode").textContent = mode === "trial" ? copy.trialMode : copy.raceMode;
    id("result-standing").textContent = mode === "trial" ? copy.soloFinish : copy.raceResult(race.position, duration(time));
    const previous = raceTarget;
    const best = previous === null ? time : Math.min(previous, time);
    sessionRecords.set(recordKey(mode), best);
    let persisted = false;
    try {
        localStorage.setItem(recordKey(mode), String(best));
        persisted = Number(localStorage.getItem(recordKey(mode))) === best;
    } catch {
        // The result is still usable and the record is retained for this session.
    }
    const deltaMs = previous === null ? null : Math.round(time * 1000) - Math.round(previous * 1000);
    const improved = deltaMs !== null && deltaMs < 0;
    id("result-verdict").textContent = previous === null ? copy.firstRecord :
        improved ? copy.newRecord : deltaMs === 0 ? copy.matchedRecord : copy.finishedRun;
    id("result-verdict").dataset.improved = String(improved || previous === null);
    id("result-delta").textContent = previous === null ? copy.nextTarget :
        deltaMs === 0 ? copy.matchedHint :
            (improved ? "−" : "+") + (Math.abs(deltaMs) / 1000).toFixed(3) + " " + copy.secondsVsBest;
    id("best").textContent = duration(best);
    id("result-lap").textContent = p.bestLap === null ? "—" : duration(p.bestLap);
    const splits = id("result-splits");
    splits.hidden = !trialRecording?.sectors.length;
    splits.textContent = trialRecording?.sectors.map(splitText).join(" · ") ?? "";
    retainTrialTrace();
    id("record-storage").textContent = persisted ? copy.savedRecord : copy.sessionRecord;
    id("retry-hint").textContent = copy.retryHint;
    id("retry").textContent = mode === "trial" ? copy.retryTrial : copy.retryRace;
    refreshRecords();
    id("retry").focus({ preventScroll: true });
    void bankFinish(race, receiptId, activeMission);
}

async function bankFinish(finishedRace, runId, mission) {
    receiptId = null;
    const player = finishedRace.player;
    const receipt = {runId, mode, trackId:COURSE_ID, finished:player.finished, finishTime:player.finishTime,
        rawFinishTime:player.rawFinishTime, distance:player.s, laps:finishedRace.lapTarget,
        gates:player.gates, position:finishedRace.position, participants:finishedRace.cars.length,
        ringHits:finishedRace.ringHits};
    const result = runId ? await updateProfile(current => {
        const income = awardFinish(current.profile, receipt);
        if (!income.ok || !mission) return income;
        const outcome = campaignOutcome(current.campaign, mission.id, receipt);
        return {...income, ...outcome};
    }) : {ok:false};
    if (race !== finishedRace || stage !== "result") return;
    const wallet = id("wallet-result");
    wallet.hidden = false;
    wallet.textContent = result.ok ? cue(
        "+" + result.reward + " кредитов · Всего " + snapshot.profile.credits,
        "+" + result.reward + " credits · Balance " + snapshot.profile.credits) :
        cue("Результат заезда доступен. Сохранить награду не удалось.", "The race result is available. The reward could not be saved.");
    if (mission) {
        const line = id("mission-result");
        line.hidden = false;
        line.textContent = !result.ok ? cue("Прогресс главы пока не сохранён.", "Mission progress could not be saved.") :
            result.passed ? mission.success[language] : cue("Цель не выполнена. ", "Objective missed. ") + mission.advice[language];
        nextMission = result.unlocked;
        id("next-mission").hidden = !result.passed;
    }
}

function showRaceStandings() {
    const panel=id("race-standings");
    panel.hidden=mode!=="race";
    panel.open=false;
    const list=id("standings-list");
    if(mode!=="race"){list.replaceChildren();return;}
    const russian=document.documentElement.lang==="ru";
    list.replaceChildren(...race.results.map(result=>{
        const row=document.createElement("li");
        const label=document.createElement("span");
        const time=document.createElement("span");
        label.textContent=result.id==="player"?(russian?"Вы":"You"):result.name;
        time.textContent=result.finishTime===null?(russian?"На трассе":"On track"):duration(result.finishTime);
        if(result.id==="player")row.setAttribute("aria-current","true");
        row.append(label,time);
        return row;
    }));
}

function menu() {
    if (receiptId) {
        const runId = receiptId;
        receiptId = null;
        void updateProfile(current => abandonRun(current.profile, runId));
    }
    activeMission = null;
    const url = new URL(location.href);
    if (url.searchParams.has("chapter")) {
        url.searchParams.delete("chapter");
        history.replaceState(null, "", url);
    }
    void loadBike();
    race = createRace();
    cornerAttempt = null;
    trialRecording = null;
    trialReference = null;
    practiceStep = null;
    stageTo("menu");
    refreshRecords();
    id("start").focus({ preventScroll: true });
}

function settings() {
    settingsFrom = stage;
    stageTo("settings");
    id("controls-title").focus({ preventScroll: true });
}

async function updateProfile(operation) {
    try {
        const result = await playerStore.transact(operation);
        if (result.snapshot) snapshot = result.snapshot;
        return result;
    } catch {
        return {ok:false,reason:"storage-unavailable"};
    }
}

async function reloadProfile() {
    try { snapshot = await playerStore.getSnapshot(); } catch { /* Preserve the last read profile. */ }
}

function loadBike(bikeId = snapshot.profile.selectedBikeId, profile = snapshot.profile) {
    const levels = profile.bikes[bikeId].levels;
    const current = visual?.bikeEvidence();
    if (current?.status === "ready" && current.id === bikeId &&
        Object.entries(levels).every(([key, level]) => current.levels[key] === level)) return Promise.resolve(current);
    return visual?.selectBike({id:bikeId, levels});
}

function changeCourse(courseId, chapter = null) {
    const url = new URL(location.href);
    url.searchParams.set("track", courseId);
    if (chapter) url.searchParams.set("chapter", chapter.id);
    else url.searchParams.delete("chapter");
    location.assign(url);
}

const campaignUI = createCampaignUI({
    root:id("campaign-panel"), language, asset:storyAsset,
    getProgress:() => snapshot.campaign,
    onBack:() => { menu(); id("open-campaign").focus({preventScroll:true}); },
    onChoose:chapter => chapter.track === COURSE_ID ? campaignUI.show(chapter) : changeCourse(chapter.track, chapter),
    onStart:chapter => { void launch(chapter.mode, chapter); },
    onWatched:() => { void updateProfile(current => ({
        ok:true, profile:current.profile, campaign:{...current.campaign,watched:true},
    })); },
});
id("open-campaign").addEventListener("click", async () => {
    const pending = ++navigationVersion;
    await reloadProfile();
    if (pending !== navigationVersion || launchPending) return;
    stageTo("campaign");
    if (snapshot.campaign.watched) campaignUI.list();
    else campaignUI.show(INTRODUCTION);
});
id("next-mission").addEventListener("click", () => {
    stageTo("campaign");
    if (nextMission === "epilogue") campaignUI.show(EPILOGUE);
    else campaignUI.list();
});

garageUI = createGarageUI({
    root:id("garage-panel"), courseRoot:id("course-panel"), language,
    courseId:COURSE_ID, courses:COURSE_CATALOG.map(course => ({
        ...course, name:courseNames[course.id], description:{ru:courseDescriptions[course.id],en:course.description},
    })),
    assets:{
        ...Object.fromEntries(["iskra","vector","manta"].map(bikeId => [
            bikeId,{image:asset("garage/" + bikeId + ".webp")},
        ])),
        courses:Object.fromEntries(Object.entries({orbital:"intro",relay:"relay",eclipse:"eclipse"})
            .map(([course,shot]) => [course,{image:storyAsset(shot + ".webp")}])),
    },
    getProfile:() => snapshot.profile,
    actions:{
        purchaseBike:bikeId => updateProfile(current => purchaseBike(current.profile, bikeId)),
        selectBike:bikeId => updateProfile(current => selectBike(current.profile, bikeId)),
        purchaseUpgrade:(bikeId,part) => updateProfile(current => purchaseUpgrade(current.profile, bikeId, part)),
    },
    onClose:panel => {
        if (panel !== "course") garageUI.close();
        menu();
        id(panel === "course" ? "open-courses" : "open-garage").focus({preventScroll:true});
    },
    onCourseSelect:courseId => {
        if (courseId !== COURSE_ID) changeCourse(courseId);
        else menu();
    },
});
id("open-garage").addEventListener("click", async () => {
    const pending = ++navigationVersion;
    await reloadProfile();
    if (pending !== navigationVersion || launchPending) return;
    stageTo("garage");
    garageUI.open();
});
id("open-courses").addEventListener("click", () => {
    stageTo("courses");
    garageUI.renderCourses();
    id("course-heading").focus({preventScroll:true});
});

id("start").addEventListener("click", () => {
    stageTo("grid");
    refreshStartingGrid();
    id("grid-title").focus({preventScroll:true});
});
id("start-rival-race").addEventListener("click",()=>launch("race"));
id("cancel-grid").addEventListener("click",menu);
id("trial").addEventListener("click", () => launch("trial"));
id("practice").addEventListener("click", () => launch("practice"));
id("retry").addEventListener("click", () => launch(mode, activeMission));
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
    if (graphicsStatus === "lost") return;
    if (sensorRecovery) controls.disableTilt();
    enableAudio();
    if (resumeStage === "countdown") countdownStarted = performance.now();
    stageTo(resumeStage);
    id("course").focus({ preventScroll: true });
});
id("enable-tilt").addEventListener("click", () => { void controls.enableTilt(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) stopDriving(); });
function resetFrameClock() {
    previousFrame = undefined;
    accumulator = 0;
    scheduleFrame();
}
window.addEventListener("pageshow",resetFrameClock);
document.addEventListener("resume",resetFrameClock);
document.addEventListener("visibilitychange",() => { if (!document.hidden) resetFrameClock(); });
document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || event.repeat) return;
    if (stage === "paused") id("resume").click();
    else if (stage === "settings") id("close-settings").click();
    else if (stage === "grid") menu();
    else stopDriving();
});
id("reload-graphics").addEventListener("click",() => location.reload());
function showGraphicsLoss() {
    graphicsStatus = "lost";
    stopDriving();
    if (stage === "paused") {
        id("pause-title").textContent = copy.graphicsLost;
        id("resume").disabled = true;
    } else status.textContent = copy.graphicsLost;
    clearTimeout(graphicsReloadTimer);
    graphicsReloadTimer = setTimeout(() => {
        if (stage === "paused") id("reload-graphics").hidden = false;
        else id("reload-menu").hidden = false;
    },3500);
}
id("reload-menu").addEventListener("click",() => location.reload());
canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    showGraphicsLoss();
});
canvas.addEventListener("webglcontextrestored", () => {
    clearTimeout(graphicsReloadTimer);
    graphicsStatus = "ready";
    id("resume").disabled = false;
    id("reload-graphics").hidden = true;
    id("reload-menu").hidden = true;
    if (stage === "paused") id("pause-title").textContent = copy.graphicsRestored;
    else status.textContent = "";
    resetFrameClock();
});

function firstDrive() {
    stageTo("race");
    performance.mark("dock17:driveable");
    driveMs = performance.measure("dock17:click-to-drive", {
        start: "dock17:start-click", end: "dock17:driveable",
    }).duration;
    signal(740, .24);
}

let lastHud = 0;
function scheduleFrame() {
    if (!animationFrame) animationFrame = requestAnimationFrame(loop);
}
function loop(now) {
    animationFrame = 0;
    scheduleFrame();
    const rawInterval = previousFrame === undefined ? null : now - previousFrame;
    if (frameIntervals && stage === "race" && lastSampledStage === "race") frameIntervals.push(rawInterval);
    lastSampledStage = stage;
    const dt = rawInterval === null ? 1/60 : Math.min(.10,rawInterval/1000);
    previousFrame = now;
    if (document.hidden || graphicsStatus === "lost") return;
    if (rawInterval > 500 && stage === "countdown") countdownStarted += rawInterval;
    // Resist transitional Safari viewport dimensions without losing the running race.
    if (now < rotationSettlesAt) {
        if (stage === "countdown") countdownStarted += rawInterval ?? 0;
        return;
    }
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
        command.assistSteering = true;
        if (stage === "race") {
            accumulator += dt;
            while (accumulator >= TICK && !runFinished()) {
                stepDriving(command);
                accumulator -= TICK;
            }
            if (runFinished()) finish();
        }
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
    if (stage === "menu" || stage === "grid" || stage === "countdown" || stage === "race") renderFrame(now, dt);
}

function renderFrame(now, dt, pictureStage = stage) {
    if (!visual || graphicsStatus === "lost") return;
    const ghost = pictureStage === "race" && id("show-ghost").checked ? ghostPoseAt(trialReference, race.time) : null;
    try {
        visual.render(race, { time: now/1000, dt, state: pictureStage, countdown: priorCount || 3,
            reduced: id("less-motion").checked, quality: id("quality").value, ghost });
    } catch (error) {
        console.warn("Dock-17 render interrupted",error);
        showGraphicsLoss();
        return;
    }
    if (frameIntervals && stage === "menu" && firstMenuFrameMs === null) {
        firstMenuFrameMs = performance.measure("dock17:first-menu-frame", "dock17:boot").duration;
    }
    if (frameIntervals && stage === "race" && firstRaceFrameMs === null) {
        firstRaceFrameMs = performance.measure("dock17:first-race-frame", "dock17:start-click").duration;
    }
}

async function boot() {
    stageTo("menu");
    refreshRecords();
    const diagnostic = __DOCK17_QA__ ? new URLSearchParams(location.search) : null;
    const qaActive = diagnostic?.has("qa");
    visual = await createVisual(canvas, {
        bikeAssets:Object.fromEntries(["vector","manta","modules"].map(name => [name,asset("bikes/" + name + ".glb")])),
        courseAssets:Object.fromEntries(["relay","eclipse"].map(name => [name,asset("courses/" + name + ".glb")])),
        firstTurnLightingTrial: qaActive && diagnostic.has("turn-light"),
        firstTurnHabitatUrl: qaActive && diagnostic.has("habitat") ?
            new URL("dock17-habitat.glb", location.href).href : null,
    });
    await reloadProfile();
    await loadBike();
    refreshRecords();
    applyCinema();
    performance.mark("dock17:menu-ready");
    previewMs = performance.measure("dock17:boot-to-menu", {
        start: "dock17:boot", end: "dock17:menu-ready",
    }).duration;
    status.textContent = "";
    id("start").disabled = false;
    id("trial").disabled = false;
    id("practice").disabled = false;
    id("open-campaign").disabled = false;
    const chapter = chapterById(new URLSearchParams(location.search).get("chapter"));
    if (chapter?.track === COURSE_ID && chapterUnlocked(snapshot.campaign, chapter.id)) {
        stageTo("campaign");
        campaignUI.show(chapter);
    }
    if (qaActive) {
        window.dock17QA = {
            read: () => ({ stage, graphicsStatus, speed: race.player.speed, progress: race.player.s, raceTime: race.time,
                lateralOffset:race.player.d, heading:race.player.heading,
                boosting:race.player.boosting, boostCharge:race.player.boost,
                finishTime: race.player.finishTime, position: race.position, previewMs, driveMs,
                courseId:COURSE_ID, campaign:snapshot.campaign, mission:activeMission?.id ?? null,
                garage:{credits:snapshot.profile.credits, selectedBikeId:snapshot.profile.selectedBikeId,
                    bikes:snapshot.profile.bikes, stats:runStats, rendered:visual.bikeEvidence()},
                playerBikes:race.cars.map(car => car.bike),
                lastPad: race.player.lastPad, padHits: {...race.player.padHits}, samples: Object.keys(sound?.samples ?? {}),
                draft: race.player.draft, recordKey: cornerAttempt ? null : recordKey(mode),
                ringHits:race.ringHits, timeBonus:race.timeBonus, rawFinishTime:race.player.rawFinishTime, recoveries:race.player.recoveries,
                draws: visual.info.render.calls, triangles: visual.info.render.triangles,
                shadows:visual.shadowMapEnabled(), shadowDetails:visual.shadowEvidence(),
                rider:visual.riderInFrame(), landmark:visual.landmarkInFrame(),
                habitat:visual.habitatEvidence?.(),
                orbit:visual.orbitEvidence(),
                serviceLights:visual.serviceLightingEvidence(), flight:visual.flightEvidence(),
                rivalLevel:race.rivalLevel, standings:race.results, course:visual.courseEvidence?.(),
                raceEffects:visual.raceEffects(),
                instrument:visual.instrumentEvidence(), mapArt:Object.fromEntries(Object.entries(mapArt)
                    .map(([key, image]) => [key,[image.naturalWidth,image.naturalHeight]])),
                cars:race.cars.length, ghost:visual.ghostEvidence(), traceKey:traceKey(),
                referenceMs:trialReference?.durationMs ?? null, splits:trialRecording?.sectors ?? [],
                practice:cornerAttempt ? cornerPracticeProgress(cornerAttempt) : null,
                frameTiming:{ bootToMenuReadyMs:previewMs, bootToFirstMenuFrameMs:firstMenuFrameMs,
                    clickToRaceControlMs:driveMs, clickToFirstRaceFrameMs:firstRaceFrameMs,
                    intervals:frameIntervals?.snapshot(), resourceCount:{ ...visual.info.memory } } }),
            driveToBracket(metres, lane = 0) {
                if (stage !== "race") throw new Error("Start the race first.");
                for (let i = 0; i < 120*150 && race.player.s < metres && !runFinished(); i++) {
                    stepDriving(autoDrive(race,lane));
                }
                return this.read();
            },
            sampleCurrentFrame() {
                renderFrame(1_000, 1);
                return canvas.toDataURL("image/png");
            },
            setOcclusion(enabled) { visual.setQaOcclusion(enabled === true); },
            setShadowLayer(layer) { visual.setQaShadowLayer(layer); },
            seedDraftCheck() {
                if (stage !== "race" || !race.cars[1]) throw new Error("Start a race with opponents.");
                Object.assign(race.player,{s:132,d:0,speed:44,boost:.3,heading:0});
                Object.assign(race.cars[1],{s:139,d:0,speed:44,heading:0});
            },
            finishThroughControls(ringLane = null) {
                if (stage !== "race") throw new Error("Start the race first.");
                for (let i = 0; i < 120*180 && !runFinished(); i++) {
                    const nextRing = SPACE_RINGS.find(ring => ring.s > race.player.s % TRACK_LENGTH);
                    const nearRing = nextRing && nextRing.s - race.player.s % TRACK_LENGTH < 95;
                    stepDriving(autoDrive(race, ringLane === "rings" && nearRing ? nextRing.d : Number(ringLane) || 0));
                }
                if (!runFinished()) throw new Error("The QA driver did not finish.");
                finish();
                return this.read();
            },
        };
    }
    scheduleFrame();
}

boot().catch((error) => {
    status.textContent = copy.webgl;
    console.error(error);
});
