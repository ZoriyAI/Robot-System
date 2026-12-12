import assert from "node:assert/strict";
import { Battle } from "../src/battle";
import { SECTORS, statsFor, validateSector } from "../src/content";
import { combatStep, positionOn } from "../src/rules";
import type { Combat, Enemy, Point, Route } from "../src/types";

const distance = (a: Point, b: Point) => Math.hypot(a[0]-b[0], a[1]-b[1]);
const path: Route = {points:[[0,0], [100,0], [100,100]], spans:[100,100], total:200};
assert.deepEqual(positionOn(path, 120), [100,20]);
assert.deepEqual(positionOn(path, -1), [0,0]);
assert.deepEqual(positionOn(path, 999), [100,100]);
assert.deepEqual(SECTORS.map(s => s.waves.length), [4,4,5]);
assert.ok(SECTORS.every(validateSector));
assert.equal(SECTORS[2].waves.at(-1)!.filter(g=>g[0]==="boss").reduce((n,g)=>n+g[1],0),1);

const marker: Enemy = {kind:"scout",route:0,distance:10,health:1,maxHealth:1,speed:2,armor:0,reward:13,slow:0,leak:1};
const isolated: Combat = { enemies:[marker], towers:[{at:[0,0],kind:"pulse",level:1,cooldown:0,spent:65}],
  shots:[], gold:0, lives:1, kills:0 };
combatStep(isolated, [path], statsFor, .04);
combatStep(isolated, [path], statsFor, .04);
assert.equal(isolated.gold,13);
assert.equal(isolated.kills,1);
assert.equal(isolated.enemies.length,0);

const lab = new Battle(SECTORS[0], 0, "mira", 0);
assert.ok(lab.build(0, "pulse"));
const after = lab.board.gold;
assert.equal(lab.build(0, "arc"), false);
assert.equal(lab.board.gold, after);
assert.ok(lab.upgrade(0));
assert.equal(lab.builds.get(0)?.level, 2);
assert.ok(lab.sell(0));
assert.equal(lab.board.towers.length, 0);
const defeat = new Battle(SECTORS[0],0,"mira",0);
for(let j=0;j<4&&defeat.canAct();j++){
  defeat.start();
  for(let i=0;i<3600&&defeat.phase==="wave";i++) defeat.tick(.04);
}
assert.equal(defeat.phase,"lost");

const result = [];
let xp = 0;
for (const [index, sector] of SECTORS.entries()) {
  const battle = new Battle(sector, index, index === 1 ? "ivo" : "mira", xp);
  const ranks=sector.pads.map((p,i)=>[i,battle.routes.reduce((coverage,route)=>{
    let local=0;
    for(let z=0;z<route.total;z+=30) if(distance(p,positionOn(route,z))<151) local++;
    return coverage+local;
  },0)]).sort((a,b)=>b[1]-a[1]).map(row=>row[0]);
  let casts=0;
  const buildPlan:string[]=[];
  for (let wave=0; wave<sector.waves.length; wave++) {
    buildPlan.push("wave:"+wave);
    for (const [i,pad] of ranks.entries()) {
      if (battle.builds.has(pad)) continue;
      const kind=i%3===0?"arc":i%3===1?"pulse":"frost";
      if(battle.build(pad,kind)) buildPlan.push("tower:"+pad+":"+kind);
    }
    for (const pad of ranks) {
      if(battle.upgrade(pad)) buildPlan.push("upgrade:"+pad);
    }
    assert.ok(battle.start());
    for (let tick=0;tick<4500&&battle.phase==="wave";tick++) {
      if(battle.ability===0 && battle.board.enemies.length>1) {
        const points=battle.board.enemies.map(e=>positionOn(battle.routes[e.route],e.distance));
        const best=points.map(p=>[p,points.filter(neighbor=>distance(neighbor,p)<battle.radius).length] as const)
          .sort((a,b)=>b[1]-a[1])[0];
        if(best&&best[1]>=2&&battle.cast(best[0])) casts++;
      }
      battle.tick(.04);
    }
    assert.notEqual(battle.phase,"lost",sector.name+" stage "+wave);
    assert.notEqual(battle.phase,"wave",sector.name+" step did not complete");
  }
  assert.equal(battle.phase,"won",sector.name);
  assert.ok(battle.board.lives>=1);
  assert.ok(casts>0);
  xp+=battle.board.kills+6*(index+1);
  result.push({name:sector.name,waves:battle.wave,lives:battle.board.lives,kills:battle.board.kills,hero:battle.hero,casts,buildPlan});
}
console.log(JSON.stringify({campaign:result}, null, 2));
