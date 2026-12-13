import assert from "node:assert/strict";
import { draftFactor } from "../src/slipstream.mjs";
import { createRace, stepRace, TRACK_LENGTH } from "../src/simulation.mjs";

const rider = (s,d=0,finished=false) => ({s,d,finished});
const value = (player,opponents,want,lap=100) => {
    assert.ok(Math.abs(draftFactor(player,opponents,lap)-want)<1e-12);
};
const p = rider(98);
value(p,[rider(103)],20/22); // seam and fractional strength
value(p,[rider(98)],0);
value(p,[rider(123)],0); // far boundary is excluded
value(p,[rider(101)],1); // near boundary is included
value(p,[rider(103,2)],0);
value(p,[rider(103,0,true)],0);
value(p,[rider(103,1.9),rider(108)],15/22); // choose strongest, not simply nearest
value(p,[p],0);
value(p,[rider(103)],0,0);

function measured(opponents,gap) {
    const race=createRace({opponents,laps:2});
    Object.assign(race.player,{s:TRACK_LENGTH-5,d:0,speed:40,boost:.3});
    if (opponents) Object.assign(race.cars[1],{s:race.player.s+gap,d:0,speed:40,grid:0});
    stepRace(race,{throttle:.5});
    return {signal:race.player.draft,energy:race.player.boost};
}
const solo=measured(0,6), behind=measured(1,6), far=measured(1,26);
assert.ok(behind.signal>.8 && behind.energy>solo.energy);
assert.deepEqual(far,solo);
assert.deepEqual(measured(1,6),behind);
console.log("PASS: 9 closed-track geometry cases, live recharge gain, outside-range equality, deterministic replay");
