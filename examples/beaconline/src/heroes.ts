import type { HeroKind, HeroTalents, Point, Profile, TalentKind } from "./types";

export const HERO_ORDER: HeroKind[] = ["warrior", "mira", "archer", "ivo"];
export const TALENT_COSTS: Record<TalentKind, readonly number[]> = { weapon: [12, 24, 42], skill: [16, 30, 48] };
export const TALENTS: TalentKind[] = ["weapon", "skill"];
export const NO_TALENTS: HeroTalents = { weapon: 0, skill: 0 };

type Hero = {
  name: string; title: string; power: string; description: string; color: string; fieldArt: string;
  speed: number; range: number; damage: number; period: number; castRange: number; radius: number;
  spellDamage: number; slow: number; line: boolean;
};

export const HEROES: Record<HeroKind, Hero> = {
  warrior: {
    name: "Радан", title: "Воин", power: "Лунный топот",
    description: "Сражается вблизи. Топот ранит и задерживает пеших врагов рядом.",
    color: "#ffc58a", fieldArt: "hero-warrior", speed: 148, range: 45, damage: 31, period: .77,
    castRange: 88, radius: 63, spellDamage: 101, slow: 1.9, line: false,
  },
  mira: {
    name: "Мира", title: "Маг", power: "Лунная вспышка",
    description: "Обжигает группу противников. Лучше всего действует на тесных поворотах.",
    color: "#c9a8ff", fieldArt: "hero-mage", speed: 135, range: 129, damage: 23, period: .82,
    castRange: 245, radius: 78, spellDamage: 108, slow: .45, line: false,
  },
  archer: {
    name: "Лиора", title: "Лучник", power: "Лазурный прокол",
    description: "Бьёт издалека. Прицельная стрела проходит через строй и пробивает броню.",
    color: "#a9ead9", fieldArt: "hero-archer", speed: 164, range: 178, damage: 18, period: .69,
    castRange: 345, radius: 30, spellDamage: 128, slow: 0, line: true,
  },
  ivo: {
    name: "Иво", title: "Маг ледяных печатей", power: "Ледяная печать",
    description: "Ранит и надолго замедляет группу. Открывается после первой победы.",
    color: "#a9cbff", fieldArt: "hero-ivo", speed: 130, range: 130, damage: 19, period: .81,
    castRange: 255, radius: 89, spellDamage: 64, slow: 2.8, line: false,
  },
};

export function talentPrice(kind: TalentKind, level: number): number | null {
  return TALENT_COSTS[kind][level] ?? null;
}

export function unspentXp(profile: Pick<Profile, "xp" | "talents">): number {
  const paid = HERO_ORDER.reduce((all, hero) => all + TALENTS.reduce((one, kind) =>
    one + TALENT_COSTS[kind].slice(0, profile.talents[hero]?.[kind] ?? 0).reduce((sum, value) => sum + value, 0), 0), 0);
  return Math.max(0, profile.xp - paid);
}

export function restoreTalents(input: Profile["talents"] | undefined, xp: number): Profile["talents"] {
  const talents: Profile["talents"] = {};
  let available = xp;
  for (const hero of HERO_ORDER) {
    const costs = { ...NO_TALENTS };
    for (const kind of TALENTS) {
      const raw = input?.[hero]?.[kind];
      const requested = typeof raw === "number" && Number.isInteger(raw) ? raw : 0;
      for (const price of TALENT_COSTS[kind]) {
        if (costs[kind] >= requested || price > available) break;
        costs[kind]++;
        available -= price;
      }
    }
    if (costs.weapon || costs.skill) talents[hero] = costs;
  }
  return talents;
}

export function purchaseTalent(profile: Profile, kind: TalentKind): boolean {
  const talent = profile.talents[profile.hero] ?? { ...NO_TALENTS };
  const price = talentPrice(kind, talent[kind]);
  if (price === null || price > unspentXp(profile)) return false;
  talent[kind]++;
  profile.talents[profile.hero] = talent;
  return true;
}

export function distance(a: Point, b: Point): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

export function distanceFromShot(point: Point, from: Point, to: Point): number {
  const dx = to[0] - from[0];
  const dy = to[1] - from[1];
  const lengthSquared = dx * dx + dy * dy;
  if (!lengthSquared) return distance(point, from);
  const progress = ((point[0] - from[0]) * dx + (point[1] - from[1]) * dy) / lengthSquared;
  if (progress < 0 || progress > 1) return Infinity;
  return distance(point, [from[0] + progress * dx, from[1] + progress * dy]);
}
