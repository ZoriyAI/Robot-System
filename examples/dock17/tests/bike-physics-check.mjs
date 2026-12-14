import assert from 'node:assert/strict';
import {createRace,stepRace,normalizeBikeStats,BIKE_STAT_LIMITS,SPACE_RINGS,COURSE_GAPS} from '../src/simulation.mjs';
import {BIKE_CATALOG,UPGRADE_CATALOG,createProfile,getBikeStats} from '../src/garage-economy.mjs';
const baseline={topSpeed:1,thrust:1,grip:1,braking:1,boost:1,cooling:1};
assert.deepEqual(normalizeBikeStats(),baseline);
assert.deepEqual(normalizeBikeStats(null),baseline);
assert.deepEqual(normalizeBikeStats({thrust:Infinity,grip:NaN,braking:'1.1',boost:undefined,cooling:null}),baseline);
assert.deepEqual(normalizeBikeStats({thrust:500,grip:-4,braking:1.15,boost:0,cooling:1.3}),{topSpeed:1,thrust:1.6,grip:.8,braking:1.15,boost:.8,cooling:1.3});
assert.equal(BIKE_STAT_LIMITS.min,.8);assert.equal(BIKE_STAT_LIMITS.max,1.6);assert.equal(BIKE_STAT_LIMITS.topSpeedMax,1.2);
const upgraded=createRace({opponents:5,bike:{thrust:1.2,grip:1.2,braking:1.2,boost:1.2,cooling:1.2}});
assert.ok(upgraded.cars.slice(1).every(car=>JSON.stringify(car.bike)===JSON.stringify(baseline)));
// Real catalog fixtures: every single authored top-level part and the fully
// equipped bike must pass through unchanged, including values above old1.2.
const authoredExamples={};
for(const bike of BIKE_CATALOG){
 for(const selected of [...UPGRADE_CATALOG.map(part=>[part]),UPGRADE_CATALOG]){
  const profile=createProfile();profile.bikes[bike.id].owned=true;
  for(const part of selected)profile.bikes[bike.id].levels[part.id]=part.maxLevel;
  const stats=getBikeStats(profile,bike.id);assert.ok(stats);
  assert.deepEqual(createRace({opponents:0,bike:stats}).player.bike,stats);
  if(bike.id==='vector'&&selected.length===1)authoredExamples[selected[0].id]=stats[selected[0].id];
 }
}
assert.equal(authoredExamples.grip,1.335);assert.equal(authoredExamples.braking,1.34);assert.equal(authoredExamples.cooling,1.34);
const unchanged=createRace(),explicit=createRace({bike:baseline});
for(let i=0;i<120;i++){stepRace(unchanged,{throttle:1});stepRace(explicit,{throttle:1});}
assert.deepEqual(unchanged,explicit);
function pair(stat,control,initial={},ticks=60){
 const a=createRace({opponents:0}),b=createRace({opponents:0,bike:{[stat]:1.2}});
 for(const race of [a,b])Object.assign(race.player,{s:20,d:0,...initial});
 for(let tick=0;tick<ticks;tick++){stepRace(a,control);stepRace(b,control);}
 return[a.player,b.player];
}
assert.equal(normalizeBikeStats({topSpeed:9}).topSpeed,1.2);
assert.equal(normalizeBikeStats({topSpeed:-9}).topSpeed,.8);
assert.equal(normalizeBikeStats({topSpeed:Infinity}).topSpeed,1);
// Each existing velocity cap scales; no acceleration or rival tuning changes.
for(const [control,initial,cap] of [[{}, {},70],[{throttle:1,boost:true},{},88],[{}, {impulseTime:1},96]]){
 for(const topSpeed of [.8,1,1.1]){
  const r=createRace({opponents:1,bike:{topSpeed}});Object.assign(r.player,{s:20,d:0,speed:140,...initial});
  stepRace(r,control);assert.equal(r.player.speed,cap*topSpeed);assert.equal(r.cars[1].bike.topSpeed,1);
 }
}
const launch=createRace({opponents:0,bike:{topSpeed:1.1}});Object.assign(launch.player,{s:COURSE_GAPS[0].s-.01,d:0,speed:140});
stepRace(launch,{throttle:1,boost:true});assert.equal(launch.player.airborne,true);assert.equal(launch.player.speed,88*1.1);assert.ok(launch.player.flightSpeed<=88*1.1);
const ring=SPACE_RINGS[0],airRing=createRace({opponents:0,mode:'race',bike:{topSpeed:1.1}});
Object.assign(airRing.player,{s:ring.s-.1,d:ring.d,speed:140,flightSpeed:140,airborne:true,height:ring.height,worldY:3.6+ring.height});
stepRace(airRing,{throttle:1,boost:true});assert.equal(airRing.player.ringHits,1);assert.ok(airRing.player.speed<=96*1.1);assert.equal(airRing.player.flightSpeed,96*1.1);
const [baseThrust,thrust]=pair('thrust',{throttle:1});assert.ok(thrust.speed>baseThrust.speed);
const [baseGrip,grip]=pair('grip',{throttle:1,steer:1,boost:true},{speed:80,steer:1},1);assert.ok(grip.heading>baseGrip.heading);
const [baseBrake,brake]=pair('braking',{brake:.5},{speed:40});assert.ok(brake.speed<baseBrake.speed);
const [baseBoost,boost]=pair('boost',{throttle:1,boost:true});assert.ok(boost.speed>baseBoost.speed);assert.equal(boost.heat,baseBoost.heat);
const [baseCooling,cooling]=pair('cooling',{}, {heat:.8});assert.ok(cooling.heat<baseCooling.heat);
// Isolated flat full-drive bench: hold the geometry sample fixed so bends,
// jumps and AI do not turn a cruise comparison into a different experiment.
const cruise={};
for(const id of ['iskra','manta']){
 const stats=BIKE_CATALOG.find(bike=>bike.id===id).baseStats,r=createRace({opponents:0,bike:stats});r.player.speed=60;
 for(let i=0;i<120*20;i++){Object.assign(r.player,{s:20,d:0,heading:0});stepRace(r,{throttle:1});}
 cruise[id]={speed:r.player.speed,cap:70*r.player.bike.topSpeed};
}
assert.ok(cruise.manta.speed>cruise.iskra.speed+1);
console.log(JSON.stringify({status:'PASS',authoredExamples,flatFullDriveCruise:cruise,checks:['safe finite bounds','real catalog max upgrades unclipped','player-only stats','baseline exact equivalence','topSpeed ground/boost/impulse/air caps','thrust','grip','braking','boost','cooling']}));
