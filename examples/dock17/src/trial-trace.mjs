import { SECTOR_GATES, TRACK_LENGTH } from "./simulation.mjs";

export const TRIAL_TRACE_KEY = "dock17.orbital-v1.trace.trial";
// Change the profile when course geometry or the solo handling contract changes.
const PROFILE = "dock17-orbital-solo-2";
const TICKS_PER_FRAME = 6;
const MAX_MILLISECONDS = 300_000;
const MAX_FRAMES = 6_002;
const MAX_CHARS = 256_000;
const quantize = value => (Math.round(value * 1000) + 0) / 1000;

function frameFor(player, time) {
    return [Math.round(time * 1000), quantize(player.s), quantize(player.d),
        quantize(player.heading), quantize(player.roll),
        quantize(player.airborne ? player.height : 0), Number(!!player.airborne)];
}

export function startTrialRecording(race) {
    return { frames: [frameFor(race.player, 0)], sectors: [], exceededLimit: false };
}

export function recordTrialStep(recording, race, previous, reference) {
    const player = race.player;
    // The ghost follows the unadjusted clock even when a ring changes the score.
    const time = player.rawFinishTime ?? race.time;
    for (const [index, distance] of SECTOR_GATES.entries()) {
        if (previous.s >= distance || player.s < distance) continue;
        const portion = (distance - previous.s) / (player.s - previous.s);
        const milliseconds = Math.round((previous.time + (time - previous.time) * portion) * 1000);
        const referenceMilliseconds = reference?.sectors[index] ?? null;
        recording.sectors.push({ index, milliseconds, deltaMs: referenceMilliseconds === null ? null : milliseconds - referenceMilliseconds });
    }
    if (time * 1000 > MAX_MILLISECONDS || recording.frames.length >= MAX_FRAMES) {
        recording.exceededLimit = true;
        return;
    }
    if (!race.finished && race.tick % TICKS_PER_FRAME !== 0) return;
    const frame = frameFor(player, time);
    const last = recording.frames[recording.frames.length - 1];
    if (frame[0] === last[0]) recording.frames[recording.frames.length - 1] = frame;
    else recording.frames.push(frame);
}

export function completeTrialRecording(recording, race) {
    if (!race.finished || race.lapTarget !== 1 || race.cars.length !== 1 || recording.exceededLimit) return null;
    return validateTrace({ profile: PROFILE, frames: recording.frames,
        sectors: recording.sectors.map(split => split.milliseconds),
        scoreMs:Math.round(race.player.finishTime*1000) });
}

function validateTrace(value) {
    if (value?.profile !== PROFILE || !Array.isArray(value.frames) || !Array.isArray(value.sectors)) return null;
    const { frames, sectors } = value;
    if (frames.length < 2 || frames.length > MAX_FRAMES || sectors.length !== SECTOR_GATES.length) return null;
    let earlierTime = -1;
    let earlierDistance = 0;
    for (const frame of frames) {
        if (!Array.isArray(frame) || frame.length !== 7 || !frame.every(Number.isFinite)) return null;
        const [time, s, d, heading, roll, height, airborne] = frame;
        if (!Number.isInteger(time) || time <= earlierTime || time > MAX_MILLISECONDS || s < earlierDistance ||
            s > TRACK_LENGTH + .001 || Math.abs(d) > 8 || Math.abs(heading) > 1.2 || Math.abs(roll) > .55 ||
            Math.abs(height)>40 || (airborne!==0 && airborne!==1)) return null;
        if (earlierTime >= 0 && s - earlierDistance > .15 * (time - earlierTime) + .01) return null;
        earlierTime = time;
        earlierDistance = s;
    }
    if (frames[0][0] !== 0 || frames[0][1] !== 0 || Math.abs(earlierDistance - TRACK_LENGTH) > .001) return null;
    if (sectors.some((time, index) => !Number.isInteger(time) || time <= (sectors[index - 1] ?? 0) || time >= earlierTime)) return null;
    const scoreMs = value.scoreMs;
    if (!Number.isInteger(scoreMs) || scoreMs<1 || scoreMs>earlierTime) return null;
    return { profile: PROFILE, frames, sectors, durationMs: earlierTime, scoreMs };
}

export function decodeTrialTrace(raw) {
    if (typeof raw !== "string" || raw.length > MAX_CHARS) return null;
    try { return validateTrace(JSON.parse(raw)); }
    catch { return null; }
}

export function ghostPoseAt(trace, seconds) {
    const time = seconds * 1000;
    if (!trace || !Number.isFinite(time) || time < 0 || time > trace.durationMs) return null;
    const frames = trace.frames;
    let left = 0;
    let right = frames.length - 1;
    while (right - left > 1) {
        const middle = (left + right) >>> 1;
        if (frames[middle][0] < time) left = middle;
        else right = middle;
    }
    const before = frames[left], after = frames[right];
    const portion = (time - before[0]) / (after[0] - before[0]);
    const at = column => before[column] + (after[column] - before[column]) * portion;
    return { s: at(1), d: at(2), heading: at(3), roll: at(4), height:at(5), airborne:!!(before[6] || after[6]) };
}
