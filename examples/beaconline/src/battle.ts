import { combatStep, positionOn } from "./rules";
import { ENEMIES, GUARDS, SIZE, statsFor, TOWERS, XP_RANKS } from "./content";
import { distance, distanceFromShot, HEROES, NO_TALENTS } from "./heroes";
import type { Combat, EnemyKind, HeroKind, HeroTalents, Point, Route, Sector, Tower, TowerKind } from "./types";

export type Phase = "prep" | "wave" | "won" | "lost";
type Spawn = {at: number; kind: EnemyKind; route: number};
const refund = (invested: number) => Math.floor(invested * .55);

function toRoute(nodes: Point[]): Route {
  const points: Point[] = [nodes[0]];
  for (let i = 1; i < nodes.length - 1; i++) {
    const corner = nodes[i];
    const before = nodes[i - 1];
    const after = nodes[i + 1];
    const radius = Math.min(37, distance(corner, before) * .35, distance(corner, after) * .35);
    if (radius === 0) { points.push(corner); continue; }
    const between = (end: Point, ratio: number): Point => [
      corner[0] + (end[0] - corner[0]) * ratio,
      corner[1] + (end[1] - corner[1]) * ratio,
    ];
    const entry = between(before, radius / distance(corner, before));
    const exit = between(after, radius / distance(corner, after));
    points.push(entry);
    for (let step = 1; step <= 6; step++) {
      const t = step / 6;
      const u = 1 - t;
      points.push([u*u*entry[0] + 2*u*t*corner[0] + t*t*exit[0],
        u*u*entry[1] + 2*u*t*corner[1] + t*t*exit[1]]);
    }
  }
  points.push(nodes[nodes.length - 1]);
  const spans = points.slice(1).map((point, i) => distance(point, points[i]));
  return {points, spans, total: spans.reduce((sum, n) => sum + n, 0)};
}

export class Battle {
  readonly board: Combat;
  readonly routes: Route[];
  readonly builds = new Map<number, Tower>();
  wave = 0;
  phase: Phase = "prep";
  ability = 0;
  time = 0;
  waveTime = 0;
  private next = 0;
  private schedule: Spawn[] = [];
  heroAt: Point;
  destination: Point | null = null;
  heroStrike: { to: Point; ttl: number } | null = null;
  private attackCooldown = 0;

  constructor(readonly sector: Sector, readonly index: number, readonly hero: HeroKind, readonly baseXp: number,
    readonly talents: HeroTalents = NO_TALENTS) {
    this.routes = sector.routes.map(toRoute);
    const path = this.routes[0];
    const shelter = positionOn(path, path.total * .56);
    this.heroAt = [shelter[0], Math.max(30, shelter[1] - 45)];
    this.board = {enemies: [], towers: [], bolts: [], shots: [], rewards: [], gold: [220, 245, 295][index], lives: 16, kills: 0};
  }

  get xp() { return this.baseXp + this.board.kills; }
  get rank() { return XP_RANKS.filter(xp => this.xp >= xp).length; }
  get radius() { return HEROES[this.hero].radius + this.rank * 9 + this.talents.skill * 9; }
  get castRange() { return HEROES[this.hero].castRange + this.talents.skill * 12; }
  get pending() { return this.schedule.length - this.next; }
  get forecast() {
    return this.sector.waves[this.wave]?.reduce((count, group) => count + group[1], 0) ?? 0;
  }

  canAct() { return this.phase === "prep" || this.phase === "wave"; }

  build(slot: number, kind: TowerKind): boolean {
    const at = this.sector.pads[slot];
    const cost = TOWERS[kind].tiers[0].cost;
    if (!this.canAct() || !at || this.builds.has(slot) || this.board.gold < cost) return false;
    const tower: Tower = {at, kind, level: 1, cooldown: 0, spent: cost};
    if (kind === "barracks") {
      tower.guard = this.closestRallyPoint(at, statsFor(tower).range);
      if (!tower.guard) return false;
    }
    this.board.gold -= cost;
    this.builds.set(slot, tower);
    this.board.towers.push(tower);
    return true;
  }

  canPostGuards(slot: number): boolean {
    const pad = this.sector.pads[slot];
    return Boolean(pad && this.closestRallyPoint(pad, TOWERS.barracks.tiers[0].range));
  }

