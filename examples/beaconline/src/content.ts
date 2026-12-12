import draft from "./campaign.json";
import { specializedStats, traitFor } from "./specializations";
import type { EnemyKind, Profile, Sector, Tower, TowerKind, TowerStats } from "./types";

export const SIZE = { width: 840, height: 490 };
export const TOWERS: Record<TowerKind, {
  name: string; symbol: string; description: string; color: string; tiers: [TowerStats, TowerStats, TowerStats];
}> = {
  pulse: {
    name: "Лучники", symbol: "➶", description: "Быстрые выстрелы в одну цель.", color: "#a1ed9c",
    tiers: [
      { cost: 65, damage: 22, range: 150, period: .52, splash: 0, slowSeconds: 0 },
      { cost: 64, damage: 39, range: 171, period: .47, splash: 0, slowSeconds: 0 },
      { cost: 108, damage: 64, range: 195, period: .40, splash: 0, slowSeconds: 0 },
    ],
  },
  arc: {
    name: "Баллиста", symbol: "◆", description: "Тяжёлый болт задевает врагов вокруг цели.", color: "#ffbd68",
    tiers: [
      { cost: 100, damage: 53, range: 168, period: 1.26, splash: 52, slowSeconds: 0 },
      { cost: 88, damage: 82, range: 183, period: 1.13, splash: 68, slowSeconds: 0 },
      { cost: 126, damage: 129, range: 210, period: 1.04, splash: 85, slowSeconds: 0 },
    ],
  },
  frost: {
    name: "Маги", symbol: "❋", description: "Морозные чары пробивают броню и замедляют.", color: "#b7afff",
    tiers: [
      { cost: 78, damage: 14, range: 146, period: .72, splash: 0, slowSeconds: 1.75 },
      { cost: 65, damage: 28, range: 167, period: .63, splash: 0, slowSeconds: 2.5 },
      { cost: 102, damage: 48, range: 183, period: .54, splash: 0, slowSeconds: 3.25 },
    ],
  },
  barracks: {
    name: "Казарма", symbol: "⛨", description: "Щитоносцы держат выбранный участок тропы и задерживают пеших.", color: "#f6d790",
    tiers: [
      { cost: 82, damage: 9, range: 138, period: .52, splash: 0, slowSeconds: 0 },
      { cost: 76, damage: 14, range: 138, period: .50, splash: 0, slowSeconds: 0 },
      { cost: 105, damage: 20, range: 138, period: .46, splash: 0, slowSeconds: 0 },
    ],
  },
};

export const TECHNIQUES = {
  pulse: { name:"Лунный шквал", cost:72, extraTargets:2, fraction:.55,
    description:"Залп задевает до двух других врагов. Дополнительная стрела наносит 55% урона." },
  frost: { name:"Стеклянный лёд", cost:80, every:3, duration:1.1,
    description:"Каждый третий удар останавливает обычного врага на 1,1 с. На босса действует обычное замедление." },
  arc: { name:"Тлеющий след", cost:92, duration:2.4, damagePerSecond:18, radiusFactor:.72,
    description:"Болт оставляет огонь на 2,4 с. Пешие получают 18 урона в секунду. Крылатые бесы пролетают над огнём." },
  barracks: { name:"Лунный заслон", cost:60, damageFactor:.7,
    description:"Отряд на позиции получает на 30% меньше урона в схватке." },
} as const;

export const GUARDS = [
  { capacity: 2, health: 100 }, { capacity: 3, health: 160 }, { capacity: 4, health: 230 },
] as const;

export const ENEMIES: Record<EnemyKind, { hp: number; speed: number; armor: number; reward: number; leak: number; color: string }> = {
  scout: { hp: 74, speed: 73, armor: 1, reward: 12, leak: 1, color: "#ff987b" },
  ram: { hp: 164, speed: 53, armor: 8, reward: 19, leak: 2, color: "#ffbc63" },
  swarm: { hp: 44, speed: 88, armor: 0, reward: 9, leak: 1, color: "#db8bff" },
  boss: { hp: 1450, speed: 36, armor: 13, reward: 95, leak: 8, color: "#ff506b" },
};

export const XP_RANKS = [0, 18, 45, 80, 125];
export const SCENE_KEYS = ["moon-grove", "ashen-pass", "rift-heart"];
export const SCENE_COLORS = ["#d6dc91", "#ffc06e", "#d3a9ff"];

export const SECTORS = draft.levels as unknown as Sector[];
type TowerPath = Pick<Tower, "kind" | "level" | "branch">;

export function statsFor(tower: TowerPath): TowerStats {
  return specializedStats(tower) ?? TOWERS[tower.kind].tiers[Math.min(tower.level,3) - 1];
}

export function guardStats(tower: TowerPath): {capacity:number; health:number; recovery:number} {
  const trait = traitFor(tower);
  if (trait?.kind === "squad") return trait;
  return {...GUARDS[Math.min(tower.level,3) - 1], recovery:5};
}

export const INITIAL_PROFILE: Profile = {
  cleared: 0, xp: 0, best: [0, 0, 0], hero: "mira", talents: {}, music: false, effects: true, volume: .48, reduceMotion: false,
};

export function validateSector(sector: Sector): boolean {
  const pointValid = (p: readonly number[]) => p.length === 2 && p[0] >= 0 && p[0] <= SIZE.width && p[1] >= 0 && p[1] <= SIZE.height;
  return sector.routes.length > 0 && sector.routes.every(route => route.length > 2 && route.every(pointValid) &&
    route.every((p, i) => i === 0 || p[0] !== route[i - 1][0] || p[1] !== route[i - 1][1])) &&
    sector.pads.length >= 6 && sector.pads.every(pointValid) && sector.waves.length >= 3 &&
    sector.waves.every(wave => wave.length > 0 && wave.every(([kind, count, gap, route]) =>
      Object.hasOwn(ENEMIES, kind) && Number.isInteger(count) && count > 0 && gap > 0 && Number.isInteger(route) && route >= 0 && route < sector.routes.length));
}
