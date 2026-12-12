import assert from "node:assert/strict";
import { Battle } from "../src/battle";
import { BattleClock } from "../src/clock";
import { INITIAL_PROFILE, SECTORS, statsFor, validateSector } from "../src/content";
import { summarizeWave } from "../src/forecast";
import { combatStep, positionOn } from "../src/rules";
import { HEROES, purchaseTalent, restoreTalents, unspentXp } from "../src/heroes";
import type { Combat, Enemy, HeroKind, Point, Profile, Route, Sector } from "../src/types";
import { fieldSize, toField, toWorld, worldDirection } from "../src/view";

assert.deepEqual(fieldSize(true), {width:490, height:840});
for (const sector of SECTORS) {
  for (const point of sector.pads) {
    assert.deepEqual(toWorld(toField(point, true), true), point);
    assert.deepEqual(toWorld(toField(point, false), false), point);
  }
}
assert.deepEqual(worldDirection([55,0], true), [0,-55]);
assert.deepEqual(worldDirection([0,55], true), [55,-0]);

for (const frameRate of [30, 60, 120]) {
  const clock = new BattleClock();
  let ticks = 0;
  for (let frame = 0; frame < frameRate * 3; frame++)
    clock.advance(1 / frameRate, 1, step => { assert.equal(step, 1 / 60); ticks++; });
  assert.equal(ticks, 180, frameRate + " display cadence");
}

const distance = (a: Point, b: Point) => Math.hypot(a[0]-b[0], a[1]-b[1]);
const path: Route = {points:[[0,0], [100,0], [100,100]], spans:[100,100], total:200};
assert.deepEqual(positionOn(path, 120), [100,20]);
assert.deepEqual(positionOn(path, -1), [0,0]);
assert.deepEqual(positionOn(path, 999), [100,100]);
assert.deepEqual(SECTORS.map(s => s.waves.length), [4,4,5]);
assert.ok(SECTORS.every(validateSector));
assert.equal(SECTORS[2].waves.at(-1)!.filter(g=>g[0]==="boss").reduce((n,g)=>n+g[1],0),1);

const curved = new Battle({name:"Изгиб",story:"",routes:[[[0,0],[100,0],[100,100]]],pads:[],waves:[[]]},0,"mira",0).routes[0];
assert.ok(curved.total > 165 && curved.total < 200);
assert.deepEqual(positionOn(curved,0),[0,0]);
assert.deepEqual(positionOn(curved,curved.total),[100,100]);
const midpoint = positionOn(curved,curved.total / 2);
assert.ok(midpoint[0] < 100 && midpoint[1] > 0);

const rewards = { scout:12, ram:19, swarm:9, boss:95 };
assert.deepEqual(summarizeWave([["swarm",4,1,0],["ram",2,1,1],["swarm",1,1,1]], rewards), {
  types:[{kind:"swarm",count:5},{kind:"ram",count:2}],gold:83,lanes:2,
});
assert.deepEqual(summarizeWave([], rewards), { types:[], gold:0, lanes:0 });

const marker: Enemy = {kind:"scout",route:0,distance:10,health:1,maxHealth:1,speed:2,armor:0,reward:13,slow:0,leak:1};
const isolated: Combat = { enemies:[marker], towers:[{at:[0,0],kind:"pulse",level:1,cooldown:0,spent:65}],
  bolts:[], shots:[], rewards:[], gold:0, lives:1, kills:0 };
combatStep(isolated, [path], statsFor, .04);
combatStep(isolated, [path], statsFor, .04);
assert.equal(isolated.gold,13);
assert.equal(isolated.kills,1);
assert.deepEqual(isolated.rewards.map(coin => coin.gold), [13]);
assert.equal(isolated.enemies.length,0);

const impactRoute: Route = {points:[[0,0],[500,0]],spans:[500],total:500};
const target = {...marker,distance:130,health:70,maxHealth:70,speed:40};
const escapes = {...target, distance:105, speed:300};
const delayed = {...target,distance:124,speed:0,slow:.9};
const artillery: Combat = {enemies:[target,escapes,delayed],towers:[{at:[0,0],kind:"arc",level:1,cooldown:0,spent:100}],
  bolts:[],shots:[],rewards:[],gold:0,lives:5,kills:0};
