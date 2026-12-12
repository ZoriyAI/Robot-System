import { combatStep, positionOn } from "./rules";
import { ENEMIES, GUARDS, statsFor, TOWERS, XP_RANKS } from "./content";
import type { Combat, EnemyKind, HeroKind, Point, Route, Sector, Tower, TowerKind } from "./types";

export type Phase = "prep" | "wave" | "won" | "lost";
type Spawn = {at: number; kind: EnemyKind; route: number};

function toRoute(points: Point[]): Route {
  const spans = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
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

  constructor(readonly sector: Sector, readonly index: number, readonly hero: HeroKind, readonly baseXp: number) {
    this.routes = sector.routes.map(toRoute);
    this.board = {enemies: [], towers: [], shots: [], gold: [220, 245, 295][index], lives: 16, kills: 0};
  }

  get xp() { return this.baseXp + this.board.kills; }
  get rank() { return XP_RANKS.filter(xp => this.xp >= xp).length; }
  get radius() { return 77 + this.rank * 14; }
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
      if (tower.guard.health > 0) tower.guard.health += newMax - oldMax;
    }
    tower.spent += cost;
    this.board.gold -= cost;
    return true;
  }

  sell(slot: number): boolean {
    const tower = this.builds.get(slot);
    if (!this.canAct() || !tower) return false;
    this.builds.delete(slot);
    this.board.towers = this.board.towers.filter(item => item !== tower);
    this.board.gold += Math.floor(tower.spent * .55);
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

  cast(center: Point) {
    if (this.phase !== "wave" || this.ability > 0) return false;
    const rank = this.rank;
    const close = this.board.enemies.filter(enemy => {
      const point = positionOn(this.routes[enemy.route], enemy.distance);
      return Math.hypot(center[0] - point[0], center[1] - point[1]) <= this.radius;
    });
    if (!close.length) return false;
    for (const enemy of close) {
      enemy.health -= this.hero === "mira" ? 86 + rank * 24 : 44 + rank * 15;
      if (this.hero === "ivo") enemy.slow = Math.max(enemy.slow, 2 + rank * .7);
    }
    this.ability = Math.max(9, 16 - rank);
    return true;
  }

  tick(dt: number) {
    if (this.phase !== "wave") return;
    this.time += dt;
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
      this.wave++;
      this.board.gold += 35 + this.index * 7;
      this.phase = this.wave === this.sector.waves.length ? "won" : "prep";
    }
  }
}
