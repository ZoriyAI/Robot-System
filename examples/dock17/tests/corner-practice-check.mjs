import assert from 'node:assert/strict';
import { autoDrive, createRace, sampleTrack, stepRace, TICK, TURN_ENTRIES } from '../src/simulation.mjs';
import { prepareCornerPractice, createCornerAttempt, stepCornerPractice, cornerPracticeProgress } from '../src/corner-practice.mjs';

const checks = [];
const check = (name, run) => { run(); checks.push(name); };
const prepared = prepareCornerPractice();
const run = attempt => {
  for (let i = 0; i < 120 * 60 && attempt.result === null; i++) {
    stepCornerPractice(attempt, autoDrive(attempt.race));
  }
  assert.notEqual(attempt.result, null);
  return attempt;
};

check('rolling snapshot equals a continuous run including resource and pad state', () => {
  const reference = createRace({ opponents: 0, laps: 1 });
  while (reference.player.s < prepared.course.start) {
    stepRace(reference, { ...autoDrive(reference), boost: false });
  }
  assert.deepEqual(prepared.snapshot, reference);
  const attempt = createCornerAttempt(prepared);
  assert.equal(attempt.race.player, attempt.race.cars[0]);
  assert.ok(attempt.race.player.speed > 0);
  assert.equal(attempt.result, null);
  const command = { throttle: 1, steer: -.2, boost: true };
  stepRace(reference, command);
  stepCornerPractice(attempt, command);
  assert.deepEqual(attempt.race, reference);
});

check('course follows source curvature with an apex and a separate finish straight', () => {
  assert.equal(prepared.course.entry, TURN_ENTRIES[0]);
  assert.notEqual(sampleTrack(prepared.course.exit - 1e-7).curvature, 0);
  assert.equal(sampleTrack(prepared.course.exit + 1e-7).curvature, 0);
  assert.equal(prepared.course.apex, (prepared.course.entry + prepared.course.exit) / 2);
  assert.equal(prepared.course.finish - prepared.course.exit, 60);
});

check('retries are independent, deterministic and do not mutate the prepared snapshot', () => {
  const before = structuredClone(prepared.snapshot);
  const a = run(createCornerAttempt(prepared)), b = run(createCornerAttempt(prepared));
  assert.deepEqual(a.result, b.result);
  assert.deepEqual(a.race, b.race);
  assert.deepEqual(prepared.snapshot, before);
  a.race.player.usedPads[0] = 100;
  assert.notEqual(a.race.player.usedPads[0], b.race.player.usedPads[0]);
});

check('finish time and curve exit speed use their distinct sub-tick crossings', () => {
  const a = createCornerAttempt(prepared), reference = structuredClone(a.race);
  let expectedExit = null, expectedFinish = null;
  while (a.result === null) {
    const command = autoDrive(reference), old = structuredClone(reference);
    stepRace(reference, command);
    const from = old.player, to = reference.player;
    const fraction = s => (s - from.s) / (to.s - from.s);
    if (from.s < a.course.exit && to.s >= a.course.exit) {
      expectedExit = from.speed + (to.speed - from.speed) * fraction(a.course.exit);
    }
    if (from.s < a.course.finish && to.s >= a.course.finish) {
      expectedFinish = old.time + TICK * fraction(a.course.finish) - a.startTime;
    }
    stepCornerPractice(a, command);
    assert.deepEqual(a.race, reference);
    const p = cornerPracticeProgress(a);
    assert.ok(Number.isFinite(p.distanceToApex) && p.distanceToApex >= 0);
    assert.ok(Number.isFinite(p.distanceToExit) && p.distanceToExit >= 0);
  }
  assert.equal(a.result.elapsed, expectedFinish);
  assert.equal(a.result.exitSpeed, expectedExit);
  assert.notEqual(a.result.exitSpeed, a.race.player.speed);
  assert.equal(cornerPracticeProgress(a).distanceToExit, 0);
});

check('pause and completed attempts consume no ticks; idle input cannot invent progress', () => {
  const a = createCornerAttempt(prepared);
  a.race.phase = 'paused';
  const paused = structuredClone(a);
  stepCornerPractice(a, { throttle: 1 });
  assert.deepEqual(a, paused);
  const done = run(createCornerAttempt(prepared));
  const snapshot = structuredClone(done);
  stepCornerPractice(done, { throttle: 1, boost: true });
  assert.deepEqual(done, snapshot);
  const idle = createCornerAttempt(prepared);
  for (let i = 0; i < 120 * 30; i++) stepCornerPractice(idle, { brake: 1 });
  assert.equal(idle.result, null);
  assert.equal(idle.race.player.speed, 0);
});

check('actual wall-contact ticks are counted, not the lingering visual hit decay', () => {
  const a = createCornerAttempt(prepared);
  for (let i = 0; i < 200; i++) stepCornerPractice(a, { steer: 1, throttle: 1 });
  assert.ok(a.wallContactTicks > 0);
  const before = a.wallContactTicks;
  for (let i = 0; i < 5; i++) stepCornerPractice(a, { steer: -1, brake: 1 });
  assert.ok(a.wallContactTicks >= before);
  assert.ok(a.wallContactTicks <= before + 5);
});

console.log(JSON.stringify({ status: 'PASS', checks }, null, 2));
