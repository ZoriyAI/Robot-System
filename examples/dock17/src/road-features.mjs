import { COURSE_ID, COURSE_GAPS, COURSE_LOOPS, TURN_EXITS } from "./space-course.mjs";
import { segmentHitsPad } from "./pad-geometry.mjs";

const orbitalPads = [
  Object.freeze({id:"boost-dock",kind:"boost",s:109,d:-2.75,width:3.4,length:14}),
  Object.freeze({id:"cool-dock",kind:"cooling",s:403,d:2.75,width:3.4,length:14}),
  Object.freeze({id:"boost-orbit",kind:"boost",s:675,d:2.75,width:3.4,length:14}),
  Object.freeze({id:"cool-orbit",kind:"cooling",s:975,d:-2.75,width:3.4,length:14}),
];
const pads = COURSE_ID==='orbital'?orbitalPads:COURSE_ID==='relay'?[
 {id:"relay-charge",kind:"boost",s:78,d:2.75,width:3.4,length:14},
 {id:"relay-cooling",kind:"cooling",s:TURN_EXITS[0]+100,d:-2.75,width:3.4,length:14},
 {id:"relay-return-charge",kind:"boost",s:COURSE_LOOPS[0].endS+45,d:-2.75,width:3.4,length:14},
 {id:"relay-return-cooling",kind:"cooling",s:COURSE_LOOPS[0].endS+85,d:2.75,width:3.4,length:14}
]:[
 {id:"eclipse-charge",kind:"boost",s:25,d:2.75,width:3.4,length:14},
 {id:"eclipse-loop-cooling",kind:"cooling",s:COURSE_LOOPS[0].endS+30,d:-2.75,width:3.4,length:14},
 {id:"eclipse-leap-charge",kind:"boost",s:COURSE_GAPS[0].s-45,d:-2.75,width:3.4,length:14},
 {id:"eclipse-ridge-cooling",kind:"cooling",s:TURN_EXITS[1]+75,d:2.75,width:3.4,length:14}
];
export const ROAD_PADS=Object.freeze(pads.map(pad=>Object.freeze(pad)));

export function applyRoadPads(car, fromS, fromD, trackLength, tick) {
  // A fixed physics step cannot cross the seam and reach a pad on the next straight.
  const lap = Math.floor(fromS / trackLength);
  const lapStart = lap * trackLength;
  for (const [index, pad] of ROAD_PADS.entries()) {
    if (car.usedPads[index] === lap) continue;
    const startS = lapStart + pad.s - pad.length / 2;
    const endS = startS + pad.length;
    const dMin = pad.d - pad.width / 2;
    const dMax = dMin + pad.width;
    if (!segmentHitsPad(fromS, fromD, car.s, car.d, startS, endS, dMin, dMax)) continue;
    if (pad.kind === "boost") {
      car.speed = Math.min((car.boosting ? 88 : 70) * (car.bike?.topSpeed ?? 1), car.speed + 6);
      car.boost = Math.min(1, car.boost + .24);
    } else {
      car.heat = Math.max(0, car.heat - .45);
    }
    car.usedPads[index] = lap;
    car.padHits[pad.kind]++;
    car.lastPad = {id:pad.id, kind:pad.kind, lap:lap+1, tick};
  }
}