  private closestRallyPoint(point: Point, range: number): Tower["guard"] {
    let best: Tower["guard"];
    let nearest = range;
    this.routes.forEach((route, routeIndex) => {
      let offset = 0;
      route.spans.forEach((span, index) => {
        const [ax, ay] = route.points[index];
        const [bx, by] = route.points[index + 1];
        const fraction = ((point[0] - ax) * (bx - ax) + (point[1] - ay) * (by - ay)) / (span * span);
        const nextDistance = Math.max(36, Math.min(route.total - 36, offset + span * Math.max(0, Math.min(1, fraction))));
        offset += span;
        const at = positionOn(route, nextDistance);
        const separation = Math.hypot(point[0] - at[0], point[1] - at[1]);
        if (separation < nearest) {
          nearest = separation;
          best = { route: routeIndex, distance: nextDistance, health: GUARDS[0].health, recovery: 0, engaged: 0 };
        }
      });
    });
    return best;
  }

  private holdTheRoad(dt: number): void {
    for (const enemy of this.board.enemies) enemy.haltAt = undefined;
    for (const tower of this.board.towers) {
      const guard = tower.guard;
      if (!guard) continue;
      guard.engaged = 0;
      const unit = GUARDS[tower.level - 1];
      if (guard.health <= 0) {
        guard.recovery -= dt;
        if (guard.recovery <= 0) guard.health = unit.health;
        continue;
      }
      const incoming = this.board.enemies.filter(enemy =>
        enemy.kind !== "boss" && enemy.kind !== "swarm" && enemy.route === guard.route && enemy.health > 0 && enemy.haltAt === undefined &&
        enemy.distance <= guard.distance && enemy.distance + enemy.speed * dt >= guard.distance - 3
      ).sort((a, b) => b.distance - a.distance).slice(0, unit.capacity);
      guard.engaged = incoming.length;
      for (const enemy of incoming) {
        enemy.haltAt = guard.distance;
        enemy.health -= statsFor(tower).damage * dt;
        guard.health -= (enemy.kind === "ram" ? 18 : 11) * dt;
      }
      if (guard.health <= 0) guard.recovery = 5;
    }
  }

  upgradeCost(slot: number): number | null {
    const tower = this.builds.get(slot);
    if (!tower || tower.level === 3) return null;
    return TOWERS[tower.kind].tiers[tower.level === 1 ? 1 : 2].cost;
  }

  upgrade(slot: number): boolean {
    const tower = this.builds.get(slot);
    const cost = this.upgradeCost(slot);
    if (!this.canAct() || !tower || cost === null || this.board.gold < cost) return false;
    tower.level = tower.level === 1 ? 2 : 3;
    if (tower.guard) {
      const newMax = GUARDS[tower.level - 1].health;
      const oldMax = GUARDS[tower.level - 2].health;
      if (tower.guard.health > 0) tower.guard.health *= newMax / oldMax;
    }
    tower.spent += cost;
    this.board.gold -= cost;
    return true;
  }

  downgradeRefund(slot: number): number | null {
    const tower = this.builds.get(slot);
    if (!tower || tower.level === 1) return null;
    return refund(TOWERS[tower.kind].tiers[tower.level - 1].cost);
  }

  downgrade(slot: number): boolean {
    const tower = this.builds.get(slot);
    const returned = this.downgradeRefund(slot);
    if (!this.canAct() || !tower || returned === null) return false;
    const tierCost = TOWERS[tower.kind].tiers[tower.level - 1].cost;
    tower.level = tower.level === 3 ? 2 : 1;
    if (tower.guard && tower.guard.health > 0) {
      tower.guard.health *= GUARDS[tower.level - 1].health / GUARDS[tower.level].health;
      tower.guard.engaged = Math.min(tower.guard.engaged, GUARDS[tower.level - 1].capacity);
    }
    tower.spent -= tierCost;
    this.board.gold += returned;
    return true;
  }

  saleRefund(slot: number): number | null {
    const tower = this.builds.get(slot);
    return tower ? refund(tower.spent) : null;
  }

  sell(slot: number): boolean {
    const tower = this.builds.get(slot);
    const returned = this.saleRefund(slot);
    if (!this.canAct() || !tower || returned === null) return false;
    this.builds.delete(slot);
    this.board.towers = this.board.towers.filter(item => item !== tower);
    this.board.gold += returned;
    return true;
  }

  start(): boolean {
    const wave = this.sector.waves[this.wave];
    if (this.phase !== "prep" || !wave) return false;
    const times = this.routes.map(() => .4);
    this.schedule = [];
    for (const [kind, count, gap, route] of wave) {
      for (let i = 0; i < count; i++) {
        this.schedule.push({ at: times[route], kind, route });
        times[route] += gap;
      }
    }
    this.schedule.sort((a, b) => a.at - b.at);
    this.next = 0;
    this.waveTime = 0;
    for (const tower of this.board.towers) {
      if (tower.guard) {
        tower.guard.health = GUARDS[tower.level - 1].health;
        tower.guard.recovery = 0;
        tower.guard.engaged = 0;
      }
    }
    this.phase = "wave";
    return true;
  }

