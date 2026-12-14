import assert from 'node:assert/strict';
import {TICK,TRACK_LENGTH,sampleTrack,createRace,stepRace,autoDrive} from '../src/simulation.mjs';
const report={tick:TICK,trackLength:TRACK_LENGTH,checks:[]};
const check=(name,fn)=>{fn();report.checks.push(name);};
check('start and driver right',()=>{const r=createRace();assert.equal(r.player.s,0);assert.equal(r.cars.length,4);assert.equal(r.phase,'racing');assert.ok(sampleTrack(0).nz>.99);});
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
check('steering rack ramps, countersteers, recentres and cannot yaw at rest',()=>{
  const race=createRace({opponents:0});
  assert.ok(Number.isFinite(autoDrive(race,race.player.d).steer));
  stepRace(race,{steer:1});
  assert.ok(race.player.steer>0&&race.player.steer<.1);
  assert.equal(race.player.heading,0); assert.equal(race.player.d,-1.8);
  for(let i=0;i<14;i++)stepRace(race,{steer:1});
  assert.ok(Math.abs(race.player.steer-1)<1e-12);
  const before=race.player.steer; stepRace(race,{steer:-1});
  assert.ok(Math.abs((before-race.player.steer)-12*TICK)<1e-12);
  for(let i=0;i<30;i++)stepRace(race,{});
  assert.equal(race.player.steer,0); assert.equal(race.player.heading,0);
});
check('braking overrides throttle and boost without spending charge',()=>{
  const a=createRace({opponents:0}),b=createRace({opponents:0});
  a.player.speed=b.player.speed=40;
  for(let i=0;i<60;i++) {
    stepRace(a,{throttle:1,brake:.5,boost:true});
    stepRace(b,{brake:.5});
  }
  assert.equal(a.player.speed,b.player.speed);
  assert.equal(a.player.boost,1); assert.equal(a.player.heat,0); assert.equal(a.player.boosting,false);
});
check('high-speed steering authority is bounded by lateral grip',()=>{
  const race=createRace({opponents:0});
  race.player.speed=80; race.player.steer=1;
  stepRace(race,{steer:1,throttle:1,boost:true});
  assert.ok(race.player.heading/TICK*race.player.speed<=38+1e-9);
  assert.ok(race.player.heading>0);
});
check('neutral support preserves quarter-strength airborne steering authority',()=>{
  report.airborneSteering=[];
  for(const speed of [30,50,80])for(const sign of [-1,1]){
    const ground=createRace({opponents:0}), air=createRace({opponents:0});
    for(const race of [ground,air])Object.assign(race.player,{s:160,d:0,speed,heading:sign*.3,flightSpeed:speed,worldY:12,height:8.4});
    air.player.airborne=true;
    const initial=air.player.heading;
    for(const race of [ground,air])stepRace(race,{assistSteering:true,throttle:1,boost:speed>70});
    const groundYaw=(ground.player.heading-initial)/TICK,airYaw=(air.player.heading-initial)/TICK;
    assert.equal(air.player.airborne,true);
    assert.ok(airYaw*sign<0);
    assert.ok(Math.abs(airYaw-groundYaw*.25)<1e-12);
    report.airborneSteering.push({speed,sign,groundYaw,airYaw});
  }
});
check('five-rival grids run deterministically and expert riders outpace rookies',()=>{
  function rivals(difficulty) {
    const race=createRace({opponents:5,difficulty,seed:21});
    for(let i=0;i<120*5;i++)stepRace(race,{throttle:.26});
    assert.equal(race.cars.length,6);
    assert.equal(race.results.length,6);
    assert.ok(race.cars.slice(1).every(car=>car.s>10));
    assert.ok(race.cars.slice(1).every(car=>Math.abs(car.d)<=sampleTrack(car.s).halfWidth));
    return race;
  }
  const rookie=rivals('rookie'),expert=rivals('expert');
  assert.deepEqual(expert,rivals('expert'));
  assert.ok(Math.max(...expert.cars.slice(1).map(car=>car.s))>Math.max(...rookie.cars.slice(1).map(car=>car.s))+10);
  assert.equal(createRace({difficulty:'invalid'}).rivalLevel,'standard');
});
check('neutral steering support curbs drift in both directions, without centring the lane',()=>{
  report.manualSteering=[];
  for(const speed of [30,50]){
    for(const sign of [-1,1]){
      const baseline=createRace({opponents:0}), assisted=createRace({opponents:0});
      for(const race of [baseline,assisted])Object.assign(race.player,{s:120,d:0,speed});
      for(let i=0;i<35;i++){
        stepRace(baseline,{steer:sign*.25});
        stepRace(assisted,{steer:sign*.25,assistSteering:true});
      }
      assert.equal(assisted.player.heading,baseline.player.heading);
      assert.ok(assisted.player.heading*sign>0);
      const release=assisted.player.d;
      for(let i=0;i<120;i++){
        stepRace(baseline,{});
        stepRace(assisted,{assistSteering:true});
      }
      const baselineDrift=(baseline.player.d-release)*sign;
      const assistedDrift=(assisted.player.d-release)*sign;
      assert.ok(assistedDrift>0&&assistedDrift<baselineDrift*.3);
      assert.ok(Math.abs(assisted.player.heading)<.002);
      assert.ok(assisted.player.d*sign>.5&&assisted.player.hit===0);
      report.manualSteering.push({speed,sign,baselineDrift,assistedDrift});
    }
  }
});
check('moving bend taps and release are deterministic within the collision boundary',()=>{
  report.bendSteering=[];
  for(const speed of [30,50,80]){
    const taps=[];
    for(const sign of [-1,1]){
      function profile(){
        const race=createRace({opponents:0});Object.assign(race.player,{s:265,d:0,speed});
        const input={throttle:1,boost:speed>70,assistSteering:true};
        let firstWall=null,rackReleaseTicks=null;
        for(let tick=1;tick<=24;tick++)stepRace(race,{...input,steer:sign*.25});
        const tap={d:race.player.d,heading:race.player.heading};
        for(let tick=1;tick<=60;tick++){
          stepRace(race,input);
          if(race.player.steer===0&&rackReleaseTicks===null)rackReleaseTicks=tick;
          if(race.player.hit>0&&firstWall===null)firstWall=tick*TICK;
          assert.ok(Number.isFinite(race.player.heading)&&Number.isFinite(race.player.s));
          assert.ok(Math.abs(race.player.d)<=sampleTrack(race.player.s).halfWidth-.7+1e-12);
        }
        assert.ok(rackReleaseTicks!==null&&rackReleaseTicks<=4);
        return {speed,sign,tapSeconds:24*TICK,releaseSeconds:60*TICK,tap,rackReleaseTicks,firstWallAfterRelease:firstWall,
          release:{d:race.player.d,heading:race.player.heading}};
      }
      const result=profile();assert.deepEqual(result,profile());taps.push(result.tap.d);report.bendSteering.push(result);
    }
    // This course bends left. Left intent must reduce outward motion relative
    // to a right tap; neutral support does not promise automatic cornering.
    assert.ok(taps[0]<taps[1]);
  }
});
function drive(){const race=createRace();let peak=0,hits=0;for(let i=0;i<120*240&&!race.finished;i++){stepRace(race,autoDrive(race));peak=Math.max(peak,race.player.speed);if(race.player.hit)hits++;}assert.equal(race.finished,true);assert.equal(race.player.lap,2);assert.equal(race.player.s,TRACK_LENGTH*2);return {race,peak,hits};}
let finish;
check('complete two laps and deterministic replay',()=>{const a=drive(),b=drive();assert.deepEqual(a,b);assert.ok(a.race.player.finishTime>0);assert.ok(a.race.cars.some(c=>c.id!=='player'&&c.s>TRACK_LENGTH));finish={seconds:a.race.player.finishTime,rank:a.race.position,peakSpeed:a.peak,wallTicks:a.hits,ticks:a.race.tick};});
report.finish=finish;report.status='PASS';console.log(JSON.stringify(report,null,2));
