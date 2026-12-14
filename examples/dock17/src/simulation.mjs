/** Dock-17 original arcade simulation. Units: metres, seconds, radians.
 * Source investigation baseline: Dock17-Closed-Centerline.candidate.json.
 * Source XY maps to world (x,0,-y), +Y up; local vehicle +Z is front.
 * All evolution occurs at TICK. Host owns countdown, pause, and rendering.
 */
import { applyRoadPads, ROAD_PADS } from "./road-features.mjs";
import { draftFactor } from "./slipstream.mjs";

export const TICK = 1 / 120;
import { sampleTrack, TRACK_LENGTH, TURN_ENTRIES, SECTOR_GATES, SPACE_RINGS, COURSE_GAPS } from './space-course.mjs';
export { sampleTrack, TRACK_LENGTH, TURN_ENTRIES, TURN_EXITS, SECTOR_GATES, nextTurnDistance, COURSE_ID, COURSE_CATALOG, createCourse, COURSE_VERSION, SPACE_RINGS, COURSE_GAPS, COURSE_LOOP, COURSE_LOOPS } from './space-course.mjs';
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
const wrap=s=>((s%TRACK_LENGTH)+TRACK_LENGTH)%TRACK_LENGTH;
const rivalLevels = {
  rookie: { top:54, corner:23, power:.88, boost:false },
  standard: { top:65, corner:27, power:1, boost:true },
  expert: { top:69, corner:28.5, power:1.075, boost:true },
};
export const BIKE_STAT_LIMITS=Object.freeze({min:.8,max:1.6,topSpeedMax:1.2});
export function normalizeBikeStats(bike={}) {
  return Object.freeze(Object.fromEntries(['topSpeed','thrust','grip','braking','boost','cooling'].map(key=>{
    const value=bike?.[key];
    return [key,typeof value==='number'&&Number.isFinite(value)?clamp(value,BIKE_STAT_LIMITS.min,key==='topSpeed'?BIKE_STAT_LIMITS.topSpeedMax:BIKE_STAT_LIMITS.max):1];
  })));
}
const baselineBike=normalizeBikeStats();
const rivalLanes = [1.8,-1.8,.6,-.6,3.1,-3.1,0];

