import type { Tower, TowerKind, TowerStats } from "./types";

export type Trait =
  | { kind: "pierce"; armorScale: number }
  | { kind: "spread"; targets: number; fraction: number }
  | { kind: "freeze"; every: number; seconds: number }
  | { kind: "chain"; targets: number; fraction: number; radius: number }
  | { kind: "shock"; seconds: number }
  | { kind: "squad"; capacity: number; health: number; recovery: number };

type Rank = {
  price: number;
  damage: number;
  range: number;
  period: number;
  splash?: number;
  slow?: number;
  trait: Trait;
};

type Specialization = {
  key: string;
  name: string;
  summary: string;
  mastery: string;
  ranks: readonly [Rank, Rank];
};

export const SPECIALIZATIONS: Record<TowerKind, readonly [Specialization, Specialization]> = {
  pulse: [
    { key:"marksman", name:"Серебряный дозор", summary:"Игнорирует 65% брони цели.",
      mastery:"Игнорирует 90% брони.",
      ranks:[
        {price:110,damage:91,range:222,period:.50,trait:{kind:"pierce",armorScale:.35}},
        {price:102,damage:118,range:245,period:.46,trait:{kind:"pierce",armorScale:.10}},
      ] },
    { key:"fletchers", name:"Ветрострелы", summary:"Залп по трём целям. Со «Шквалом» — по четырём.",
      mastery:"Ещё одна цель в залпе.",
      ranks:[
        {price:124,damage:69,range:204,period:.42,trait:{kind:"spread",targets:2,fraction:.55}},
        {price:112,damage:79,range:215,period:.38,trait:{kind:"spread",targets:3,fraction:.62}},
      ] },
  ],
  frost: [
    { key:"deepfreeze", name:"Ледяная корона", summary:"Каждый третий удар останавливает обычного врага на 1,5 с.",
      mastery:"Каждый второй удар останавливает на 1,8 с.",
      ranks:[
        {price:112,damage:58,range:196,period:.56,slow:3.5,trait:{kind:"freeze",every:3,seconds:1.5}},
        {price:105,damage:70,range:208,period:.51,slow:3.8,trait:{kind:"freeze",every:2,seconds:1.8}},
      ] },
    { key:"refraction", name:"Лунная призма", summary:"Чары перекидываются на второго противника рядом.",
      mastery:"Цепь достаёт ещё одного противника.",
      ranks:[
        {price:126,damage:65,range:198,period:.58,slow:3.25,trait:{kind:"chain",targets:1,fraction:.58,radius:58}},
        {price:116,damage:77,range:213,period:.52,slow:3.4,trait:{kind:"chain",targets:2,fraction:.62,radius:68}},
      ] },
  ],
  arc: [
    { key:"piercing", name:"Стальной пробой", summary:"Тяжёлые болты игнорируют 70% брони. Радиус попадания меньше.",
      mastery:"Игнорирует 90% брони и бьёт дальше.",
      ranks:[
        {price:126,damage:183,range:237,period:1.20,splash:64,trait:{kind:"pierce",armorScale:.30}},
        {price:116,damage:229,range:258,period:1.14,splash:68,trait:{kind:"pierce",armorScale:.10}},
      ] },
    { key:"tremor", name:"Гулкая баллиста", summary:"Широкий удар замедляет пеших на 1,6 с.",
      mastery:"Взрыв шире, замедление 2,4 с.",
      ranks:[
        {price:140,damage:140,range:218,period:1.08,splash:98,trait:{kind:"shock",seconds:1.6}},
        {price:129,damage:168,range:224,period:1.00,splash:114,trait:{kind:"shock",seconds:2.4}},
      ] },
  ],
  barracks: [
    { key:"patrol", name:"Лесной караул", summary:"Пять бойцов перекрывают широкую тропу.",
      mastery:"Шесть бойцов, восстановление за 4,3 с.",
      ranks:[
        {price:106,damage:24,range:138,period:.46,trait:{kind:"squad",capacity:5,health:276,recovery:5}},
        {price:96,damage:27,range:138,period:.46,trait:{kind:"squad",capacity:6,health:332,recovery:4.3}},
      ] },
    { key:"bastion", name:"Стража бастиона", summary:"Четыре бойца. 330 здоровья и восстановление за 3,5 с.",
      mastery:"418 здоровья, восстановление за 2,8 с.",
      ranks:[
        {price:116,damage:27,range:138,period:.46,trait:{kind:"squad",capacity:4,health:330,recovery:3.5}},
        {price:104,damage:32,range:138,period:.46,trait:{kind:"squad",capacity:4,health:418,recovery:2.8}},
      ] },
  ],
};

type TowerPath = Pick<Tower, "kind" | "level" | "branch">;

export function specializationFor(tower: TowerPath) {
  return tower.level >= 4 && tower.branch !== undefined
    ? SPECIALIZATIONS[tower.kind][tower.branch] : undefined;
}

export function traitFor(tower: TowerPath): Trait | undefined {
  return specializationFor(tower)?.ranks[tower.level === 5 ? 1 : 0].trait;
}

export function specializedStats(tower: TowerPath): TowerStats | undefined {
  const rank = specializationFor(tower)?.ranks[tower.level === 5 ? 1 : 0];
  if (!rank) return undefined;
  return {cost:rank.price,damage:rank.damage,range:rank.range,period:rank.period,
    splash:rank.splash ?? 0,slowSeconds:rank.slow ?? 0};
}
