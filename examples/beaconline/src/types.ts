export type Point = readonly [number, number];
export type Route = { points: Point[]; spans: number[]; total: number };
export type TowerKind = "pulse" | "arc" | "frost" | "barracks";
export type EnemyKind = "scout" | "ram" | "swarm" | "boss";
export type Tier = 1 | 2 | 3 | 4 | 5;
export type BranchChoice = 0 | 1;
export type HeroKind = "mira" | "ivo" | "warrior" | "archer";
export type TalentKind = "weapon" | "skill";
export type HeroTalents = Record<TalentKind, number>;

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
  frozen?: number;
  haltAt?: number;
  leak: number;
}

export interface RallyPoint { route: number; distance: number }

export interface Guard extends RallyPoint {
  health: number;
  recovery: number;
  engaged: number;
  march?: { at: Point; target: RallyPoint };
}

export interface Tower {
  at: Point;
  kind: TowerKind;
  level: Tier;
  branch?: BranchChoice;
  cooldown: number;
  spent: number;
  technique?: true;
  frostCharge?: number;
  guard?: Guard;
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
  bolts: { from: Point; to: Point; seconds: number; remaining: number; splash: number; damage: number; armorScale?: number; shockSeconds?: number; ignites?: true }[];
  shots: { from: Point; to: Point; kind: TowerKind; ttl: number; splash: number }[];
  embers: { at: Point; radius: number; ttl: number }[];
  rewards: { at: Point; gold: number; ttl: number }[];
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
  talents: Partial<Record<HeroKind, HeroTalents>>;
  music: boolean;
  effects: boolean;
  volume: number;
  reduceMotion: boolean;
}
