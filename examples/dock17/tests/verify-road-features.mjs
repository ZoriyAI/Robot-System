import assert from "node:assert/strict";
import { ROAD_PADS } from "../src/road-features.mjs";
import { createRace, nextTurnDistance, sampleTrack, stepRace, TRACK_LENGTH } from "../src/simulation.mjs";
import { brakingCue } from "../src/braking-cue.mjs";
import { segmentHitsPad } from "../src/pad-geometry.mjs";

const [boost,cooling] = ROAD_PADS;
const start = (pad) => pad.s - pad.length/2;

function pass(race, pad, { lap=0, offset=0, sOffset=-.2, speed=49, heat=.80, charge=.31 }={}) {
    const car = race.player;
    Object.assign(car,{s:lap*TRACK_LENGTH+start(pad)+sOffset,d:pad.d+offset,speed,heat,boost:charge,heading:0});
    stepRace(race);
    return car;
}

const race = createRace({opponents:0,laps:3});
assert.equal(pass(race,boost,{offset:1.71}).padHits.boost,0);
const player=pass(race,boost);
assert.equal(player.padHits.boost,1);
assert.equal(player.lastPad.id,boost.id);
assert.equal(player.lastPad.lap,1);
assert.ok(player.speed>54.5 && player.speed<55);
assert.ok(player.boost>.55 && player.boost<.552);
assert.equal(pass(race,boost,{sOffset:4}).padHits.boost,1);
assert.equal(pass(race,boost,{speed:0}).padHits.boost,1);
assert.equal(pass(race,boost,{lap:1}).lastPad.lap,2);
assert.equal(player.padHits.boost,2);
assert.equal(pass(race,cooling,{lap:1}).padHits.cooling,1);
assert.equal(player.lastPad.kind,"cooling");
assert.ok(player.heat>.34 && player.heat<.35);
assert.equal(pass(race,cooling,{lap:1,sOffset:5}).padHits.cooling,1);
assert.ok(sampleTrack(boost.s).curvature===0 && sampleTrack(cooling.s).curvature===0);
assert.ok(nextTurnDistance(249)<2 && nextTurnDistance(TRACK_LENGTH)===250);
assert.equal(brakingCue(50,40),true);
assert.equal(brakingCue(50,80),false);
assert.equal(segmentHitsPad(16,3,22,0,10,20,-1,1),false);
console.log("PASS: fast crossing, lateral miss, stationary and repeat scoring, next lap, cooling, turn cue");
