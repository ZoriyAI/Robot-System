import { Battle } from "./battle";
import { SECTORS, TOWERS } from "./content";
import type { BranchChoice, Point, TowerKind } from "./types";

export const RULESET = "grove-1";
export const MAX_STEPS = 36_000;
export const MAX_ORDERS = 600;

export type Order =
  | ["build", number, TowerKind]
  | ["upgrade" | "downgrade" | "technique" | "sell", number]
  | ["specialize", number, BranchChoice]
  | ["rally", number, Point]
  | ["move" | "cast", Point]
  | ["wave"];

export type Attempt = {
  rules: typeof RULESET;
  steps: number;
  orders: { at: number; order: Order }[];
};
export type Score = { lives: number; kills: number; steps: number };

export function rankedGrove() {
  return new Battle(SECTORS[0],0,"mira",0);
}

export function issue(battle: Battle, order: Order): boolean {
  switch (order[0]) {
    case "build": return battle.build(order[1],order[2]);
    case "upgrade": return battle.upgrade(order[1]);
    case "specialize": return battle.specialize(order[1],order[2]);
    case "technique": return battle.learnTechnique(order[1]);
    case "downgrade": return battle.downgrade(order[1]);
    case "sell": return battle.sell(order[1]);
    case "rally": return battle.orderGuards(order[1],order[2]);
    case "move": return battle.moveHero(order[1]);
    case "cast": return battle.cast(order[1]);
    case "wave": return battle.start();
  }
}

const validSlot = (value: unknown) => typeof value === "number" && Number.isInteger(value) && value >= 0 && value < SECTORS[0].pads.length;
const validPoint = (value: unknown) => Array.isArray(value) && value.length === 2 &&
  value.every(coord => typeof coord === "number" && Number.isFinite(coord) && coord >= -1600 && coord <= 1600);

function validOrder(order: unknown): order is Order {
  if (!Array.isArray(order)) return false;
  switch (order[0]) {
    case "build": return order.length === 3 && validSlot(order[1]) && Object.hasOwn(TOWERS,order[2]);
    case "upgrade":
    case "technique":
    case "downgrade":
    case "sell": return order.length === 2 && validSlot(order[1]);
    case "specialize": return order.length === 3 && validSlot(order[1]) && (order[2] === 0 || order[2] === 1);
    case "rally": return order.length === 3 && validSlot(order[1]) && validPoint(order[2]);
    case "move":
    case "cast": return order.length === 2 && validPoint(order[1]);
    case "wave": return order.length === 1;
    default: return false;
  }
}

export function validAttempt(supplied: unknown): supplied is Attempt {
  if (!supplied || typeof supplied !== "object") return false;
  const attempt = supplied as Attempt;
  if (attempt.rules !== RULESET || !Number.isInteger(attempt.steps) || attempt.steps < 0 ||
      attempt.steps > MAX_STEPS || !Array.isArray(attempt.orders) || attempt.orders.length > MAX_ORDERS) return false;
  let previous = 0;
  return attempt.orders.every(event => {
    if (!event || !Number.isInteger(event.at) || event.at < previous || event.at > attempt.steps || !validOrder(event.order))
      return false;
    previous = event.at;
    return true;
  });
}

export function verifyAttempt(supplied: unknown): Score | null {
  if (!validAttempt(supplied)) return null;
  const battle = rankedGrove();
  let next = 0;
  for (let step = 0; step <= supplied.steps; step++) {
    while (supplied.orders[next]?.at === step) {
      if (!battle.canAct() || !issue(battle,supplied.orders[next].order)) return null;
      next++;
    }
    if (!battle.canAct()) {
      return battle.phase === "won" && step === supplied.steps && next === supplied.orders.length
        ? {lives:battle.board.lives,kills:battle.board.kills,steps:step} : null;
    }
    if (step < supplied.steps) battle.tick(1 / 60);
  }
  return null;
}
