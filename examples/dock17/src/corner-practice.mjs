import { autoDrive, createRace, stepRace, TICK, TURN_ENTRIES, TURN_EXITS } from './simulation.mjs';

export function prepareCornerPractice() {
  const entry = TURN_ENTRIES[0], exit = TURN_EXITS[0];
  const course = Object.freeze({ entry, apex: (entry + exit) / 2, exit,
    finish: exit + 60, start: entry - 120 });
  const race = createRace({ opponents: 0, laps: 1 });
  // This warm-up is real simulation, including any road-pad/resource changes.
  for (let i = 0; race.player.s < course.start; i++) {
    if (i >= 120 * 30) throw new Error('Corner practice rolling start could not be prepared');
    stepRace(race, { ...autoDrive(race), boost: false });
  }
  return { course, snapshot: structuredClone(race) };
}

export function createCornerAttempt(prepared = prepareCornerPractice()) {
  const race = structuredClone(prepared.snapshot);
  return { race, course: prepared.course, startTime: race.time, result: null,
    exitSpeed: null, wallContactTicks: 0 };
}

export function cornerPracticeProgress(attempt) {
  const { race, course, result } = attempt;
  const distance = s => Math.max(0, s - race.player.s);
  return {
    finished: result !== null,
    elapsed: result?.elapsed ?? race.time - attempt.startTime,
    phase: result ? 'finished' : race.player.s < course.apex ? 'apex' : 'exit',
    distanceToApex: distance(course.apex),
    // After the apex the UI points to the exercise's visible finish marker.
    distanceToExit: distance(course.finish),
    exitSpeed: result?.exitSpeed ?? attempt.exitSpeed,
    wallContactTicks: attempt.wallContactTicks,
  };
}

export function stepCornerPractice(attempt, controls = {}) {
  if (attempt.result !== null || attempt.race.phase !== 'racing' || attempt.race.finished) {
    return cornerPracticeProgress(attempt);
  }
  const { race, course } = attempt;
  const oldS = race.player.s, oldSpeed = race.player.speed, oldTime = race.time;
  stepRace(race, controls);
  const player = race.player, travelled = player.s - oldS;
  if (player.hit === 1) attempt.wallContactTicks++;
  const fractionAt = s => (s - oldS) / travelled;
  if (attempt.exitSpeed === null && oldS < course.exit && player.s >= course.exit) {
    attempt.exitSpeed = oldSpeed + (player.speed - oldSpeed) * fractionAt(course.exit);
  }
  if (oldS < course.finish && player.s >= course.finish) {
    const finishTime = oldTime + TICK * fractionAt(course.finish);
    attempt.result = Object.freeze({ elapsed: finishTime - attempt.startTime,
      finishTime, exitSpeed: attempt.exitSpeed, wallContactTicks: attempt.wallContactTicks });
  }
  return cornerPracticeProgress(attempt);
}
