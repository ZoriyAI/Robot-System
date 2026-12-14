import assert from 'node:assert/strict';
import { createControls, screenGravity } from '../src/controls.mjs';

// A synthetic DOM and clock prove the actual public control adapter, not a phone.
class Surface extends EventTarget {
  emit(type, values = {}) { const e = new Event(type, {cancelable:true}); for(const [key,value] of Object.entries(values)) Object.defineProperty(e,key,{value}); this.dispatchEvent(e); }
}
function rig(angle = 90, permission, secure = true, acceptsGameInput = () => true, motionOnly = false, getTouchRotation, options = {}) {
  let time = 0, nextTimer = 0;
  const timers = new Map();
  function tick(ms) {
    const end = time + ms;
    for (;;) {
      const due = [...timers].filter(([, timer]) => timer.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
      if (!due) break;
      timers.delete(due[0]);
      time = due[1].at;
      due[1].callback();
    }
    time = end;
  }
  const win = new Surface(), root = new Surface();
  Object.assign(win, {
    setTimeout(callback, delay) {
      const id = ++nextTimer;
      timers.set(id, { callback, at: time + delay });
      return id;
    },
    clearTimeout(id) { timers.delete(id); },
    performance:{now:()=>time}, screen:{orientation:Object.assign(new Surface(),{angle})}, isSecureContext:secure,
    DeviceOrientationEvent: motionOnly ? undefined : permission ? {requestPermission:permission} : {},
    DeviceMotionEvent: motionOnly && permission ? {requestPermission:permission} : {}, navigator:{userActivation:{isActive:true}} });
  Object.assign(root,{defaultView:win,hidden:false});
  const messages = [], pauses = [], states = [];
  const controls = createControls({...options,root,acceptsGameInput,getTouchRotation,onMessage:s=>messages.push(s),
    onPause:s=>pauses.push(s),onTiltState:s=>states.push(s)});
  // Invert native gravity for a desired screen-relative vector; independent of Euler aliases.
  function gravity(x,y,z) {
    const a=win.screen.orientation.angle*Math.PI/180, nx=x*Math.cos(a)+y*Math.sin(a), ny=-x*Math.sin(a)+y*Math.cos(a);
    win.emit('deviceorientation',{beta:Math.asin(-ny)*180/Math.PI,gamma:Math.atan2(nx,-z)*180/Math.PI});
  }
  function pose(roll=0,pitch=-Math.PI/4) { gravity(Math.sin(roll),Math.cos(roll)*Math.sin(pitch),-Math.cos(roll)*Math.cos(pitch)); }
  function motionPose(roll=0,pitch=-Math.PI/4) {
    const x=Math.sin(roll),y=Math.cos(roll)*Math.sin(pitch),z=-Math.cos(roll)*Math.cos(pitch);
    const a=win.screen.orientation.angle*Math.PI/180;
    win.emit('devicemotion',{accelerationIncludingGravity:{
      x:-(x*Math.cos(a)+y*Math.sin(a))*9.8,
      y:-(-x*Math.sin(a)+y*Math.cos(a))*9.8,z:-z*9.8}});
  }
  return {win,root,controls,messages,pauses,states,pose,motionPose,tick};
}
let checks=0;

// Boost is an action, not an instruction to center the active tilt axes.
{
  const r=rig();await r.controls.enableTilt();r.pose();r.tick(650);
  r.pose(.3,-Math.PI/4+.3);const tilted=r.controls.sample(0);
  const pad={connected:true,mapping:'standard',axes:[0],buttons:Array.from({length:16},()=>({value:0}))};
  pad.buttons[0].value=1;r.win.navigator.getGamepads=()=>[pad];
  assert.deepEqual(r.controls.sample(0),{...tilted,boost:true});
  pad.axes[0]=.56;let input=r.controls.sample(0);
  assert.ok(Math.abs(input.steer-.5)<1e-12);assert.equal(input.throttle,0);assert.equal(input.boost,true);
  pad.axes[0]=0;pad.buttons[7].value=.4;
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:.4,brake:0,boost:true});
  pad.buttons[6].value=.35;
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:.35,boost:true});
  pad.buttons[7].value=pad.buttons[6].value=0;
  assert.deepEqual(r.controls.sample(0),{...tilted,boost:true});
  pad.buttons[0].value=0;assert.deepEqual(r.controls.sample(0),tilted);
  checks+=8;
}