combatStep(artillery,[impactRoute],statsFor,1/60);
assert.equal(artillery.bolts.length,1);
assert.equal(target.health,70);
assert.equal(artillery.gold,0);
for (let i=0;i<18;i++) combatStep(artillery,[impactRoute],statsFor,1/60);
assert.equal(artillery.bolts.length,0);
assert.equal(artillery.shots[0]?.splash,52);
assert.ok(target.health<70 && delayed.health<70);
assert.equal(escapes.health,70);

const lab = new Battle(SECTORS[0], 0, "mira", 0);
assert.ok(lab.build(0, "pulse"));
const after = lab.board.gold;
assert.equal(lab.build(0, "arc"), false);
assert.equal(lab.board.gold, after);
assert.ok(lab.upgrade(0));
assert.equal(lab.builds.get(0)?.level, 2);
assert.ok(lab.sell(0));
assert.equal(lab.board.towers.length, 0);
const resale = new Battle(SECTORS[0], 0, "mira", 0);
assert.ok(resale.build(0, "pulse"));
const available = resale.board.gold;
const cost = resale.upgradeCost(0)!;
assert.equal(resale.downgrade(0), false);
assert.ok(resale.upgrade(0));
assert.equal(resale.downgradeRefund(0), Math.floor(cost * .55));
assert.ok(resale.downgrade(0));
assert.equal(resale.board.gold, available - cost + Math.floor(cost * .55));
assert.equal(resale.builds.get(0)?.level, 1);
assert.equal(resale.saleRefund(0), Math.floor(65 * .55));
assert.ok(resale.sell(0));
assert.equal(resale.downgrade(0), false);
assert.ok(resale.board.gold < 220);
const garrison = new Battle({
  name:"Застава", story:"", routes:[[[0,100],[600,100]]], pads:[[200,140],[200,400]], waves:[[]],
}, 0, "mira", 0);
assert.equal(garrison.canPostGuards(1), false);
assert.equal(garrison.build(1, "barracks"), false);
assert.equal(garrison.board.gold, 220);
assert.equal(garrison.build(0, "barracks"), true);
assert.equal(garrison.start(), true);
const walker = { ...marker, health: 200, maxHealth: 200, distance: 199, speed: 50 };
const foot = [ { ...walker }, { ...walker }, { ...walker } ];
const boss: Enemy = { ...walker, kind: "boss" };
const imp: Enemy = { ...walker, kind: "swarm" };
garrison.board.enemies.push(...foot, boss, imp);
garrison.tick(.04);
assert.deepEqual(foot.map(unit => unit.distance), [200, 200, 201]);
assert.equal(boss.distance, 201);
assert.equal(imp.distance, 201);
const guard = garrison.builds.get(0)!.guard!;
assert.equal(guard.engaged, 2);
assert.ok(guard.health < 100);
const wornGuard = guard.health;
assert.ok(garrison.upgrade(0));
assert.equal(garrison.builds.get(0)?.level, 2);
assert.ok(garrison.downgrade(0));
assert.ok(Math.abs(guard.health - wornGuard) < 1e-9);
assert.ok(garrison.upgrade(0));
guard.health = 0;
guard.recovery = 5;
garrison.tick(.04);
assert.ok(foot[0].distance > 200);
assert.equal(guard.engaged, 0);

const classes: HeroKind[] = ["warrior", "mira", "archer"];
const operatorSector: Sector = { name:"Герои", story:"", routes:[[[0,100],[700,100]]],
  pads:[[200,142],[210,207]], waves:[[]] };
const training: Profile = { ...INITIAL_PROFILE, hero:"archer", xp:40, talents:{} };
assert.ok(purchaseTalent(training, "weapon"));
assert.ok(purchaseTalent(training, "skill"));
assert.equal(unspentXp(training), 12);
assert.equal(training.xp, 40);
assert.equal(purchaseTalent(training, "skill"), false);
assert.deepEqual(restoreTalents(training.talents, 40), { archer:{ weapon:1, skill:1 } });
assert.deepEqual(restoreTalents(undefined, 0), {});
assert.deepEqual(restoreTalents({ archer:{ weapon:99, skill:99 } }, 12), { archer:{ weapon:1, skill:0 } });

