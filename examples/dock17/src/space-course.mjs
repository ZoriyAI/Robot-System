/** Original Dock-17 courses. Lane n cross tangent t = deck up u; bank is
 * incorporated in n/u. Geometry and features share one immutable page selection.
 * XG2's documented jump attitude/route variety informed the design vocabulary;
 * these analytic centre-lines and their feature sequences are authored here.
 */
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
const smooth=t=>{t=clamp(t,0,1);return t*t*(3-2*t);};
const freezeRows=rows=>Object.freeze(rows.map(row=>Object.freeze(row)));
export const COURSE_CATALOG=freezeRows([
 {id:'orbital',name:'Orbital',version:'dock17-orbital-1',description:'Dock leap, four bends and a 44 m vertical loop.'},
 {id:'relay',name:'Relay',version:'dock17-relay-1',description:'Three broad bends, a suspended relay crest and a return loop.'},
 {id:'eclipse',name:'Eclipse',version:'dock17-eclipse-1',description:'Six changing straights, two loops and a late launch across space.'}
]);
const profiles={
 orbital:{straights:[250,200,250,200],radius:40,angle:Math.PI/2,banks:[5,6,4,5],
  loops:[{straight:1,offset:40,radius:22}],gap:{straight:0,offset:150,length:34},
  rings:[{id:'leap-ring',gapOffset:18,d:2.8,height:3.8,radius:2.4,timeBonus:1.5,impulse:8},
   {id:'orbit-ring',s:745,d:-3.1,height:1.3,radius:2.1,timeBonus:1,impulse:8}],hills:[]},
 relay:{straights:[240,240,240],radius:50,angle:2*Math.PI/3,banks:[7,5,8],
  loops:[{straight:2,offset:50,radius:20}],gap:{straight:0,offset:118,length:30},
  rings:[{id:'relay-leap',gapOffset:16,d:-2.8,height:3.8,radius:2.4,timeBonus:1.5,impulse:8},
   {id:'relay-crest',straight:1,offset:115,d:3,height:1.3,radius:2.1,timeBonus:1,impulse:8},
   {id:'relay-return',straight:2,offset:220,d:-3,height:1.3,radius:2.1,timeBonus:1,impulse:8}],
  hills:[{straight:1,offset:10,length:220,height:18}]},
 eclipse:{straights:[180,160,140,180,160,140],radius:42,angle:Math.PI/3,banks:[4,8,6,4,8,6],
  loops:[{straight:0,offset:50,radius:18},{straight:4,offset:35,radius:24}],gap:{straight:1,offset:65,length:30},
  rings:[{id:'eclipse-leap',gapOffset:16,d:2.9,height:3.8,radius:2.4,timeBonus:1.5,impulse:8},
   {id:'eclipse-ridge',straight:2,offset:70,d:-3,height:1.3,radius:2.1,timeBonus:1,impulse:8},
   {id:'eclipse-loop-exit',straight:4,offset:225,d:3,height:1.3,radius:2.1,timeBonus:1,impulse:8}],
  hills:[{straight:2,offset:5,length:130,height:26}]}
};
/** Independent geometry instances are useful for inspection; production imports
 * below deliberately select once rather than switching an in-progress race. */
