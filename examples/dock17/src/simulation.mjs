/** Dock-17 original arcade simulation. Units: metres, seconds, radians.
 * Source investigation baseline: Dock17-Closed-Centerline.candidate.json.
 * Source XY maps to world (x,0,-y), +Y up; local vehicle +Z is front.
 * All evolution occurs at TICK. Host owns countdown, pause, and rendering.
 */
import { applyRoadPads, ROAD_PADS } from "./road-features.mjs";
import { draftFactor } from "./slipstream.mjs";

export const TICK = 1 / 120;
const R = 40, ARC = Math.PI * R / 2;
export const TRACK_LENGTH = 900 + 4 * ARC;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const wrap = s => ((s % TRACK_LENGTH) + TRACK_LENGTH) % TRACK_LENGTH;
const smooth = t => { t = clamp(t, 0, 1); return t*t*(3-2*t); };
const definitions = [[250,0],[ARC,5],[200,0],[ARC,6],[250,0],[ARC,4],[200,0],[ARC,5]];
let x = 0, z = 0, heading = 0, start = 0;
const segments = definitions.map(([length, bank], i) => {
  const curved = i % 2 === 1, k = curved ? -1/R : 0;
  const seg = {start, length, x, z, heading, k, bank:bank*Math.PI/180, width:curved?6:7};
  if (k) { x += (Math.sin(heading+k*length)-Math.sin(heading))/k; z += (Math.cos(heading)-Math.cos(heading+k*length))/k; }
  else { x += Math.cos(heading)*length; z += Math.sin(heading)*length; }
  heading += k*length; start += length; return seg;
});
export const TURN_ENTRIES = Object.freeze(segments.filter(segment => segment.k).map(segment => segment.start));

