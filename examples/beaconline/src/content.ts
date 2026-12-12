import draft from "./campaign.json";
import type { EnemyKind, HeroKind, Profile, Sector, Tower, TowerKind, TowerStats } from "./types";

export const SIZE = { width: 840, height: 490 };
export const TOWERS: Record<TowerKind, {
  name: string; symbol: string; description: string; color: string; tiers: [TowerStats, TowerStats, TowerStats];
}> = {
  pulse: {
    name: "Импульс", symbol: "●", description: "Частый огонь по одной цели.", color: "#5ef1d2",
    tiers: [
      { cost: 65, damage: 22, range: 150, period: .52, splash: 0, slowSeconds: 0 },
      { cost: 64, damage: 39, range: 171, period: .47, splash: 0, slowSeconds: 0 },
      { cost: 108, damage: 64, range: 195, period: .40, splash: 0, slowSeconds: 0 },
    ],
  },
  arc: {
    name: "Дуга", symbol: "◆", description: "Мощный разряд задевает группу.", color: "#ffbd68",
    tiers: [
      { cost: 100, damage: 53, range: 168, period: 1.26, splash: 52, slowSeconds: 0 },
      { cost: 88, damage: 82, range: 183, period: 1.13, splash: 68, slowSeconds: 0 },
      { cost: 126, damage: 129, range: 210, period: 1.04, splash: 85, slowSeconds: 0 },
    ],
  },
  frost: {
    name: "Иней", symbol: "❋", description: "Замедляет передовые машины.", color: "#c2a8ff",
    tiers: [
      { cost: 78, damage: 14, range: 146, period: .72, splash: 0, slowSeconds: 1.75 },
      { cost: 65, damage: 28, range: 167, period: .63, splash: 0, slowSeconds: 2.5 },
      { cost: 102, damage: 48, range: 183, period: .54, splash: 0, slowSeconds: 3.25 },
    ],
  },
};

export const ENEMIES: Record<EnemyKind, { hp: number; speed: number; armor: number; reward: number; leak: number; color: string }> = {
  scout: { hp: 74, speed: 73, armor: 1, reward: 12, leak: 1, color: "#ff987b" },
  ram: { hp: 164, speed: 53, armor: 8, reward: 19, leak: 2, color: "#ffbc63" },
  swarm: { hp: 44, speed: 88, armor: 0, reward: 9, leak: 1, color: "#db8bff" },
  boss: { hp: 1450, speed: 36, armor: 13, reward: 95, leak: 8, color: "#ff506b" },
};

export const HEROES: Record<HeroKind, {name: string; title: string; power: string; description: string; color: string}> = {
  mira: {name: "Мира", title: "Оператор маяка", power: "Сигнальная вспышка",
    description: "Наносит урон всем машинам в зоне. Каждый ранг усиливает вспышку.", color: "#84ffd8"},
  ivo: {name: "Иво", title: "Инженер шлюзов", power: "Поле стазиса",
    description: "Ранит и замедляет группу. С рангом растут радиус и время замедления.", color: "#c9b5ff"},
};
export const XP_RANKS = [0, 18, 45, 80, 125];
export const SCENE_KEYS = ["coast", "canal", "storm"];
export const SCENE_COLORS = ["#5ef1d2", "#bdadff", "#ffbd68"];

export const SECTORS = draft.levels as unknown as Sector[];
export function statsFor(tower: Tower): TowerStats { return TOWERS[tower.kind].tiers[tower.level - 1]; }

export const INITIAL_PROFILE: Profile = {
  cleared: 0, xp: 0, best: [0, 0, 0], hero: "mira", music: false, effects: true, volume: .48, reduceMotion: false,
};

export function validateSector(sector: Sector): boolean {
  const pointValid = (p: readonly number[]) => p.length === 2 && p[0] >= 0 && p[0] <= SIZE.width && p[1] >= 0 && p[1] <= SIZE.height;
  return sector.routes.length > 0 && sector.routes.every(route => route.length > 2 && route.every(pointValid) &&
    route.every((p, i) => i === 0 || p[0] !== route[i - 1][0] || p[1] !== route[i - 1][1])) &&
    sector.pads.length >= 6 && sector.pads.every(pointValid) && sector.waves.length >= 3 &&
    sector.waves.every(wave => wave.length > 0 && wave.every(([kind, count, gap, route]) =>
      Object.hasOwn(ENEMIES, kind) && Number.isInteger(count) && count > 0 && gap > 0 && Number.isInteger(route) && route >= 0 && route < sector.routes.length));
}
