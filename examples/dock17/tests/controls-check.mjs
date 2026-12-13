import assert from 'node:assert/strict';
import { createControls, screenGravity } from '../src/controls.mjs';

// A synthetic DOM and clock prove the actual public control adapter, not a phone.
class Surface extends EventTarget {
  emit(type, values = {}) { const e = new Event(type, {cancelable:true}); for(const [key,value] of Object.entries(values)) Object.defineProperty(e,key,{value}); this.dispatchEvent(e); }
}
function rig(angle = 90, permission, secure = true) {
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
    DeviceOrientationEvent: permission ? {requestPermission:permission} : {}, navigator:{userActivation:{isActive:true}} });
  Object.assign(root,{defaultView:win,hidden:false});
  const messages = [], pauses = [], states = [];
  const controls = createControls({root,onMessage:s=>messages.push(s),onPause:s=>pauses.push(s),onTiltState:s=>states.push(s)});
  // Invert native gravity for a desired screen-relative vector; independent of Euler aliases.
  function gravity(x,y,z) {
    const a=angle*Math.PI/180, nx=x*Math.cos(a)+y*Math.sin(a), ny=-x*Math.sin(a)+y*Math.cos(a);
    win.emit('deviceorientation',{beta:Math.asin(-ny)*180/Math.PI,gamma:Math.atan2(nx,-z)*180/Math.PI});
  }
  function pose(roll=0,pitch=-Math.PI/4) { gravity(Math.sin(roll),Math.cos(roll)*Math.sin(pitch),-Math.cos(roll)*Math.cos(pitch)); }
  return {win,root,controls,messages,pauses,states,pose,tick};
}
let checks=0;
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
  r.pose(.3);
  assert.ok(r.controls.sample(0).steer>.6);
  for (let i=0; i<7; i++) {
    r.tick(1000);
    r.win.emit('devicemotion',{accelerationIncludingGravity:{x:0,y:0,z:9.8}});
  }
  assert.ok(r.controls.sample(0).steer>.6);
  checks+=4;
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
  assert.equal(r.states.at(-1),'off');
  assert.equal(r.controls.sample(0).steer,0);
  assert.match(r.messages.at(-1),/Экран повёрнут/);
  checks+=3;
}
{
  const r=rig(); await r.controls.enableTilt(); for(let i=0;i<14;i++){r.tick(50);r.pose(i%2?.2:0);}
  assert.equal(r.controls.calibrate(),false); assert.equal(r.controls.sample(0).steer,0); checks++;
  r.win.emit('keydown',{code:'ArrowUp'}); r.win.emit('keydown',{code:'ArrowRight'});
  assert.equal(r.controls.sample(0).throttle,1); assert.equal(r.controls.sample(0).steer,1);
  r.root.hidden=true; r.root.emit('visibilitychange');
  assert.deepEqual(r.controls.sample(0),{steer:0,throttle:0,brake:0,boost:false}); assert.equal(r.pauses.length,1); checks++;
}
assert.deepEqual(screenGravity(0,0,90),{x:0,y:0,z:-1});
// Explicit landscape-left +90 degree pose: native gamma -45 means top up.
assert.ok(screenGravity(0,-45,90).y < -.7);
assert.ok(screenGravity(0,-20,90).y > screenGravity(0,-45,90).y);
assert.ok(screenGravity(15,-45,90).x > .25);
checks+=4;
console.log(JSON.stringify({status:'PASS',checks,angles:[90,-90,270],evidence:'Node synthetic poses and event adapter only; physical phone UNPROVEN'}));
