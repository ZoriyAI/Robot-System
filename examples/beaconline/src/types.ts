export type Point = readonly [number, number];
export type Route = { points: Point[]; spans: number[]; total: number };
export type TowerKind = "pulse" | "arc" | "frost" | "barracks";
export type EnemyKind = "scout" | "ram" | "swarm" | "boss";
export type Tier = 1 | 2 | 3;
export type HeroKind = "mira" | "ivo";

export interface Enemy {
  kind: EnemyKind;
  route: number;
  distance: number;
  health: number;
  maxHealth: number;
  speed: number;
  armor: number;
  reward: number;
  slow: number;
  haltAt?: number;
  leak: number;
}

export interface Tower {
  at: Point;
  kind: TowerKind;
  level: Tier;
  cooldown: number;
  spent: number;
  guard?: { route: number; distance: number; health: number; recovery: number; engaged: number };
}

export interface TowerStats {
  range: number;
  damage: number;
  period: number;
  splash: number;
  slowSeconds: number;
  cost: number;
}

export interface Combat {
  enemies: Enemy[];
  towers: Tower[];
  shots: { from: Point; to: Point; kind: TowerKind; ttl: number }[];
  gold: number;
  lives: number;
  kills: number;
}

export type WaveGroup = [EnemyKind, number, number, number];
export interface Sector {
  name: string;
  story: string;
  routes: Point[][];
  pads: Point[];
  waves: WaveGroup[][];
}

export interface Profile {
  cleared: number;
  xp: number;
  best: number[];
  hero: HeroKind;
  music: boolean;
  effects: boolean;
  volume: number;
  reduceMotion: boolean;
}