export function createCourse(requested='orbital'){
 const metadata=COURSE_CATALOG.find(course=>course.id===requested)??COURSE_CATALOG[0];
 const id=metadata.id,profile=profiles[id],segments=[];
 let x=0,z=0,heading=0,start=0;
 for(const [index,baseLength] of profile.straights.entries()){
  const loop=profile.loops.find(value=>value.straight===index);
  const length=baseLength+(loop?2*Math.PI*loop.radius:0);
  segments.push({start,length,x,z,heading,k:0,bank:0,width:7,loop});
  x+=Math.cos(heading)*baseLength;z+=Math.sin(heading)*baseLength;start+=length;
  const k=-1/profile.radius,arcLength=profile.radius*profile.angle;
  segments.push({start,length:arcLength,x,z,heading,k,bank:profile.banks[index]*Math.PI/180,width:6});
  x+=(Math.sin(heading+k*arcLength)-Math.sin(heading))/k;
  z+=(Math.cos(heading)-Math.cos(heading+k*arcLength))/k;
  heading+=k*arcLength;start+=arcLength;
 }
 // Keep established Orbital distance arithmetic and its stored record boundary.
 const length=id==='orbital'?900+4*(Math.PI*40/2)+44*Math.PI:start;
 const wrap=s=>((s%length)+length)%length;
 const loops=freezeRows(segments.filter(segment=>segment.loop).map(segment=>({
  s:segment.start+segment.loop.offset,endS:segment.start+segment.loop.offset+2*Math.PI*segment.loop.radius,radius:segment.loop.radius
 })));
 const gapStraight=segments[profile.gap.straight*2];
 const gapStart=gapStraight.start+profile.gap.offset;
 const recoveryRunUp=64;
 const gaps=freezeRows([{id:id==='orbital'?'dock-leap':id+'-leap',s:gapStart,endS:gapStart+profile.gap.length,
  rampStart:gapStart-30,landingEnd:gapStart+profile.gap.length+56,recoveryS:Math.max(gapStraight.start,gapStart-recoveryRunUp)}]);
 const rings=freezeRows(profile.rings.map(ring=>{
  const {gapOffset,straight,offset,...features}=ring;
  return {...features,s:gapOffset!==undefined?gapStart+gapOffset:straight!==undefined?segments[straight*2].start+offset:ring.s};
 }));
 const hills=profile.hills.map(hill=>({...hill,s:segments[hill.straight*2].start+hill.offset}));
 const entries=Object.freeze(segments.filter(segment=>segment.k).map(segment=>segment.start));
 const exits=Object.freeze(segments.filter(segment=>segment.k).map(segment=>segment.start+segment.length));
 const sectors=Object.freeze(id==='orbital'?[segments[2].start,segments[4].start,segments[6].start]:[length/4,length/2,length*3/4]);
 function sampleTrack(distance){
  const s=wrap(distance);let i=segments.findIndex(segment=>s<segment.start+segment.length);
  if(i<0)i=segments.length-1;
  const a=segments[i],u=s-a.start,h=a.heading+a.k*u;
  let horizontal=u,y=0,pitch=0,metric=1;
  if(a.loop){
   const v=u-a.loop.offset,loopLength=2*Math.PI*a.loop.radius;
   if(v>=0&&v<=loopLength){const theta=v/a.loop.radius;horizontal=a.loop.offset+a.loop.radius*Math.sin(theta);y=a.loop.radius*(1-Math.cos(theta));pitch=theta;}
   else if(v>loopLength)horizontal=u-loopLength;
  }
  for(const hill of hills){
   if(s>=hill.s&&s<hill.s+hill.length){
    const q=(s-hill.s)/hill.length,angle=Math.PI*q;
    y=hill.height*Math.sin(angle)**2;
    const slope=hill.height*Math.PI*Math.sin(2*angle)/hill.length;pitch=Math.atan(slope);metric=Math.hypot(1,slope);
   }
  }
  const gap=gaps[0];
  if(s>=gap.rampStart&&s<gap.s){const q=(s-gap.rampStart)/30;y=3.6*q*q;const slope=.24*q;pitch=Math.atan(slope);metric=Math.hypot(1,slope);}
  else if(s>=gap.s&&s<gap.endS)y=3.6;
  else if(s>=gap.endS&&s<gap.landingEnd){const q=(s-gap.endS)/56;y=3.6*(1-smooth(q));const slope=-21.6*q*(1-q)/56;pitch=Math.atan(slope);metric=Math.hypot(1,slope);}
  const px=a.k?a.x+(Math.sin(h)-Math.sin(a.heading))/a.k:a.x+Math.cos(h)*horizontal;
  const pz=a.k?a.z+(Math.cos(a.heading)-Math.cos(h))/a.k:a.z+Math.sin(h)*horizontal;
  let halfWidth=a.width,bank=a.bank;const blend=18,count=segments.length;
  if(u<blend/2){const prev=segments[(i+count-1)%count],t=smooth((u+blend/2)/blend);halfWidth=prev.width+(a.width-prev.width)*t;bank=prev.bank+(a.bank-prev.bank)*t;}
  else if(a.length-u<blend/2){const next=segments[(i+1)%count],t=smooth((u-a.length+blend/2)/blend);halfWidth=a.width+(next.width-a.width)*t;bank=a.bank+(next.bank-a.bank)*t;}
  const ch=Math.cos(h),sh=Math.sin(h),cp=Math.cos(pitch),sp=Math.sin(pitch),cb=Math.cos(bank),sb=Math.sin(bank);
  const rx=-sh,rz=ch,upx=-ch*sp,upy=cp,upz=-sh*sp;
  return {x:px,y,z:pz,tx:ch*cp,ty:sp,tz:sh*cp,nx:rx*cb+upx*sb,ny:upy*sb,nz:rz*cb+upz*sb,
   ux:upx*cb-rx*sb,uy:upy*cb,uz:upz*cb-rz*sb,halfWidth,curvature:a.k,bank,pitch,metric,
   deckGap:s>=gap.s&&s<gap.endS,layer:((a.loop&&y>12)||hills.some(hill=>s>=hill.s&&s<hill.s+hill.length&&y>12))?'orbital':'dock'};
 }
 function nextTurnDistance(s){const local=wrap(s),next=entries.find(entry=>entry>=local);return(next??entries[0]+length)-local;}
 return Object.freeze({COURSE_ID:id,COURSE_VERSION:metadata.version,TRACK_LENGTH:length,COURSE_GAPS:gaps,COURSE_LOOPS:loops,COURSE_LOOP:loops[0],
  SPACE_RINGS:rings,TURN_ENTRIES:entries,TURN_EXITS:exits,SECTOR_GATES:sectors,sampleTrack,nextTurnDistance});
}
// Reading the query once makes renderer, simulation, records and features agree.
const selection=new URLSearchParams(globalThis.location?.search??'').get('track');
const active=createCourse(selection);
export const {COURSE_ID,COURSE_VERSION,TRACK_LENGTH,COURSE_GAPS,COURSE_LOOPS,COURSE_LOOP,SPACE_RINGS,
 TURN_ENTRIES,TURN_EXITS,SECTOR_GATES,sampleTrack,nextTurnDistance}=active;
