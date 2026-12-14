import assert from 'node:assert/strict';
import {createRace,stepRace,autoDrive,sampleTrack,TRACK_LENGTH,COURSE_LOOP,SPACE_RINGS,TICK} from '../src/simulation.mjs';
const checks=[];
function check(name,fn){fn();checks.push(name);}
check('continuous closed 3D frame and true inverted loop',()=>{
 const norm=(p,prefix)=>Math.hypot(p[prefix+'x'],p[prefix+'y'],p[prefix+'z']);
 const dot=(p,a,b)=>p[a+'x']*p[b+'x']+p[a+'y']*p[b+'y']+p[a+'z']*p[b+'z'];
 for(let s=0;s<TRACK_LENGTH;s+=.125){
  const p=sampleTrack(s),q=sampleTrack(s+.001);
  assert.ok(Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z)<.0012);
  for(const prefix of ['t','n','u'])assert.ok(Math.abs(norm(p,prefix)-1)<1e-10);
  for(const [a,b] of [['t','n'],['t','u'],['n','u']])assert.ok(Math.abs(dot(p,a,b))<1e-10);
 }
 const p=sampleTrack(COURSE_LOOP.s+22*Math.PI);
 assert.ok(p.uy<-.999&&p.y>43.99);
 assert.ok(sampleTrack(COURSE_LOOP.s+11*Math.PI).ty>.999);
 assert.ok(sampleTrack(COURSE_LOOP.s+33*Math.PI).ty<-.999);
 const a=sampleTrack(0),b=sampleTrack(TRACK_LENGTH-1e-6);
 assert.ok(Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)<2e-6);
});
check('ramp causes ballistic flight, no pad collision over gap, real landing',()=>{
 const r=createRace({opponents:0,laps:1});let flight=0,max=0,last=null;
 while(r.player.s<245){
  const before=structuredClone(r.player);stepRace(r,autoDrive(r));
  if(before.airborne&&r.player.airborne){assert.ok(Math.abs(r.player.verticalSpeed-before.verticalSpeed+26*TICK)<1e-8);flight++;}
  if(sampleTrack(r.player.s).deckGap)assert.ok(r.player.airborne);
  max=Math.max(max,r.player.height);last=r.player;
 }
 assert.ok(flight>30&&max>2);assert.equal(last.jumps,1);assert.equal(last.landings,1);assert.equal(last.airborne,false);assert.equal(last.recoveries,0);
});
check('under-speed launch falls and returns behind lip without free progress',()=>{
 const r=createRace({opponents:0});Object.assign(r.player,{s:149.99,speed:10,d:0});
 for(let i=0;i<360&&r.player.recoveries===0;i++)stepRace(r,{});
 assert.equal(r.player.recoveries,1);assert.ok(r.player.s<150);assert.equal(r.player.ringHits,0);
});
function crossing(mode,hit=true){
 const r=createRace({opponents:0,mode});const ring=SPACE_RINGS[1];
 Object.assign(r.player,{s:ring.s-.1,speed:65,d:hit?ring.d:3.8});
 stepRace(r,{throttle:1});return r;
}
check('optional ring sweep gives time only in trial, no duplicate within lap',()=>{
 const r=crossing('timeTrial');assert.equal(r.player.ringHits,1);assert.equal(r.timeBonus,1);assert.equal(r.lastRing.kind,'time');
 const ring=SPACE_RINGS[1];Object.assign(r.player,{s:ring.s-.1,d:ring.d});stepRace(r,{throttle:1});assert.equal(r.player.ringHits,1);
 Object.assign(r.player,{s:TRACK_LENGTH+ring.s-.1,d:ring.d});stepRace(r,{throttle:1});assert.equal(r.player.ringHits,2);assert.equal(r.player.timeBonus,2);
 assert.equal(crossing('timeTrial',false).player.ringHits,0);
 const airborne=createRace({opponents:0});Object.assign(airborne.player,{s:160,d:8,speed:50,flightSpeed:50,worldY:8,verticalSpeed:5,airborne:true});stepRace(airborne,{});assert.ok(airborne.player.d>7);assert.equal(airborne.player.hit,0);
});
check('race ring gives lasting impulse, trial score deducts bonus at finish',()=>{
 const race=crossing('race');assert.equal(race.timeBonus,0);assert.equal(race.player.ringHits,1);assert.ok(race.player.speed>72);
 stepRace(race,{});assert.ok(race.player.speed>71);assert.equal(race.lastRing.kind,'impulse');
 const trial=crossing('timeTrial');trial.lapTarget=1;trial.tick=240;trial.player.s=TRACK_LENGTH-.1;stepRace(trial,{throttle:1});
 assert.equal(trial.player.rawFinishTime-trial.player.finishTime,1);
});
check('air pitch is opt-in, bounded, rate-limited and cannot supply lift',()=>{
 const a=createRace({opponents:0}),b=createRace({opponents:0});
 while(!a.player.airborne){const control=autoDrive(a);stepRace(a,control);stepRace(b,{...control,pitch:0});}
 assert.deepEqual(a,b);
 const initial=structuredClone(a),negative=structuredClone(a),repeat=structuredClone(a);
 const trajectory=car=>[car.s,car.d,car.height,car.worldY,car.verticalSpeed,car.flightSpeed,car.speed];
 for(let i=0;i<40;i++){
  const control=autoDrive(a);stepRace(a,control);stepRace(b,{...control,pitch:9});stepRace(repeat,{...control,pitch:9});stepRace(negative,{...control,pitch:-9});
  assert.ok(b.player.airPitch<=.42&&negative.player.airPitch>=-.42);
  assert.deepEqual(trajectory(a.player),trajectory(b.player));assert.deepEqual(trajectory(a.player),trajectory(negative.player));
  if(i===0)assert.ok(Math.abs(b.player.airPitch-1.4*TICK)<1e-12);
 }
 assert.deepEqual(b,repeat);assert.equal(a.player.airPitch,0);assert.equal(b.player.airPitch,.42);assert.equal(negative.player.airPitch,-.42);
 const held=b.player.airPitch;stepRace(b,{...autoDrive(a),pitch:0});assert.ok(Math.abs(b.player.airPitch-held+1.4*TICK)<1e-12);
 for(const r of [a,negative])while(r.player.airborne)stepRace(r,{...autoDrive(r),pitch:r===negative?-1:0});
 assert.equal(a.player.airPitch,0);assert.equal(negative.player.airPitch,0);assert.equal(a.player.landings,negative.player.landings);
 assert.ok(negative.player.speed<a.player.speed&&negative.player.speed>=a.player.speed*.939999);
 const grounded=initial;Object.assign(grounded.player,{s:20,airborne:false,airPitch:0});stepRace(grounded,{pitch:1});assert.equal(grounded.player.airPitch,0);
});
check('fixed-step repeat and all rival levels traverse loop and gap',()=>{
 for(const difficulty of ['rookie','standard','expert']){
  const a=createRace({opponents:5,laps:1,difficulty}),b=createRace({opponents:5,laps:1,difficulty});
  for(let tick=0;tick<120*100&&!a.cars.slice(1).every(c=>c.finished);tick++){
   stepRace(a,{});stepRace(b,{});
  }
  assert.deepEqual(a,b);assert.ok(a.cars.slice(1).every(c=>c.finished&&c.jumps===1&&c.landings===1&&c.recoveries===0));
 }
});
console.log(JSON.stringify({status:'PASS',trackLength:TRACK_LENGTH,checks},null,2));
