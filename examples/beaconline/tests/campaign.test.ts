import assert from "node:assert/strict";
import { Battle } from "../src/battle";
import { BattleClock } from "../src/clock";
import { guardStats, INITIAL_PROFILE, SECTORS, statsFor, TECHNIQUES, validateSector } from "../src/content";
import { summarizeWave } from "../src/forecast";
import { combatStep, positionOn } from "../src/rules";
import { HEROES, purchaseTalent, restoreTalents, unspentXp } from "../src/heroes";
import type { Combat, Enemy, EnemyKind, HeroKind, Point, Profile, Route, Sector } from "../src/types";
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
  bolts:[], shots:[], embers:[], rewards:[], gold:0, lives:1, kills:0 };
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
  bolts:[],shots:[],embers:[],rewards:[],gold:0,lives:5,kills:0};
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

const fork: Sector = {
  name:"Две тропы", story:"", pads:[[240,150]], waves:[[]],
  routes:[[[0,90],[800,90]],[[0,210],[800,210]]],
};
const patrol = new Battle(fork, 0, "mira", 0);
assert.ok(patrol.build(0, "barracks"));
assert.ok(patrol.start());
const picket = patrol.builds.get(0)!.guard!;
assert.equal(picket.route, 0);
const held = {...walker, distance:picket.distance - 1};
patrol.board.enemies.push(held);
patrol.tick(.04);
assert.equal(held.distance, picket.distance);
assert.equal(patrol.orderGuards(0, [760,405]), false);
const beforeMarch = picket.health;
assert.ok(patrol.orderGuards(0, [276,211]));
assert.equal(picket.march?.target.route, 1);
const patrolTarget = picket.march!.target;
assert.equal(patrol.orderGuards(0, [760,405]), false);
assert.deepEqual(picket.march?.target, patrolTarget);
patrol.tick(.04);
assert.ok(held.distance > picket.distance, "the first route is released while soldiers march");
assert.equal(picket.health, beforeMarch);
for (let step = 0; step < 80; step++) patrol.tick(1 / 60);
assert.equal(picket.march, undefined);
assert.equal(picket.route, 1);
assert.ok(Math.abs(picket.distance - 276) < .001);
const stopped = {...walker, route:1, distance:picket.distance - 1};
patrol.board.enemies.push(stopped);
patrol.tick(.04);
assert.equal(stopped.distance, picket.distance);
picket.health = 0;
picket.recovery = 4;
assert.ok(patrol.orderGuards(0, [220,90]));
assert.equal(picket.route, 0);
assert.equal(picket.health, 0);
assert.equal(picket.recovery, 4);

const academy = new Battle(fork, 0, "mira", 0);
academy.board.gold = 1000;
assert.ok(academy.build(0, "pulse"));
assert.equal(academy.learnTechnique(0), false);
assert.ok(academy.upgrade(0));
assert.equal(academy.learnTechnique(0), false);
assert.ok(academy.upgrade(0));
const price = TECHNIQUES.pulse.cost;
const academyGold = academy.board.gold;
academy.board.gold = price - 1;
assert.equal(academy.learnTechnique(0), false);
assert.equal(academy.board.gold, price - 1);
academy.board.gold = academyGold;
assert.ok(academy.learnTechnique(0));
assert.equal(academy.board.gold, academyGold - price);
assert.equal(academy.learnTechnique(0), false);
assert.equal(academy.downgradeRefund(0), Math.floor((108 + price) * .55));
assert.ok(academy.downgrade(0));
assert.equal(academy.builds.get(0)?.technique, undefined);
assert.equal(academy.builds.get(0)?.spent, 129);

function combatFixture(tower: Combat["towers"][number], enemies: Enemy[]): Combat {
  return {enemies,towers:[tower],bolts:[],shots:[],embers:[],rewards:[],gold:0,lives:16,kills:0};
}
const troop = (distance: number, kind: EnemyKind = "scout"): Enemy => ({
  ...walker, kind, speed:0, distance, health:1000, maxHealth:1000, armor:0,
});
const shafts = combatFixture({at:[120,0],kind:"pulse",level:3,cooldown:0,spent:309,technique:true},
  [troop(180),troop(150),troop(110),troop(80),troop(470)]);
combatStep(shafts,[impactRoute],statsFor,1/60);
assert.equal(shafts.shots.length, 3);
assert.deepEqual(shafts.enemies.map(enemy => enemy.health), [936,965,965,1000,1000]);

const spell = combatFixture({at:[120,0],kind:"frost",level:3,cooldown:0,spent:325,technique:true},
  [{...troop(130),speed:18}]);
for (let shot = 0; shot < 3; shot++) {
  spell.towers[0].cooldown = 0;
  combatStep(spell,[impactRoute],statsFor,1/60);
  assert.equal(Boolean(spell.enemies[0].frozen), shot === 2);
}
const frozenAt = spell.enemies[0].distance;
for (let step = 0; step < 30; step++) combatStep(spell,[impactRoute],statsFor,1/60);
assert.equal(spell.enemies[0].distance, frozenAt);
spell.towers[0].technique = undefined;
for (let step = 0; step < 65; step++) combatStep(spell,[impactRoute],statsFor,1/60);
assert.ok(spell.enemies[0].distance > frozenAt);
const crown = {...troop(140,"boss"),speed:15};
spell.enemies = [crown];
spell.towers[0].technique = true;
spell.towers[0].frostCharge = 2;
spell.towers[0].cooldown = 0;
combatStep(spell,[impactRoute],statsFor,1/60);
assert.equal(crown.frozen, undefined);
assert.ok(crown.slow > 0);

