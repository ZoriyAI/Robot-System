import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
// Separate processes reproduce the page's immutable module selection, including
// road pads and the complete simulation; no hot-swapping module globals.
const requested=process.argv[2];
if(!requested){
 const reports=[];
 for(const id of ['orbital','relay','eclipse','invalid']){
  const result=spawnSync(process.execPath,[fileURLToPath(import.meta.url),id],{encoding:'utf8'});
  assert.equal(result.status,0,result.stderr||result.stdout);reports.push(JSON.parse(result.stdout));
 }
 console.log(JSON.stringify({status:'PASS',courses:reports},null,2));
}else{
 globalThis.location={search:'?track='+requested};
 const m=await import('../src/simulation.mjs'),{ROAD_PADS}=await import('../src/road-features.mjs');
 const id=requested==='invalid'?'orbital':requested;
 assert.equal(m.COURSE_ID,id);
 globalThis.location.search='?track=changed-after-boot';assert.equal(m.COURSE_ID,id);
 const c=m.createCourse(id),n={orbital:4,relay:3,eclipse:6}[id],loops={orbital:1,relay:1,eclipse:2}[id];
 assert.equal(c.TURN_ENTRIES.length,n);assert.equal(c.COURSE_LOOPS.length,loops);
 const a=c.sampleTrack(0),b=c.sampleTrack(c.TRACK_LENGTH-1e-6);
 assert.ok(Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)<2e-6);
 for(let s=0;s<c.TRACK_LENGTH;s+=.125){
  const p=c.sampleTrack(s),q=c.sampleTrack(s+.001);
  assert.ok(Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z)<.0013,id+' discontinuity at '+s);
  for(const prefix of ['t','n','u'])assert.ok(Math.abs(Math.hypot(p[prefix+'x'],p[prefix+'y'],p[prefix+'z'])-1)<1e-9);
 }
 for(const loop of c.COURSE_LOOPS){const p=c.sampleTrack((loop.s+loop.endS)/2);assert.ok(p.uy<-.999);assert.ok(Math.abs(p.y-2*loop.radius)<1e-8);}
 for(const pad of ROAD_PADS){assert.ok(pad.s>0&&pad.s<m.TRACK_LENGTH);for(let s=pad.s-pad.length/2;s<=pad.s+pad.length/2;s++)assert.ok(!c.sampleTrack(s).deckGap);}
 const raceTimes={};
 for(const difficulty of ['rookie','standard','expert']){
  const r=m.createRace({opponents:5,laps:1,difficulty});
  for(let tick=0;tick<120*160&&!r.cars.slice(1).every(car=>car.finished);tick++)m.stepRace(r,{});
  assert.ok(r.cars.slice(1).every(car=>car.finished&&car.jumps===1&&car.landings===1&&car.recoveries===0),id+' '+difficulty+' AI incomplete');
  raceTimes[difficulty]=r.cars.slice(1).map(car=>car.finishTime);
 }
 const gap=c.COURSE_GAPS[0],failed=m.createRace({opponents:0});Object.assign(failed.player,{s:gap.s-.01,speed:10,d:0});
 for(let tick=0;tick<360&&!failed.player.recoveries;tick++)m.stepRace(failed,{});
 assert.equal(failed.player.recoveries,1);assert.equal(failed.player.s,gap.recoveryS);
 for(let tick=0;tick<240;tick++)m.stepRace(failed,{});
 assert.equal(failed.player.s,gap.recoveryS,id+' recovery must wait for input');
 assert.equal(failed.player.speed,0);
 for(let tick=0;tick<1200&&!failed.player.landings;tick++)m.stepRace(failed,{throttle:1});
 assert.equal(failed.player.recoveries,1,id+' stock throttle retry failed');
 assert.equal(failed.player.jumps,2);assert.equal(failed.player.landings,1);
 assert.ok(failed.player.s>=gap.endS);
 // Ordinary start-to-jump controls can miss the platform laterally. Crossing
 // its height outside the supported deck must retry, not clamp into a landing.
 const missed=m.createRace({opponents:0,laps:1});
 for(let tick=0;tick<5000&&!missed.player.recoveries&&!missed.player.landings;tick++){
  const control=m.autoDrive(missed);
  if(missed.player.s>=gap.s)Object.assign(control,{steer:1,throttle:1,brake:0,assistSteering:true});
  m.stepRace(missed,control);
 }
 assert.equal(missed.player.recoveries,1,id+' off-deck flight must recover');
 assert.equal(missed.player.landings,0);assert.equal(missed.player.s,gap.recoveryS);
 assert.equal(missed.player.speed,0);assert.equal(missed.player.d,0);
 // A late inward correction can bring the centre back inside the deck after
 // it is already below the surface. That is a face strike, not a landing.
 const landingS=gap.endS+8,deck=m.sampleTrack(landingS),edge=deck.halfWidth-.7;
 function falling({d,height,heading=0}){
  const r=m.createRace({opponents:0,laps:1});
  Object.assign(r.player,{s:landingS,d,speed:60,flightSpeed:60,heading,
   airborne:true,worldY:deck.y+height,height,verticalSpeed:-10});
  return r;
 }
 const late=falling({d:edge+.1,height:-.05,heading:-.6});
 m.stepRace(late,{steer:-1});assert.equal(late.player.recoveries,1,id+' below-deck inward correction');
 assert.equal(late.player.landings,0);assert.equal(late.player.s,gap.recoveryS);
 const outside=falling({d:deck.halfWidth+3,height:.01});m.stepRace(outside,{});
 assert.equal(outside.player.recoveries,1,id+' unsupported surface crossing');assert.equal(outside.player.landings,0);
 const nearEdge=falling({d:edge-.05,height:.01});m.stepRace(nearEdge,{});
 assert.equal(nearEdge.player.landings,1,id+' safe near-edge landing');assert.equal(nearEdge.player.recoveries,0);
 if(id==='orbital'){
  const short=m.createRace({opponents:0,laps:1});let belowAtEdge=false;
  for(let tick=0;tick<5000&&!short.player.recoveries&&!short.player.landings;tick++){
   const p=short.player,control=m.autoDrive(short);control.boost=false;
   control.throttle=p.s<gap.s&&p.speed<40?1:0;control.brake=p.s<gap.s&&p.speed>40.2?.1:0;
   if(p.airborne&&p.s<gap.endS&&p.height< -1)belowAtEdge=true;
   m.stepRace(short,control);
  }
  assert.ok(belowAtEdge);assert.equal(short.player.recoveries,1,'under-speed front-face strike must recover');
  assert.equal(short.player.landings,0);
 }
 const gate=c.SPACE_RINGS[0],hit=m.createRace({opponents:0,laps:1});
 // Fixed ordinary controls choose the optional gate's lane throughout the run.
 while(hit.player.s<gap.landingEnd+5)m.stepRace(hit,m.autoDrive(hit,gate.d));
 assert.equal(hit.player.jumps,1);assert.equal(hit.player.landings,1);assert.equal(hit.player.ringHits,1);assert.equal(hit.timeBonus,1.5);
 console.log(JSON.stringify({id,length:m.TRACK_LENGTH,turns:n,loops,gap:[gap.s,gap.endS],raceTimes,status:'PASS'}));
}