// A held analog pedal owns its exact demand, even while Boost is held.
{
  const r=rig(90,undefined,true,undefined,false,undefined,{hasIndependentPedals:()=>true});
  const button=action=>({dataset:{control:action},classList:{add(){},remove(){}},setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;}});
  const gas=button('gas'),boost=button('boost'),brake=button('brake');
  r.root.emit('pointerdown',{target:gas,pointerId:1,clientX:0,clientY:0});
  r.root.emit('pointermove',{pointerId:1,clientX:0,clientY:32});
  assert.equal(r.controls.sample(0).throttle,.5);
  r.root.emit('pointerdown',{target:boost,pointerId:2});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:.5,brake:0,boost:true});
  r.root.emit('pointermove',{pointerId:1,clientX:0,clientY:64});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:true});
  r.win.emit('keydown',{code:'KeyW'});assert.equal(r.controls.sample(0).throttle,1);
  r.root.emit('pointerdown',{target:brake,pointerId:3});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:1,boost:true});
  r.win.emit('keyup',{code:'KeyW'});r.root.emit('pointercancel',{pointerId:3});
  assert.equal(r.controls.sample(0).throttle,0);
  r.root.emit('pointerup',{pointerId:1});assert.equal(r.controls.sample(0).throttle,1);
  r.root.emit('pointercancel',{pointerId:2});assert.equal(r.controls.sample(0).throttle,0);
  checks+=8;
}
// A physical analog brake is not canceled by throttle on another device.
{
  const r=rig(90,undefined,true,undefined,false,undefined,{hasIndependentPedals:()=>true});
  const pad={connected:true,mapping:'standard',axes:[0],buttons:Array.from({length:16},()=>({value:0}))};
  pad.buttons[6].value=.35;r.win.navigator.getGamepads=()=>[pad];
  const gas={dataset:{control:'gas'},classList:{add(){},remove(){}},setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;}};
  r.root.emit('pointerdown',{target:gas,pointerId:1,clientX:0,clientY:0});
  r.root.emit('pointermove',{pointerId:1,clientX:0,clientY:32});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:.35,boost:false});
  r.win.emit('keydown',{code:'KeyW'});assert.equal(r.controls.sample(0).brake,.35);
  r.win.emit('keydown',{code:'KeyS'});assert.equal(r.controls.sample(0).brake,1);
  r.win.emit('keyup',{code:'KeyS'});assert.equal(r.controls.sample(0).brake,.35);
  r.win.emit('keyup',{code:'KeyW'});pad.buttons[6].value=0;
  assert.equal(r.controls.sample(0).throttle,.5);
  checks+=5;
}


// Clicking a driving button leaves it focused. Keyboard driving must still
// override tilt there, while ordinary menu buttons and editors keep their keys.
{
  const r=rig();
  await r.controls.enableTilt(); r.pose(); r.tick(650); r.pose(.3);
  const gas={tagName:'BUTTON',dataset:{control:'gas'}};
  r.win.emit('keydown',{target:gas,code:'KeyA'});
  r.win.emit('keydown',{target:gas,code:'KeyW'});
  r.win.emit('keydown',{target:gas,code:'Space'});
  assert.deepEqual(r.controls.sample(0),{steer:-1,throttle:1,brake:0,boost:true},'focused touch pedal preserves manual override');
  for(const code of ['KeyA','KeyW','Space']) r.win.emit('keyup',{target:gas,code});
  assert.ok(r.controls.sample(0).steer>.6,'releasing manual keys restores tilt');
  for(const target of [
    {tagName:'BUTTON',dataset:{}},
    {tagName:'BUTTON',dataset:{control:'gas'},disabled:true},
    {tagName:'INPUT',dataset:{control:'gas'}},
    {tagName:'BUTTON',dataset:{control:'gas'},isContentEditable:true},
  ]) {
    r.win.emit('keydown',{target,code:'KeyS'});
    assert.equal(r.controls.sample(0).brake,0,'native menu/editor keys remain native');
  }
  checks+=6;
}