const siege = combatFixture({at:[0,0],kind:"arc",level:3,cooldown:0,spent:406,technique:true},
  [troop(170),troop(164,"swarm"),troop(360)]);
combatStep(siege,[impactRoute],statsFor,1/60);
assert.equal(siege.embers.length, 0);
while (siege.bolts.length) combatStep(siege,[impactRoute],statsFor,1/60);
assert.equal(siege.embers.length, 1);
assert.deepEqual(siege.embers[0].at, [170,0]);
siege.towers.length = 0;
const landed = siege.enemies.map(enemy => enemy.health);
for (let step = 0; step < 5; step++) combatStep(siege,[impactRoute],statsFor,1/60);
assert.ok(siege.enemies[0].health < landed[0]);
assert.equal(siege.enemies[1].health, landed[1]);
assert.equal(siege.enemies[2].health, landed[2]);
for (let step = 0; step < 150; step++) combatStep(siege,[impactRoute],statsFor,1/60);
assert.equal(siege.embers.length, 0);

function guardDamage(specialized: boolean) {
  const defense = new Battle(fork,0,"mira",0);
  defense.board.gold = 1000;
  assert.ok(defense.build(0,"barracks"));
  assert.ok(defense.upgrade(0));
  assert.ok(defense.upgrade(0));
  if (specialized) assert.ok(defense.learnTechnique(0));
  assert.ok(defense.start());
  const unit = defense.builds.get(0)!.guard!;
  defense.board.enemies.push({...walker,distance:unit.distance - 1});
  const before = unit.health;
  defense.tick(.04);
  return before - unit.health;
}
assert.ok(Math.abs(guardDamage(true) - guardDamage(false) * .7) < 1e-8);

{
  const branches = new Battle(SECTORS[0], 0, "mira", 0);
  branches.board.gold = 1000;
  assert.ok(branches.build(1,"pulse"));
  assert.equal(branches.specialize(1,0),false);
  assert.ok(branches.upgrade(1));
  assert.ok(branches.upgrade(1));
  const before = branches.board.gold;
  assert.ok(branches.specialize(1,0));
  const tower = branches.builds.get(1)!;
  assert.equal(tower.level,4);
  assert.equal(tower.branch,0);
  assert.equal(branches.board.gold,before-110);
  assert.equal(branches.specialize(1,1),false);
  assert.ok(branches.upgrade(1));
  assert.equal(tower.level,5);
  assert.equal(statsFor(tower).damage,118);
  assert.equal(branches.board.gold,before-212);
  assert.ok(branches.downgrade(1));
  assert.equal(tower.branch,0);
  assert.ok(branches.downgrade(1));
  assert.equal(tower.branch,undefined);
  assert.ok(branches.specialize(1,1));
  assert.equal(tower.branch,1);
}

{
  const pathless = new Battle(SECTORS[0],0,"mira",0);
  assert.ok(pathless.build(1,"arc"));
  assert.ok(pathless.build(3,"pulse"));
  assert.ok(pathless.start());
  for(let tick=0;tick<117;tick++) pathless.tick(1/60);
  const stored = JSON.parse(JSON.stringify(pathless.checkpoint()));
  const resumed = Battle.restore(SECTORS[0],stored);
  assert.equal(resumed.builds.get(1),resumed.board.towers[0]);
  for(let tick=0;tick<240;tick++) {
    pathless.tick(1/60);
    resumed.tick(1/60);
  }
  assert.deepEqual(resumed.checkpoint(),pathless.checkpoint());
}

{
  const conditions = [
    {kind:"pulse", level:5, branch:0, at:[120,0], cooldown:0, spent:501},
    {kind:"pulse", level:5, branch:1, at:[120,0], cooldown:0, spent:501},
  ] as const;
  const focused = combatFixture({...conditions[0]},[troop(180),troop(150),troop(120),troop(90)]);
  focused.enemies[0].armor = 60;
  const volleys = combatFixture({...conditions[1]},focused.enemies.map(enemy=>({...enemy})));
  combatStep(focused,[impactRoute],statsFor,1/60);
  combatStep(volleys,[impactRoute],statsFor,1/60);
  assert.equal(focused.enemies[0].health,888);
  assert.equal(focused.shots.length,1);
  assert.equal(volleys.shots.length,4);
  assert.equal(volleys.enemies[3].health,951);
}

{
  const chain = combatFixture({kind:"frost",level:5,branch:1,at:[120,0],cooldown:0,spent:498},
    [troop(170),troop(138),troop(110),troop(85)]);
  combatStep(chain,[impactRoute],statsFor,1/60);
  assert.equal(chain.shots.length,3);
  assert.ok(chain.enemies[2].slow > 0);
  assert.equal(chain.enemies[3].health,1000);
  const fort = new Battle(fork,0,"mira",0);
  fort.board.gold=1000;
  assert.ok(fort.build(0,"barracks"));
  assert.ok(fort.upgrade(0) && fort.upgrade(0) && fort.specialize(0,1) && fort.upgrade(0));
  const guard = fort.builds.get(0)!.guard!;
  assert.equal(guard.health,418);
  assert.equal(guardStats(fort.builds.get(0)!).capacity,4);
  assert.equal(guardStats(fort.builds.get(0)!).recovery,2.8);
  assert.ok(fort.orderGuards(0,[270,210]));
}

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
