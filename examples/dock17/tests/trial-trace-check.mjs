import assert from "node:assert/strict";
import { autoDrive, createRace, SECTOR_GATES, stepRace, TRACK_LENGTH } from "../src/simulation.mjs";
import { completeTrialRecording, decodeTrialTrace, ghostPoseAt, recordTrialStep, startTrialRecording } from "../src/trial-trace.mjs";
import { createFrameIntervals } from "../src/frame-intervals.mjs";

function trial(reference = null, delay = 0, lane = 0) {
    const race = createRace({ opponents: 0, laps: 1 });
    const recording = startTrialRecording(race);
    for (let tick = 0; !race.finished && tick < 18_000; tick++) {
        const previous = { s: race.player.s, time: race.time };
        stepRace(race, tick < delay ? {} : autoDrive(race, race.player.s < 195 ? lane : 0));
        recordTrialStep(recording, race, previous, reference);
    }
    assert.ok(race.finished);
    return { race, recording, trace: completeTrialRecording(recording, race) };
}

const base = trial();
assert.equal(base.race.cars.length, 1);
assert.equal(base.trace.sectors.length, SECTOR_GATES.length);
assert.equal(base.trace.durationMs, Math.round(base.race.player.finishTime * 1000));
assert.deepEqual(base.recording.sectors.map(s => s.deltaMs), [null, null, null]);
const serialized = JSON.stringify(base.trace);
assert.deepEqual(decodeTrialTrace(serialized), base.trace);
assert.equal(decodeTrialTrace("26.317"), null, "legacy scalar best does not create a ghost");
assert.equal(decodeTrialTrace("{"), null);
assert.equal(decodeTrialTrace(JSON.stringify({ ...base.trace, profile: "other-course" })), null);
assert.equal(decodeTrialTrace(JSON.stringify({ ...base.trace, frames: base.trace.frames.slice(0, -1) })), null);
assert.equal(decodeTrialTrace(JSON.stringify({ ...base.trace, sectors: [1, 1, 1] })), null);
assert.equal(decodeTrialTrace(" ".repeat(260_000) + serialized), null);
assert.equal(ghostPoseAt(base.trace, -.05), null);
assert.equal(ghostPoseAt(base.trace, base.trace.durationMs / 1000 + .01), null);
assert.ok(Math.abs(ghostPoseAt(base.trace, base.trace.durationMs / 1000).s - TRACK_LENGTH) < .001);
assert.equal(ghostPoseAt(base.trace, 0).d, -1.8);
const middle = ghostPoseAt(base.trace, 12.5);
assert.ok(middle.s > 0 && middle.s < TRACK_LENGTH && Number.isFinite(middle.roll));

const repeat = trial(base.trace);
assert.deepEqual(repeat.trace, base.trace, "ghost reference does not affect the solo simulation");
assert.deepEqual(repeat.recording.sectors.map(s => s.deltaMs), [0, 0, 0]);
const delayed = trial(base.trace, 120);
assert.equal(delayed.trace.durationMs - base.trace.durationMs, 1000);
assert.deepEqual(delayed.recording.sectors.map(s => s.deltaMs), [1000, 1000, 1000]);
const ring = trial(null,0,2.8);
assert.equal(ring.race.timeBonus,1.5);
assert.equal(ring.trace.durationMs-ring.trace.scoreMs,1500);
assert.equal(ring.trace.scoreMs,Math.round(ring.race.player.finishTime*1000));
assert.deepEqual(decodeTrialTrace(JSON.stringify(ring.trace)),ring.trace);
const airFrame = ring.trace.frames.find(frame=>frame[6] && frame[5]>1);
assert.ok(airFrame);
assert.ok(ghostPoseAt(ring.trace,airFrame[0]/1000).airborne);
const unfinished = createRace({ opponents: 0, laps: 1 });
assert.equal(completeTrialRecording(startTrialRecording(unfinished), unfinished), null);
const tooLong = { ...base.recording, exceededLimit: true };
assert.equal(completeTrialRecording(tooLong, base.race), null);

const intervals = createFrameIntervals(4);
for (const frameMs of [16, 17, 20, 142, 18]) intervals.push(frameMs);
assert.deepEqual(intervals.snapshot(), { samples: 4, p50Ms: 18, p95Ms: 142, maxMs: 142, over33ms: 1 });
intervals.reset();
assert.equal(intervals.snapshot().samples, 0);

console.log(JSON.stringify({ status:"PASS", traceBytes:serialized.length, durationMs:base.trace.durationMs,
    gates:base.trace.sectors, repeatDeltaMs:[0,0,0], delayedDeltaMs:[1000,1000,1000], rawStallMs:142,
    ringScoreBonusMs:ring.trace.durationMs-ring.trace.scoreMs }));