for (const angle of [90,-90,270]) {
  const r=rig(angle); assert.equal(await r.controls.enableTilt(),true);
  assert.equal(r.controls.calibrate(),false);
  for(let i=0;i<14;i++){r.tick(50);r.pose();}
  assert.match(r.messages.at(-1),/Наклон готов/); checks++;
  assert.deepEqual(r.controls.sample(.016),{steer:0,throttle:0,brake:0,boost:false});
  r.pose(.3); assert.ok(r.controls.sample(.016).steer>.6);
  r.pose(-.3); assert.ok(r.controls.sample(.016).steer<-.6); checks+=2;
  r.pose(0,-Math.PI/4+.3); let s=r.controls.sample(.016); assert.ok(s.throttle>.6 && s.brake===0);
  r.pose(0,-Math.PI/4-.3); s=r.controls.sample(.016); assert.ok(s.brake>.6 && s.throttle===0); checks+=2;
  r.win.emit('keydown',{code:'KeyW'}); r.win.emit('keydown',{code:'KeyS'});
  s=r.controls.sample(.016); assert.equal(s.throttle,0); assert.equal(s.brake,1); checks++;
  r.win.emit('keydown',{code:'Space'}); assert.equal(r.controls.sample(.016).boost,true);
  r.win.emit('keyup',{code:'Space'}); assert.equal(r.controls.sample(.016).boost,false); checks++;
  r.win.screen.orientation.emit('change'); r.pose(.4); assert.deepEqual(r.controls.sample(.016),{steer:0,throttle:0,brake:0,boost:false}); checks++;
}
{
  const r=rig();
  await r.controls.enableTilt();
  r.pose();
  r.tick(650);
  const tilt = (direction) => {
    r.pose(direction*.19,-Math.PI/4+direction*.18);
    return r.controls.sample(0);
  };
  const standard = tilt(1);
  r.controls.setTiltSensitivity({steering:60,pedals:150});
  const softerRight = tilt(1), softerLeft = tilt(-1);
  assert.ok(softerRight.steer > 0 && softerRight.steer < standard.steer);
  assert.ok(softerRight.throttle > standard.throttle && softerRight.brake === 0);
  assert.ok(Math.abs(softerLeft.steer + softerRight.steer) < 1e-12);
  assert.ok(Math.abs(softerLeft.brake - softerRight.throttle) < 1e-12 && softerLeft.throttle === 0);
  r.controls.setTiltSensitivity({steering:200,pedals:10});
  const bounded = tilt(1);
  r.controls.setTiltSensitivity({steering:150,pedals:60});
  assert.deepEqual(tilt(1),bounded);
  assert.ok(bounded.steer > standard.steer && bounded.throttle < standard.throttle);
  r.win.emit('keydown',{code:'KeyA'});
  r.win.emit('keydown',{code:'KeyS'});
  assert.deepEqual(r.controls.sample(0),{steer:-1,throttle:0,brake:1,boost:false});
  r.win.emit('keyup',{code:'KeyA'});
  r.win.emit('keyup',{code:'KeyS'});
  r.controls.setTiltSensitivity({steering:NaN,pedals:undefined});
  assert.deepEqual(tilt(1),standard);
  r.pose();
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  checks+=9;
}
{
  const r=rig();
  const button=(action)=>({dataset:{control:action},classList:{add(){},remove(){}},setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;}});
  const left=button('left'),gas=button('gas');
  r.root.emit('pointerdown',{target:left,pointerId:1}); r.root.emit('pointerdown',{target:gas,pointerId:2});
  assert.equal(r.controls.sample(0).steer,-1); assert.equal(r.controls.sample(0).throttle,1);
  r.root.emit('pointercancel',{pointerId:1}); assert.equal(r.controls.sample(0).steer,0); assert.equal(r.controls.sample(0).throttle,1);
  r.root.emit('lostpointercapture',{pointerId:2}); assert.equal(r.controls.sample(0).throttle,0); checks+=3;
}
{
  const r=rig();
  const control=(action)=>({
    dataset:{control:action},classList:{add(){},remove(){}},
    style:{setProperty(){},removeProperty(){}},
    setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;},
    getBoundingClientRect:()=>({left:0,top:0,width:120,height:120}),
  });
  const stick=control('stick'), brake=control('brake'), boost=control('boost');
  r.root.emit('pointerdown',{target:stick,pointerId:1,clientX:60,clientY:60});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  r.root.emit('pointermove',{pointerId:1,clientX:105,clientY:15});
  assert.deepEqual(r.controls.sample(0),{steer:1,throttle:1,brake:0,boost:false});
  r.root.emit('pointerdown',{target:stick,pointerId:2,clientX:10,clientY:108});
  r.root.emit('pointerdown',{target:boost,pointerId:3});
  assert.deepEqual(r.controls.sample(0),{steer:1,throttle:1,brake:0,boost:true});
  r.root.emit('pointerdown',{target:brake,pointerId:4});
  assert.deepEqual(r.controls.sample(0),{steer:1,throttle:0,brake:1,boost:true});
  r.root.emit('pointercancel',{pointerId:4});
  r.root.emit('pointermove',{pointerId:1,clientX:60,clientY:106});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:1,boost:true});
  r.root.emit('lostpointercapture',{pointerId:1});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:true});
  r.controls.clearManual();
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  checks+=7;
}
{
  let grant;
  const r=rig(90,()=>new Promise(resolve=>{grant=resolve;}));
  const pending=r.controls.enableTilt(); r.controls.reset(); grant('granted'); assert.equal(await pending,false);
  r.pose(.5); assert.equal(r.controls.sample(0).steer,0); checks++;
}
{
  const r=rig();
  await r.controls.enableTilt(); r.pose(); r.tick(650);
  assert.match(r.messages.at(-1),/Наклон готов/);
  r.pose(.3); r.tick(4501);
  assert.equal(r.controls.sample(0).steer,0);
  assert.equal(r.states.at(-1),'off');
  assert.deepEqual(r.pauses,['sensor']);
  r.pose(.3); assert.equal(r.controls.sample(0).steer,0);
  r.controls.sample(0);assert.equal(r.pauses.length,1);
  r.win.emit('keydown',{code:'KeyW'});assert.equal(r.controls.sample(0).throttle,1);
  r.win.emit('keyup',{code:'KeyW'});
  await r.controls.enableTilt();r.pose();r.tick(650);r.pose(.3);
  for (let i=0;i<7;i++) {r.tick(1000);r.motionPose(.3);}
  assert.ok(r.controls.sample(0).steer>.6);
  assert.equal(r.pauses.length,1);
  checks+=9;
}
{
  const r=rig(90,async()=> 'denied'); assert.equal(await r.controls.enableTilt(),false); r.pose(.4);
  assert.equal(r.controls.sample(0).steer,0); assert.match(r.messages.at(-1),/запрещён/); checks++;
}
{
  const r=rig(); r.win.isSecureContext=false; assert.equal(await r.controls.enableTilt(),false);
  r.win.isSecureContext=true; r.win.navigator.userActivation.isActive=false; assert.equal(await r.controls.enableTilt(),false); checks+=2;
}
{
  const r=rig(90,undefined,false);
  assert.equal(r.states.at(-1),'unavailable');
  assert.match(r.messages.at(-1),/HTTPS/);
  assert.equal(r.controls.calibrate(),false);
  assert.match(r.messages.at(-1),/HTTPS/);
  checks+=4;
}
{
  const r=rig();
  await r.controls.enableTilt();
  r.tick(4499);
  assert.equal(r.states.at(-1),'calibrating');
  r.win.emit('deviceorientation',{beta:null,gamma:null});
  r.tick(1);
  assert.match(r.messages.at(-1),/не прислал показания/);
  assert.equal(r.states.at(-1),'off');
  checks+=3;
}
{
  const r=rig();
  await r.controls.enableTilt();
  r.pose(0);
  r.tick(500);
  r.pose(.22);
  r.tick(649);
  assert.equal(r.states.at(-1),'calibrating');
  assert.equal(r.controls.sample(0).steer,0);
  r.tick(1);
  assert.match(r.messages.at(-1),/Наклон готов/);
  assert.equal(r.controls.sample(0).steer,0);
  r.pose(-.14);
  assert.ok(r.controls.sample(0).steer<-.6);
  checks+=5;
}
for (const rotation of [90,-90]) {
  const r=rig(0,undefined,true,undefined,false,()=>rotation);
  const thumb={dataset:{control:'stick'},style:{setProperty(){},removeProperty(){}},
    setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;},
    getBoundingClientRect:()=>({width:120,height:120})};
  const direction=Math.sign(rotation);
  r.root.emit('pointerdown',{target:thumb,pointerId:1,clientX:60,clientY:60});
  r.root.emit('pointermove',{pointerId:1,clientX:105,clientY:60});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:direction>0?1:0,brake:direction<0?1:0,boost:false});
  r.root.emit('pointermove',{pointerId:1,clientX:60,clientY:105});
  assert.deepEqual(r.controls.sample(0),{steer:direction,throttle:0,brake:0,boost:false});
  r.root.emit('pointerup',{pointerId:1});
  assert.equal(r.controls.sample(0).steer,0);
  checks+=3;
}
{
  let resolve;
  const r=rig(90,()=>new Promise(grant=>{resolve=grant;}));
  const pending=r.controls.enableTilt();
  r.win.emit('blur');
  assert.equal(r.states.at(-1),'requesting');
  resolve('granted');
  assert.equal(await pending,true);
  r.pose();
  r.tick(650);
  assert.equal(r.states.at(-1),'listening');
  checks+=3;
}
{
  let resolve;
  const r=rig(90,()=>new Promise(grant=>{resolve=grant;}));
  const pending=r.controls.enableTilt();
  r.root.hidden=true;
  r.root.emit('visibilitychange');
  resolve('granted');
  assert.equal(await pending,false);
  r.root.hidden=false;
  r.pose(.3);
  r.tick(800);
  assert.equal(r.states.at(-1),'off');
  assert.equal(r.controls.sample(0).steer,0);
  checks+=3;
}
{
  const r=rig(); await r.controls.enableTilt(); r.pose();
  r.tick(300);
  r.win.screen.orientation.emit('change');
  r.pose(.3);
  r.tick(800);
  assert.equal(r.states.at(-1),'listening');
  assert.equal(r.controls.sample(0).steer,0);
  assert.match(r.messages.at(-1),/Наклон готов/);
  checks+=3;
}
{
  let permissions=0;
  const r=rig(90,async()=>{ permissions++; return 'granted'; });
  r.win.matchMedia=()=>({matches:true});
  await r.controls.enableTilt();
  r.pose(); r.tick(650);
  r.win.emit('blur');
  r.win.screen.orientation.angle=270;
  r.win.screen.orientation.emit('change');
  r.pose(.3);
  assert.equal(r.controls.sample(0).steer,0);
  r.tick(400);
  assert.ok(r.controls.sample(0).steer>.6);
  assert.equal(r.states.at(-1),'listening');
  assert.equal(permissions,1);
  assert.deepEqual(r.pauses,[]);
  checks+=5;
}
{
  const r=rig(); await r.controls.enableTilt(); for(let i=0;i<14;i++){r.tick(50);r.pose(i%2?.2:0);}
  assert.equal(r.controls.calibrate(),false); assert.equal(r.controls.sample(0).steer,0); checks++;
  r.win.emit('keydown',{code:'ArrowUp'}); r.win.emit('keydown',{code:'ArrowRight'});
  assert.equal(r.controls.sample(0).throttle,1); assert.equal(r.controls.sample(0).steer,1);
  r.root.hidden=true; r.root.emit('visibilitychange');
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false}); assert.equal(r.pauses.length,1); checks++;
}
// Mobile thumb acquisition, continuous travel, independent axes and ownership.
{
  const r=rig();
  const control=action=>({dataset:{control:action},classList:{add(){},remove(){}},
    style:{setProperty(){},removeProperty(){}},setPointerCapture(){},hasPointerCapture(){return false;},closest(){return this;},
    getBoundingClientRect:()=>({left:0,top:0,width:120,height:120})});
  const stick=control('stick'), brake=control('brake');
  const down=(id,target,x,y)=>r.root.emit('pointerdown',{target,pointerId:id,clientX:x,clientY:y});
  const move=(id,x,y)=>r.root.emit('pointermove',{pointerId:id,clientX:x,clientY:y});
  down(1,stick,24,90);
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  move(1,26,88); assert.equal(r.controls.sample(0).steer,0); assert.equal(r.controls.sample(0).throttle,0);
  move(1,28,90); const small=r.controls.sample(0).steer; assert.ok(small>0&&small<.04);
  move(1,45,69); let input=r.controls.sample(0);
  assert.ok(input.steer>.25&&input.steer<.3);
  assert.ok(input.throttle>.3&&input.throttle<.4);
  const gas=input.throttle;
  move(1,1000,69); input=r.controls.sample(0); assert.equal(input.steer,1); assert.equal(input.throttle,gas);
  move(1,53.4,90); const middle=r.controls.sample(0).steer;
  move(1,59.7,90); const nearEdge=r.controls.sample(0).steer;
  assert.ok(middle>.45&&middle<nearEdge&&nearEdge<1);
  down(2,stick,60,60); move(2,0,120); assert.equal(r.controls.sample(0).steer,nearEdge);
  down(3,brake,0,0); assert.equal(r.controls.sample(0).brake,1); assert.equal(r.controls.sample(0).steer,nearEdge);
  r.root.emit('pointercancel',{pointerId:3}); assert.equal(r.controls.sample(0).brake,0);
  move(1,24,111); input=r.controls.sample(0); assert.equal(input.steer,0); assert.ok(input.brake>.3&&input.brake<.4);
  r.win.screen.orientation.emit('change'); assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  move(1,1000,0); assert.equal(r.controls.sample(0).steer,0);
  down(4,stick,95,20); assert.equal(r.controls.sample(0).steer,0);
  r.root.emit('lostpointercapture',{pointerId:4}); assert.equal(r.controls.sample(0).throttle,0);
  checks+=19;
}
// Motion-only iPhone path: W3C +Z acceleration is inverted once, with
// native axes rotated into the same landscape screen basis as orientation.
for(const angle of [90,-90,270]) {
  let asked=0;
  const r=rig(angle,()=>{asked++;return Promise.resolve('granted');},true,()=>true,true);
  const enabling=r.controls.enableTilt();assert.equal(asked,1); // before any await
  assert.equal(await enabling,true);r.motionPose();r.tick(650);
  assert.equal(r.states.at(-1),'listening');
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  r.motionPose(.3);assert.ok(r.controls.sample(0).steer>.6);
  r.tick(200);r.motionPose(-.3);assert.ok(r.controls.sample(0).steer<-.6);
  r.tick(200);r.motionPose(0,-Math.PI/4+.3);assert.ok(r.controls.sample(0).throttle>.6);
  r.tick(200);r.motionPose(0,-Math.PI/4-.3);assert.ok(r.controls.sample(0).brake>.6);
  // A later orientation stream cannot jump a motion-calibrated neutral.
  r.pose(.6,-.1);assert.ok(r.controls.sample(0).brake>.6);
  // Recalibration deliberately reselects the now-available preferred stream.
  assert.equal(r.controls.calibrate(),true);r.tick(650);
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  r.pose(.25,-.1);assert.ok(r.controls.sample(0).steer<-.6);
  checks+=12;
}
{
  const r=rig(90,async()=> 'denied',true,()=>true,true);
  assert.equal(await r.controls.enableTilt(),false);r.motionPose(.4);
  assert.equal(r.states.at(-1),'off');assert.equal(r.controls.sample(0).steer,0);
  assert.match(r.messages.at(-1),/запрещён/);checks+=4;
}
{
  const r=rig(90,undefined,true,()=>true,true);
  assert.equal(await r.controls.enableTilt(),true);r.tick(4500);
  assert.equal(r.states.at(-1),'off');assert.match(r.messages.at(-1),/не прислал показания/);checks+=3;
}
{
  const r=rig();delete r.win.DeviceOrientationEvent;delete r.win.DeviceMotionEvent;
  assert.equal(await r.controls.enableTilt(),false);assert.match(r.messages.at(-1),/не предоставляет/);checks+=2;
}
{
  const r=rig();let orientationAsked=0,motionAsked=0;
  r.win.DeviceOrientationEvent={requestPermission(){orientationAsked++;return Promise.resolve('granted');}};
  r.win.DeviceMotionEvent={requestPermission(){motionAsked++;return Promise.resolve('granted');}};
  const pending=r.controls.enableTilt();assert.equal(orientationAsked,1);assert.equal(motionAsked,0);
  await pending;
  r.motionPose(.3);r.tick(600);r.pose();r.tick(649);
  assert.equal(r.states.at(-1),'calibrating');r.tick(1);assert.equal(r.states.at(-1),'listening');
  r.pose(.3);assert.ok(r.controls.sample(0).steer>.6);
  r.tick(200);r.motionPose(-.4);assert.ok(r.controls.sample(0).steer>.6);
  // Non-equivalent motion must not act as heartbeat for a stale steering pose.
  for(let i=0;i<5;i++){r.tick(1000);r.motionPose(-.4);}
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  assert.deepEqual(r.pauses,['sensor']);checks+=8;
}
for(const acceleration of [null,{x:null,y:0,z:9.8},{x:NaN,y:0,z:9.8},{x:0,y:Infinity,z:9.8},{x:0,y:0,z:0},{x:0,y:0,z:50}]) {
  const r=rig(90,undefined,true,()=>true,true);
  await r.controls.enableTilt();r.win.emit('devicemotion',{accelerationIncludingGravity:acceleration});r.tick(650);
  assert.equal(r.states.at(-1),'calibrating');
  r.motionPose();r.tick(650);assert.equal(r.states.at(-1),'listening');
  r.tick(200);r.motionPose(.3);assert.ok(r.controls.sample(0).steer>.6);
  r.win.emit('devicemotion',{accelerationIncludingGravity:acceleration});assert.equal(r.controls.sample(0).steer,0);
  r.tick(4501);assert.equal(r.controls.sample(0).steer,0);assert.deepEqual(r.pauses,['sensor']);
  checks+=6;
}
// Research interruption contract: manual driving never requests sensors, and
// returning from an interrupted three-finger gesture requires fresh ownership.
for (const interruption of ['blur', 'visibilitychange', 'pagehide', 'orientationchange', 'screen-change']) {
  let permissionCalls=0;
  const r=rig(90,async()=>{permissionCalls++;return 'granted';});
  const held=new Set(), captures=new Set(), offsets=new Map();
  const control=action=>({dataset:{control:action},
    classList:{add(){held.add(action);},remove(){held.delete(action);}},
    style:{setProperty(key,value){offsets.set(key,value);},removeProperty(key){offsets.delete(key);}},
    setPointerCapture(id){captures.add(id);},hasPointerCapture(id){return captures.has(id);},
    releasePointerCapture(id){captures.delete(id);},closest(){return this;},
    getBoundingClientRect:()=>({left:0,top:0,width:120,height:120})});
  const stick=control('stick'),brake=control('brake'),boost=control('boost');
  r.root.emit('pointerdown',{target:stick,pointerId:1,clientX:60,clientY:60});
  r.root.emit('pointermove',{pointerId:1,clientX:102,clientY:18});
  r.root.emit('pointerdown',{target:brake,pointerId:2});
  r.root.emit('pointerdown',{target:boost,pointerId:3});
  r.win.emit('keydown',{code:'KeyW'});
  assert.deepEqual(r.controls.sample(0),{steer:1,throttle:0,brake:1,boost:true},interruption);
  if(interruption==='visibilitychange') {r.root.hidden=true;r.root.emit(interruption);}
  else if(interruption==='screen-change') r.win.screen.orientation.emit('change');
  else r.win.emit(interruption);
  r.root.hidden=false;
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false},interruption);
  assert.equal(held.size,0,interruption+' held appearance');
  assert.equal(captures.size,0,interruption+' pointer capture');
  assert.equal(offsets.size,0,interruption+' puck offset');
  const rotation=interruption==='orientationchange'||interruption==='screen-change';
  assert.equal(r.pauses.length,rotation?0:1,interruption+' pause');
  if(rotation) r.tick(250);
  r.root.emit('pointermove',{pointerId:1,clientX:102,clientY:18});
  assert.equal(r.controls.sample(0).throttle,0,interruption+' stale move');
  r.root.emit('pointerdown',{target:stick,pointerId:4,clientX:30,clientY:90});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false},interruption+' fresh origin');
  r.root.emit('pointermove',{pointerId:4,clientX:72,clientY:48});
  assert.deepEqual(r.controls.sample(0),{steer:1,throttle:1,brake:0,boost:false},interruption+' fresh movement');
  assert.equal(permissionCalls,0,interruption+' manual mode sensor permission');
  checks+=10;
}

