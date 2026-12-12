import { combatStep, positionOn } from "./rules";
import { ENEMIES, statsFor, TOWERS, XP_RANKS } from "./content";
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
    this.board.gold -= cost;
    this.builds.set(slot, tower);
    this.board.towers.push(tower);
    return true;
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