export function nextTurnDistance(s) {
  const localS = wrap(s);
  const next = TURN_ENTRIES.find(entry => entry >= localS);
  return (next ?? TURN_ENTRIES[0] + TRACK_LENGTH) - localS;
}
/** Right normal for +X travel is +Z. Width/bank blend over 18 m at joins. */
export function sampleTrack(s) {
  s = wrap(s);
  let i = segments.findIndex(a => s < a.start + a.length);
  if (i < 0) i = 7;
  const a = segments[i], u = s-a.start, h = a.heading+a.k*u;
  const px = a.k ? a.x+(Math.sin(h)-Math.sin(a.heading))/a.k : a.x+Math.cos(h)*u;
  const pz = a.k ? a.z+(Math.cos(a.heading)-Math.cos(h))/a.k : a.z+Math.sin(h)*u;
  let halfWidth=a.width, bank=a.bank;
  const blend=18;
  if (u < blend/2) {
    const prev=segments[(i+7)%8], t=smooth((u+blend/2)/blend);
    halfWidth=prev.width+(a.width-prev.width)*t; bank=prev.bank+(a.bank-prev.bank)*t;
  } else if (a.length-u < blend/2) {
    const next=segments[(i+1)%8], t=smooth((u-a.length+blend/2)/blend);
    halfWidth=a.width+(next.width-a.width)*t; bank=a.bank+(next.bank-a.bank)*t;
  }
  return {x:px,y:0,z:pz,tx:Math.cos(h),tz:Math.sin(h),nx:-Math.sin(h),nz:Math.cos(h),halfWidth,curvature:a.k,bank};
}
export function createRace({opponents=3,laps=2,seed=17}={}) {
  let rng=seed>>>0;
  const random=()=>{ rng=(Math.imul(rng,1664525)+1013904223)>>>0; return rng/4294967296; };
  const colors=['#54eeff','#ff6d8c','#ffdc69','#b398ff','#6bffab'];
  const cars=Array.from({length:clamp(Math.floor(opponents),0,7)+1},(_,i)=>({
    id:i===0?'player':`rival-${i}`,name:i===0?'YOU':['NOVA','KESTREL','ION','LYRA','FLUX','ECHO','RIFT'][i-1],
    s:0,d:i===0?-1.8:(i%2?1.8:-1.8),speed:0,heat:0,boost:1,heading:0,lap:1,
    finished:false,finishTime:null,color:colors[i%colors.length],hit:0,boosting:false,sector:1,
    steer:0,roll:0,gates:0,bestLap:null,lastLapTime:0,skill:.88+random()*.1,grid:i*3.4,
    usedPads:Array(ROAD_PADS.length).fill(-1),padHits:{boost:0,cooling:0},lastPad:null,draft:0
  }));
  return {player:cars[0],cars,lapTarget:Math.max(1,Math.floor(laps)),time:0,tick:0,phase:'racing',position:1,finished:false,results:[]};
}
const yawRate = speed => .65 + Math.min(speed,65)*.022;
function driver(car, lane=0) {
  let desired=65;
  // Brake before a tight arc, accounting for available deceleration.
  for(let ahead=0;ahead<=150;ahead+=5) {
    const k=Math.abs(sampleTrack(car.s+ahead).curvature);
    if(k>.001) desired=Math.min(desired,Math.sqrt(27*27+2*26*ahead));
  }
  const tr=sampleTrack(car.s), gain=yawRate(car.speed);
  const steer=clamp((tr.curvature*car.speed-car.heading*3.8-(car.d-lane)*.18)/gain,-1,1);
  return {steer,throttle:car.speed<desired?1:.1,brake:car.speed>desired+1?clamp((car.speed-desired)*.24,0,1):0,
    boost:desired>60&&car.speed>35&&car.boost>.3&&Math.abs(car.d-lane)<2};
}
/** Deterministic QA driver, returning ordinary human control inputs. */
export function autoDrive(race, lane=0) { return driver(race.player, lane); }
function advance(car,control,race) {
  const steer=clamp(Number(control.steer)||0,-1,1), throttle=clamp(Number(control.throttle)||0,0,1), brake=clamp(Number(control.brake)||0,0,1);
  const tr=sampleTrack(car.s), oldS=car.s, oldD=car.d;
  car.steer=steer; car.hit=Math.max(0,car.hit-TICK*2);
  car.boosting=!!control.boost&&throttle>.1&&car.boost>0&&car.heat<.98;
  const recharge=.065+.055*car.draft;
  car.boost=clamp(car.boost+(car.boosting?-.22:recharge)*TICK,0,1);
  car.heat=clamp(car.heat+(car.boosting?.36:-.22)*TICK,0,1);
  const acceleration=throttle*(car.boosting?40:24)-brake*43-1.4-car.speed*car.speed*.0048;
  car.speed=clamp(car.speed+acceleration*TICK,0,car.boosting?88:70);
  car.heading=clamp(car.heading+(steer*yawRate(car.speed)-tr.curvature*car.speed)*TICK,-1.05,1.05);
  car.d+=Math.sin(car.heading)*car.speed*TICK;
  // Frenet metric accounts for a lane's arc radius; heading is relative to tangent.
  car.s+=Math.max(0,Math.cos(car.heading)*car.speed*TICK/(1-tr.curvature*car.d));
  const next=sampleTrack(car.s), edge=next.halfWidth-.7;
  if(Math.abs(car.d)>edge) {
    const side=Math.sign(car.d); car.d=side*edge;
    car.speed*=Math.exp(-3.5*TICK); car.heading-=side*.06; car.hit=1;
  }
  applyRoadPads(car, oldS, oldD, TRACK_LENGTH, race.tick);
  car.roll+=(clamp(-steer*.44,-.5,.5)-car.roll)*Math.min(1,8*TICK);
  const oldLap=Math.floor(oldS/TRACK_LENGTH), newLap=Math.floor(car.s/TRACK_LENGTH);
  if(newLap>oldLap) { const duration=race.time-car.lastLapTime; car.bestLap=car.bestLap===null?duration:Math.min(car.bestLap,duration); car.lastLapTime=race.time; }
  car.lap=Math.min(race.lapTarget,newLap+1);
  const p=wrap(car.s), gates=[segments[2].start,segments[4].start,segments[6].start];
  car.sector=1+gates.filter(g=>p>=g).length; car.gates=newLap*3+car.sector-1;
  if(car.s>=race.lapTarget*TRACK_LENGTH) {
    const fraction=(race.lapTarget*TRACK_LENGTH-oldS)/(car.s-oldS);
    car.finishTime=race.time-TICK+TICK*fraction; car.s=race.lapTarget*TRACK_LENGTH;
    car.finished=true; car.boosting=false;
  }
}
export function stepRace(race, controls={}) {
  if(race.phase!=='racing'||race.finished) return race;
  race.tick++; race.time=race.tick*TICK;
  // Evaluate all wakes before moving any rider, so iteration order gives no advantage.
  for(const car of race.cars) {
    car.draft=car.finished||car.speed<16?0:draftFactor(car,race.cars,TRACK_LENGTH);
  }
  for(let i=0;i<race.cars.length;i++) {
    const car=race.cars[i]; if(car.finished) continue;
    // Grid launch delays are real waiting, not changes to travelled distance.
    if(i && race.time<car.grid/12) continue;
    const input=i===0?controls:driver(car,Math.sin(i*2.7)*1.6);
    if(i) input.throttle*=car.skill;
    advance(car,input,race);
  }
  const ranked=[...race.cars].sort((a,b)=> a.finished&&b.finished?a.finishTime-b.finishTime:a.finished?-1:b.finished?1:b.s-a.s);
  race.position=ranked.indexOf(race.player)+1;
  race.results=ranked.map((car,i)=>({id:car.id,name:car.name,position:i+1,finishTime:car.finishTime,finished:car.finished}));
  if(race.player.finished) { race.finished=true; race.phase='finished'; }
  return race;
}