// W3C standard pad snapshots: analog precision, drift, arbitration and unplug.
{
  const r=rig();
  const pad={connected:true,mapping:'standard',axes:[.1],buttons:Array.from({length:16},()=>({value:0}))};
  let pads=[null,pad];
  r.win.navigator.getGamepads=()=>pads;
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  pad.axes[0]=.56; pad.buttons[7].value=.6;
  let input=r.controls.sample(0);
  assert.ok(Math.abs(input.steer-.5)<1e-12); assert.equal(input.throttle,.6);
  pad.buttons[6].value=.35; pad.buttons[0].value=1;
  input=r.controls.sample(0);
  assert.equal(input.throttle,0); assert.equal(input.brake,.35); assert.equal(input.boost,true);
  r.win.emit('keydown',{code:'KeyA'}); r.win.emit('keydown',{code:'KeyS'});
  input=r.controls.sample(0); assert.equal(input.steer,-1); assert.equal(input.brake,1);
  r.win.emit('keyup',{code:'KeyA'}); r.win.emit('keyup',{code:'KeyS'});
  pad.buttons[14].value=1; assert.equal(r.controls.sample(0).steer,-1);
  pad.mapping=''; assert.equal(r.controls.sample(0).throttle,0);
  pad.mapping='standard'; pad.connected=false;
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  pad.connected=true; pads=[]; assert.equal(r.controls.sample(0).boost,false);
  pads=[pad]; r.root.hasFocus=()=>false; assert.equal(r.controls.sample(0).brake,0);
  r.root.hasFocus=()=>true; r.root.hidden=true; assert.equal(r.controls.sample(0).brake,0);
  r.root.hidden=false; r.win.navigator.getGamepads=()=>{throw new Error('policy blocked');};
  assert.equal(r.controls.sample(0).brake,0);
  checks+=16;
}
{
  let enabled=false;
  const r=rig(90,undefined,true,()=>enabled);
  r.win.navigator.getGamepads=()=>[{connected:true,mapping:'standard',axes:[1],buttons:[]}];
  r.win.emit('keydown',{code:'KeyW'});
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false});
  enabled=true; assert.equal(r.controls.sample(0).throttle,0);
  r.win.emit('keydown',{code:'KeyW'}); assert.equal(r.controls.sample(0).throttle,1);
  enabled=false; assert.equal(r.controls.sample(0).throttle,0);
  checks+=4;
}
assert.deepEqual(screenGravity(0,0,90),{x:0,y:0,z:-1});
// Explicit landscape-left +90 degree pose: native gamma -45 means top up.
assert.ok(screenGravity(0,-45,90).y < -.7);
assert.ok(screenGravity(0,-20,90).y > screenGravity(0,-45,90).y);
assert.ok(screenGravity(15,-45,90).x > .25);
checks+=4;
console.log(JSON.stringify({status:'PASS',checks,angles:[90,-90,270],evidence:'Node synthetic poses and event adapter only; physical phone UNPROVEN'}));