export function createRace({opponents=3,laps=2,seed=17,difficulty="standard",mode=opponents===0?"timeTrial":"race",bike={}}={}) {
  let rng=seed>>>0;
  const random=()=>{ rng=(Math.imul(rng,1664525)+1013904223)>>>0; return rng/4294967296; };
  const colors=['#54eeff','#ff6d8c','#ffdc69','#b398ff','#6bffab'];
  const cars=Array.from({length:clamp(Math.floor(opponents),0,7)+1},(_,i)=>({
    bike:i===0?normalizeBikeStats(bike):baselineBike,
    id:i===0?'player':`rival-${i}`,name:i===0?'YOU':['NOVA','KESTREL','ION','LYRA','FLUX','ECHO','RIFT'][i-1],
    s:0,d:i===0?-1.8:(i%2?1.8:-1.8),speed:0,heat:0,boost:1,heading:0,lap:1,
    finished:false,finishTime:null,color:colors[i%colors.length],hit:0,boosting:false,sector:1,
    steer:0,roll:0,gates:0,bestLap:null,lastLapTime:0,skill:.88+random()*.1,grid:i*3.4,
    impulseTime:0,airborne:false,airPitch:0,height:0,verticalSpeed:0,worldY:0,flightSpeed:0,jumps:0,landings:0,recoveries:0,
    usedRings:Array(SPACE_RINGS.length).fill(-1),ringHits:0,timeBonus:0,lastRing:null,
    usedPads:Array(ROAD_PADS.length).fill(-1),padHits:{boost:0,cooling:0},lastPad:null,draft:0
  }));
  const rivalLevel = Object.hasOwn(rivalLevels,difficulty) ? difficulty : "standard";
  return {player:cars[0],cars,rivalLevel,mode,ringHits:0,timeBonus:0,lastRing:null,lapTarget:Math.max(1,Math.floor(laps)),time:0,tick:0,phase:'racing',position:1,
    finished:false,results:[]};
}
// Tire authority grows from rest and is capped by lateral acceleration at speed.
// This remains an arcade model: the shared driver uses the same steering envelope.
const yawRate = (speed,grip=1) => Math.min(speed * .16, .65 + Math.min(speed,65)*.022, 38 * grip / Math.max(speed,1));
function driver(car, lane=0, tuning=rivalLevels.standard) {
  let desired=tuning.top;
  // Brake before a tight arc, accounting for available deceleration.
  for(let ahead=0;ahead<=150;ahead+=5) {
    if(Math.abs(sampleTrack(car.s+ahead).curvature)>.001) {
      // The safe approach speed grows with distance, so later samples cannot lower it further.
      desired=Math.min(desired,Math.sqrt(tuning.corner*tuning.corner+2*26*ahead));
      break;
    }
  }
  const tr=sampleTrack(car.s), gain=Math.max(.05,yawRate(car.speed,car.bike.grip));
  const steer=clamp((tr.curvature*car.speed-car.heading*3.8-(car.d-lane)*.18)/gain,-1,1);
  return {steer,throttle:car.speed<desired?1:.1,brake:car.speed>desired+1?clamp((car.speed-desired)*.24,0,1):0,
    boost:tuning.boost&&desired>60&&car.speed>35&&car.boost>.3&&Math.abs(car.d-lane)<2};
}
function passingLine(car, grid, preferred) {
  if(car.speed<8)return preferred;
  const candidates=grid.filter(racer=>racer!==car&&!racer.finished&&Math.abs(racer.s-car.s)<25);
  const blocked=candidates.some(racer=>racer.s>=car.s&&Math.abs(racer.d-car.d)<1.25);
  if(!blocked)return preferred;
  const edge=sampleTrack(car.s).halfWidth-1.9;
  const sideChoices=[-1,1].map(side=>clamp(car.d+side*2.5,-edge,edge));
  const space=lane=>Math.min(...candidates.map(racer=>Math.abs(lane-racer.d)));
  return space(sideChoices[0])>=space(sideChoices[1]) ? sideChoices[0] : sideChoices[1];
}
/** Deterministic QA driver, returning ordinary human control inputs. */
export function autoDrive(race, lane=0) { return driver(race.player, lane); }
function advance(car,control,race) {
  const steer=clamp(Number(control.steer)||0,-1,1), throttle=clamp(Number(control.throttle)||0,0,1), brake=clamp(Number(control.brake)||0,0,1);
  const tr=sampleTrack(car.s), oldS=car.s, oldD=car.d, bike=car.bike;
  // A short rack travel makes digital taps controllable without adding frame-time
  // dependence. Countersteer crosses centre faster than initial turn-in.
  const rackRate = car.steer * steer < 0 ? 12 : 8;
  car.steer += clamp(steer-car.steer,-rackRate*TICK,rackRate*TICK);
  car.hit=Math.max(0,car.hit-TICK*2);
  car.impulseTime=Math.max(0,car.impulseTime-TICK);
  car.boosting=!!control.boost&&throttle>.1&&brake===0&&car.boost>0&&car.heat<.98;
  const recharge=.065+.055*car.draft;
  car.boost=clamp(car.boost+(car.boosting?-.22:recharge)*TICK,0,1);
  car.heat=clamp(car.heat+(car.boosting?.36:-.22*bike.cooling)*TICK,0,1);
  const acceleration=(brake>0?0:throttle)*(car.boosting?24*bike.thrust+16*bike.boost:24*bike.thrust)-brake*43*bike.braking-1.4-car.speed*car.speed*.0048-(car.airborne?0:9.8*tr.ty);
  car.speed=clamp(car.speed+acceleration*TICK,0,(car.boosting?88:car.impulseTime>0?96:70)*bike.topSpeed);
  const maxYaw = yawRate(car.speed,bike.grip);
  const steeringAuthority = maxYaw * (car.airborne?.25:1);
  let yaw = car.steer * steeringAuthority;
  if (control.assistSteering) {
    // Let the rider hold either lane. Near neutral, bleed off the heading
    // error so a brief correction does not keep pushing toward the barrier.
    const support = Math.max(0, 1 - Math.abs(steer) / .22);
    // Neutral support shares the rider's airborne authority; it must not
    // bypass the quarter-strength steering envelope when the stick is released.
    const limit = .65 * steeringAuthority;
    yaw = clamp(yaw - clamp(car.heading * 4, -limit, limit) * support, -steeringAuthority, steeringAuthority);
  }
  car.heading=clamp(car.heading+(yaw-tr.curvature*car.speed)*TICK,-1.05,1.05);
  car.d+=Math.sin(car.heading)*car.speed*TICK;
  // Frenet metric accounts for a lane's arc radius; heading is relative to tangent.
  car.s+=Math.max(0,Math.cos(car.heading)*(car.airborne?car.flightSpeed:car.speed)*TICK/((1-tr.curvature*car.d)*(car.airborne?1:tr.metric)));
  const oldHeight=car.height,lapBase=Math.floor(oldS/TRACK_LENGTH)*TRACK_LENGTH,gap=COURSE_GAPS[0];
  if(!car.airborne&&oldS<lapBase+gap.s&&car.s>=lapBase+gap.s){
    const lip=sampleTrack(gap.s-1e-5);
    car.airborne=true;car.jumps++;car.worldY=lip.y;
    car.verticalSpeed=car.speed*lip.ty;car.flightSpeed=car.speed*Math.cos(lip.pitch);
  }
  if(car.airborne){
    // Rider attitude trim is independent of the ballistic trajectory. Releasing
    // the stick recentres gradually; neither direction supplies lift or thrust.
    const pitch=clamp(Number(control.pitch)||0,-1,1), target=pitch*.42;
    car.airPitch+=clamp(target-car.airPitch,-1.4*TICK,1.4*TICK);
    car.worldY+=car.verticalSpeed*TICK-13*TICK*TICK;car.verticalSpeed-=26*TICK;
    const deck=sampleTrack(car.s);car.height=car.worldY-deck.y;
    const descendingThroughSurface=car.verticalSpeed<=0&&car.worldY<=deck.y;
    const deckSupportsRider=!deck.deckGap&&Math.abs(car.d)<=deck.halfWidth-.7;
    // A landing needs support at the downward surface crossing. A rider that
    // misses the deck or reaches its front face from below must retry, rather
    // than snapping sideways/upwards onto the landing platform.
    if(descendingThroughSurface&&deckSupportsRider&&oldHeight>=0){
      car.airborne=false;car.height=0;car.verticalSpeed=0;car.landings++;
      const trimPenalty=clamp((Math.abs(car.airPitch)-.22)/.20,0,1)*.06;
      car.speed=Math.min(car.speed,car.flightSpeed)*(1-trimPenalty);
      car.airPitch=0;car.worldY=deck.y;
    }else if((!deck.deckGap&&descendingThroughSurface)||(deck.deckGap&&car.worldY<deck.y-2)){
      // A stopped, aligned rider has time to read the recovery cue and a full run-up to try again.
      car.s=lapBase+gap.recoveryS;car.speed=0;car.d=0;car.heading=0;car.height=0;
      car.airborne=false;car.airPitch=0;car.verticalSpeed=0;car.recoveries++;car.hit=1;car.worldY=sampleTrack(car.s).y;
    }
  }else {car.airPitch=0;car.height=0;car.worldY=sampleTrack(car.s).y;}
  applySpaceRings(car,oldS,oldD,oldHeight,race);
  const next=sampleTrack(car.s), edge=next.halfWidth-.7;
  if(!car.airborne&&Math.abs(car.d)>edge) {
    const side=Math.sign(car.d); car.d=side*edge;
    car.speed*=Math.exp(-3.5*TICK); car.heading-=side*.06; car.hit=1;
  }
  if(!car.airborne&&!next.deckGap)applyRoadPads(car,oldS,oldD,TRACK_LENGTH,race.tick);
  car.roll+=(clamp(-car.steer*.44,-.5,.5)-car.roll)*Math.min(1,8*TICK);
  const oldLap=Math.floor(oldS/TRACK_LENGTH), newLap=Math.floor(car.s/TRACK_LENGTH);
  if(newLap>oldLap) { const duration=race.time-car.lastLapTime; car.bestLap=car.bestLap===null?duration:Math.min(car.bestLap,duration); car.lastLapTime=race.time; }
  car.lap=Math.min(race.lapTarget,newLap+1);
  const p=wrap(car.s);
  car.sector=1+SECTOR_GATES.filter(g=>p>=g).length; car.gates=newLap*SECTOR_GATES.length+car.sector-1;
  if(car.s>=race.lapTarget*TRACK_LENGTH) {
    const fraction=(race.lapTarget*TRACK_LENGTH-oldS)/(car.s-oldS);
    car.rawFinishTime=race.time-TICK+TICK*fraction;
    car.finishTime=Math.max(.001,car.rawFinishTime-car.timeBonus); car.s=race.lapTarget*TRACK_LENGTH;
    car.finished=true; car.boosting=false;
  }
}
function applySpaceRings(car,oldS,oldD,oldHeight,race){
  for(const [i,ring] of SPACE_RINGS.entries()){
    const lap=Math.floor(oldS/TRACK_LENGTH),crossing=lap*TRACK_LENGTH+ring.s;
    if(car.usedRings[i]===lap||oldS>=crossing||car.s<crossing)continue;
    const f=(crossing-oldS)/(car.s-oldS),lane=oldD+(car.d-oldD)*f,height=oldHeight+(car.height-oldHeight)*f;
    if(Math.hypot(lane-ring.d,height-ring.height)>ring.radius)continue;
    car.usedRings[i]=lap;car.ringHits++;
    const trial=race.mode==='timeTrial';
    if(trial)car.timeBonus+=ring.timeBonus;
    else {car.impulseTime=1;car.speed=Math.min(96*car.bike.topSpeed,car.speed+ring.impulse);if(car.airborne)car.flightSpeed=Math.min(96*car.bike.topSpeed,car.flightSpeed+ring.impulse);}
    car.lastRing={id:ring.id,lap:lap+1,tick:race.tick,kind:trial?'time':'impulse',value:trial?ring.timeBonus:ring.impulse};
    if(car===race.player){race.ringHits=car.ringHits;race.timeBonus=car.timeBonus;race.lastRing=car.lastRing;}
  }
}
export function stepRace(race, controls={}) {
  if(race.phase!=='racing'||race.finished) return race;
  race.tick++; race.time=race.tick*TICK;
  // Evaluate all wakes before moving any rider, so iteration order gives no advantage.
  for(const car of race.cars) {
    car.draft=car.finished||car.speed<16?0:draftFactor(car,race.cars.filter(other=>other.airborne===car.airborne&&Math.abs(other.worldY-car.worldY)<3),TRACK_LENGTH);
  }
  const grid=race.cars;
  const tuning=rivalLevels[race.rivalLevel] ?? rivalLevels.standard;
  const decisions=grid.map((car,i)=>{
    // Grid launch delays are real waiting, not changes to travelled distance.
    if(car.finished||(i>0&&race.time<car.grid/12))return null;
    if(i===0)return controls;
    const lane=passingLine(car,grid,rivalLanes[i-1]);
    const input=driver(car,lane,tuning);
    input.throttle=Math.min(1,input.throttle*car.skill*tuning.power);
    return input;
  });
  for(let i=0;i<grid.length;i++) {
    if(decisions[i])advance(grid[i],decisions[i],race);
  }
  const ranked=[...race.cars].sort((a,b)=> a.finished&&b.finished?a.finishTime-b.finishTime:a.finished?-1:b.finished?1:b.s-a.s);
  race.position=ranked.indexOf(race.player)+1;
  race.results=ranked.map((car,i)=>({id:car.id,name:car.name,position:i+1,finishTime:car.finishTime,finished:car.finished}));
  if(race.player.finished) { race.finished=true; race.phase='finished'; }
  return race;
}
