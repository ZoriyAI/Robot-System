import assert from 'node:assert/strict';
import {TICK,TRACK_LENGTH,sampleTrack,createRace,stepRace,autoDrive} from '../src/simulation.mjs';
const report={tick:TICK,trackLength:TRACK_LENGTH,checks:[]};
const check=(name,fn)=>{fn();report.checks.push(name);};
check('start and driver right',()=>{const r=createRace();assert.equal(r.player.s,0);assert.equal(r.cars.length,4);assert.equal(r.phase,'racing');assert.equal(sampleTrack(0).nz,1);});
check('source geometry, seam and width continuity',()=>{
  const a=sampleTrack(0),b=sampleTrack(TRACK_LENGTH-1e-6);assert.ok(Math.hypot(a.x-b.x,a.z-b.z)<2e-6);
  assert.ok(Math.hypot(sampleTrack(250+20*Math.PI).x-290,sampleTrack(250+20*Math.PI).z+40)<1e-8);
  for(let s=0;s<TRACK_LENGTH;s+=.2) {const p=sampleTrack(s),q=sampleTrack(s+.01); assert.ok(Math.abs(p.halfWidth-q.halfWidth)<.002);assert.ok(p.halfWidth>=6&&p.halfWidth<=7);}
});
check('throttle, brakes, boost, right steer and wall',()=>{
  const a=createRace({opponents:0}),b=createRace({opponents:0});
  for(let i=0;i<240;i++){stepRace(a,{throttle:1});stepRace(b,{throttle:1,boost:true});}
  assert.ok(a.player.speed>30);assert.ok(b.player.speed>a.player.speed);assert.ok(b.player.boost<1);
  const speed=a.player.speed;for(let i=0;i<120;i++)stepRace(a,{brake:1});assert.ok(a.player.speed<speed*.3);
  const c=createRace({opponents:0});for(let i=0;i<600;i++)stepRace(c,{throttle:1,steer:1});assert.ok(c.player.d>0);assert.ok(c.player.hit>0);assert.ok(c.player.d<=sampleTrack(c.player.s).halfWidth-.69);
});
function drive(){const race=createRace();let peak=0,hits=0;for(let i=0;i<120*240&&!race.finished;i++){stepRace(race,autoDrive(race));peak=Math.max(peak,race.player.speed);if(race.player.hit)hits++;}assert.equal(race.finished,true);assert.equal(race.player.lap,2);assert.equal(race.player.s,TRACK_LENGTH*2);return {race,peak,hits};}
let finish;
check('complete two laps and deterministic replay',()=>{const a=drive(),b=drive();assert.deepEqual(a,b);assert.ok(a.race.player.finishTime>0);assert.ok(a.race.cars.some(c=>c.id!=='player'&&c.s>TRACK_LENGTH));finish={seconds:a.race.player.finishTime,rank:a.race.position,peakSpeed:a.peak,wallTicks:a.hits,ticks:a.race.tick};});
report.finish=finish;report.status='PASS';console.log(JSON.stringify(report,null,2));