for (const kind of classes) {
  const hero = new Battle(operatorSector,
    0, kind, 35, { weapon:1, skill:1 });
  const initial = hero.heroAt;
  assert.ok(hero.moveHero([50, 100]));
  hero.tick(.1);
  assert.ok(distance(hero.heroAt, initial) > 0);
  assert.notDeepEqual(hero.heroAt, [50,100]);
  for (let tick=0; tick<100 && hero.destination; tick++) hero.tick(.04);
  assert.deepEqual(hero.heroAt, [50, 100]);
  const first: Enemy = { ...marker, distance:83, health:900, maxHealth:900, armor:30, speed:1 };
  const second: Enemy = { ...first, distance:100 };
  hero.board.enemies.push(first,second);
  assert.ok(hero.start());
  assert.equal(hero.cast([690,100]), false);
  const target:Point = [kind === "archer" ? 200 : 87,100];
  assert.ok(hero.cast(target));
  assert.ok(first.health < 900 && second.health < 900);
  if (kind==="warrior" || kind==="mira") assert.ok(first.slow > 0);
  else assert.equal(first.slow,0);
  assert.equal(hero.cast(target), false);
  const before = first.health + second.health;
  hero.tick(.05);
  assert.ok(first.health + second.health < before, kind + " basic attack in range");
}
assert.ok(HEROES.archer.range > HEROES.mira.range);
assert.ok(HEROES.mira.range > HEROES.warrior.range);

const economy = new Battle(operatorSector, 0, "warrior", 0);
assert.ok(economy.build(0, "pulse"));
const upgradePrice = economy.upgradeCost(0)!;
economy.board.gold = upgradePrice - 1;
assert.ok(economy.start());
assert.equal(economy.upgrade(0), false);
economy.board.enemies.push({ ...marker, health:0 }, { ...marker, distance:300, health:500, speed:0 });
economy.tick(.04);
assert.equal(economy.phase, "wave");
assert.equal(economy.board.gold, upgradePrice - 1 + marker.reward);
assert.deepEqual(economy.board.rewards.map(coin => coin.gold), [marker.reward]);
assert.ok(economy.upgrade(0));
assert.equal(economy.board.gold, marker.reward - 1);
assert.equal(economy.builds.get(0)?.level, 2);

const defeat = new Battle(SECTORS[0],0,"mira",0);
for(let j=0;j<4&&defeat.canAct();j++){
  defeat.start();
  for(let i=0;i<3600&&defeat.phase==="wave";i++) defeat.tick(.04);
}
assert.equal(defeat.phase,"lost");

const result = [];
let xp = 0;
for (const [index, sector] of SECTORS.entries()) {
  const battle = new Battle(sector, index, classes[index], xp);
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
      const order = index === 2 ? ["arc","pulse","frost","arc","barracks","pulse"] as const :
        ["arc","pulse","barracks","frost"] as const;
      const kind = order[i % order.length];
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
        if (best && best[1] >= 2) {
          if (distance(battle.heroAt, best[0]) > battle.castRange * .8) {
            battle.moveHero([best[0][0], best[0][1] - 21]);
          } else if (battle.cast(best[0])) casts++;
        }
      }
      battle.tick(.04);
    }
    assert.notEqual(battle.phase,"lost",sector.name+" stage "+wave);
    assert.notEqual(battle.phase,"wave",sector.name+" step did not complete");
  }
  assert.equal(battle.phase,"won",sector.name);
  assert.ok(battle.board.lives>=1);
  assert.ok(casts > 0, sector.name + " used " + battle.hero + " active skill");
  xp+=battle.board.kills+6*(index+1);
  result.push({name:sector.name,waves:battle.wave,lives:battle.board.lives,kills:battle.board.kills,hero:battle.hero,casts,buildPlan});
}
console.log(JSON.stringify({campaign:result}, null, 2));