  moveHero(point: Point): boolean {
    if (!this.canAct() || !point.every(Number.isFinite)) return false;
    this.destination = [
      Math.max(23, Math.min(SIZE.width - 23, point[0])),
      Math.max(31, Math.min(SIZE.height - 23, point[1])),
    ];
    return true;
  }

  private stepHero(dt: number): void {
    const hero = HEROES[this.hero];
    if (this.destination) {
      const remaining = distance(this.heroAt, this.destination);
      const travel = hero.speed * dt;
      if (remaining <= travel) {
        this.heroAt = this.destination;
        this.destination = null;
      } else {
        this.heroAt = [
          this.heroAt[0] + (this.destination[0] - this.heroAt[0]) * travel / remaining,
          this.heroAt[1] + (this.destination[1] - this.heroAt[1]) * travel / remaining,
        ];
      }
    }
    if (this.heroStrike) {
      this.heroStrike.ttl -= dt;
      if (this.heroStrike.ttl <= 0) this.heroStrike = null;
    }
    this.attackCooldown = Math.max(0, this.attackCooldown - dt);
    if (this.phase !== "wave" || this.attackCooldown > 0) return;
    let range = hero.range;
    let target: Combat["enemies"][number] | undefined;
    let at: Point = this.heroAt;
    for (const enemy of this.board.enemies) {
      if (enemy.health <= 0 || (this.hero === "warrior" && enemy.kind === "swarm")) continue;
      const spot = positionOn(this.routes[enemy.route], enemy.distance);
      const separation = distance(this.heroAt, spot);
      if (separation <= range) {
        range = separation;
        target = enemy;
        at = spot;
      }
    }
    if (target) {
      const armorFactor = this.hero === "mira" || this.hero === "ivo" ? .30 : .74;
      target.health -= Math.max(1, hero.damage * (1 + .23 * this.talents.weapon) - target.armor * armorFactor);
      this.attackCooldown = hero.period;
      this.heroStrike = { to: at, ttl: .16 };
    }
  }

  cast(center: Point) {
    if (this.phase !== "wave" || this.ability > 0 || distance(this.heroAt, center) > this.castRange) return false;
    const hero = HEROES[this.hero];
    const rank = this.rank;
    const close = this.board.enemies.filter(enemy => {
      if (enemy.health <= 0 || (this.hero === "warrior" && enemy.kind === "swarm")) return false;
      const point = positionOn(this.routes[enemy.route], enemy.distance);
      const offset = hero.line ? distanceFromShot(point, this.heroAt, center) : distance(center, point);
      return offset <= this.radius;
    });
    if (!close.length) return false;
    for (const enemy of close) {
      enemy.health -= hero.spellDamage + rank * 18 + this.talents.skill * 30;
      if (hero.slow) enemy.slow = Math.max(enemy.slow, hero.slow + this.talents.skill * .32);
    }
    this.ability = Math.max(7, 16 - rank - this.talents.skill * 1.25);
    return true;
  }

  tick(dt: number) {
    if (!this.canAct()) return;
    this.stepHero(dt);
    this.time += dt;
    for (let i = this.board.rewards.length - 1; i >= 0; i--) {
      const coin = this.board.rewards[i];
      coin.ttl -= dt;
      if (coin.ttl <= 0) this.board.rewards.splice(i, 1);
    }
    if (this.phase !== "wave") return;
    this.waveTime += dt;
    this.ability = Math.max(0, this.ability - dt);
    while (this.next < this.schedule.length && this.schedule[this.next].at <= this.waveTime) {
      const {kind, route} = this.schedule[this.next++];
      const template = ENEMIES[kind];
      const health = Math.round(template.hp * (1 + .18 * this.index + .08 * this.wave));
      this.board.enemies.push({kind, route, distance: 0, health, maxHealth: health,
        speed: template.speed, armor: template.armor, reward: template.reward, slow: 0, leak: template.leak});
    }
    this.holdTheRoad(dt);
    combatStep(this.board, this.routes, statsFor, dt);
    if (this.board.lives <= 0) {
      this.board.lives = 0;
      this.phase = "lost";
    } else if (this.pending === 0 && this.board.enemies.length === 0) {
      this.board.bolts.length = 0;
      this.board.shots.length = 0;
      this.wave++;
      this.board.gold += 35 + this.index * 7;
      this.phase = this.wave === this.sector.waves.length ? "won" : "prep";
    }
  }
}
