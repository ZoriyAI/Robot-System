import { Battle, type BattleSnapshot } from "./battle";
import { ENEMIES, SECTORS, TOWERS } from "./content";
import { HEROES } from "./heroes";
import { MAX_STEPS, RULESET, validAttempt, type Attempt } from "./ranked";

const playerKey = "moonward-player-v1";
const battleKey = "moonward-active-battle-v1";
export type Player = { id: string; name: string };

function read(key: string): unknown {
  try { return JSON.parse(localStorage.getItem(key) ?? "null"); }
  catch { return null; }
}

function write(key: string, value: unknown): boolean {
  try { localStorage.setItem(key, JSON.stringify(value)); return true; }
  catch { return false; }
}

export function playerName(value: string) {
  return value.normalize("NFC").trim().replace(/\s+/gu," ").slice(0,24) || "Странник";
}

export function loadPlayer(): Player {
  const saved = read(playerKey) as Partial<Player> | null;
  if (saved && typeof saved.id === "string" && /^[a-f0-9]{32}$/u.test(saved.id) && typeof saved.name === "string") {
    return {id:saved.id, name:playerName(saved.name)};
  }
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const name = "Странник";
  const id = Array.from(bytes, byte => byte.toString(16).padStart(2,"0")).join("");
  const player = {id,name};
  write(playerKey,player);
  return player;
}
export const savePlayer = (player: Player) => write(playerKey,player);

const finite = (value: unknown) => typeof value === "number" && Number.isFinite(value);
const point = (value: unknown) => Array.isArray(value) && value.length === 2 && value.every(finite);
const nonnegative = (value: unknown) => finite(value) && (value as number) >= 0;
const object = (value: unknown) => value !== null && typeof value === "object";
const fields = (value: object, keys: string[]) => keys.every(key => finite((value as Record<string,unknown>)[key]));
const optionalNumber = (value: unknown) => value === undefined || finite(value);
const nullablePoint = (value: unknown) => value === null || point(value);

function valid(saved: BattleSnapshot | null): saved is BattleSnapshot {
  if (!saved || saved.version !== 1 || !Number.isInteger(saved.index) || !SECTORS[saved.index] ||
      !Object.hasOwn(HEROES,saved.hero) || (saved.phase !== "prep" && saved.phase !== "wave")) return false;
  const sector = SECTORS[saved.index];
  const route = (index: number) => Number.isInteger(index) && index >= 0 && index < sector.routes.length;
  if (!Number.isInteger(saved.wave) || saved.wave < 0 || saved.wave >= sector.waves.length ||
      ![saved.baseXp,saved.time,saved.waveTime,saved.ability,saved.attackCooldown].every(nonnegative) ||
      !saved.talents || ![saved.talents.weapon,saved.talents.skill].every(n => Number.isInteger(n) && n >= 0 && n <= 3) ||
      !point(saved.heroAt) || !nullablePoint(saved.destination) ||
      (saved.heroStrike !== null && (!object(saved.heroStrike) || !point(saved.heroStrike.to) || !finite(saved.heroStrike.ttl)))) return false;
  if (!Array.isArray(saved.schedule) || saved.schedule.length > 400 ||
      !saved.schedule.every(spawn => object(spawn) && Object.hasOwn(ENEMIES,spawn.kind) && route(spawn.route) && nonnegative(spawn.at)) ||
      !Number.isInteger(saved.next) || saved.next < 0 || saved.next > saved.schedule.length) return false;

  const board = saved.board;
  const slots = saved.towerSlots;
  if (!board || !fields(board,["gold","lives","kills"]) || !Array.isArray(slots) ||
      new Set(slots).size !== slots.length || !slots.every(slot => Number.isInteger(slot) && sector.pads[slot]) ||
      !Array.isArray(board.towers) || board.towers.length !== slots.length) return false;

  const towerValid = board.towers.every((tower,index) => {
    if (!object(tower) || !Object.hasOwn(TOWERS,tower.kind) || !point(tower.at) ||
        !fields(tower,["level","cooldown","spent"]) || !Number.isInteger(tower.level) || tower.level < 1 || tower.level > 5 ||
        (tower.level >= 4 ? tower.branch !== 0 && tower.branch !== 1 : tower.branch !== undefined) ||
        tower.at[0] !== sector.pads[slots[index]][0] || tower.at[1] !== sector.pads[slots[index]][1]) return false;
    const guard = tower.guard;
    if (tower.kind !== "barracks") return guard === undefined;
    return guard && route(guard.route) && fields(guard,["distance","health","recovery","engaged"]) &&
      (!guard.march || (point(guard.march.at) && object(guard.march.target) &&
        route(guard.march.target.route) && finite(guard.march.target.distance)));
  });

  return towerValid && Array.isArray(board.enemies) && board.enemies.length <= 400 &&
    board.enemies.every(enemy => object(enemy) && Object.hasOwn(ENEMIES,enemy.kind) && route(enemy.route) &&
      fields(enemy,["distance","health","maxHealth","speed","armor","reward","slow","leak"]) &&
      optionalNumber(enemy.haltAt) && optionalNumber(enemy.frozen)) &&
    Array.isArray(board.bolts) && board.bolts.every(bolt => object(bolt) && point(bolt.from) && point(bolt.to) &&
      fields(bolt,["seconds","remaining","splash","damage"])) &&
    Array.isArray(board.shots) && board.shots.every(shot => object(shot) && point(shot.from) && point(shot.to) &&
      Object.hasOwn(TOWERS,shot.kind) && fields(shot,["ttl","splash"])) &&
    Array.isArray(board.embers) && board.embers.every(ember => object(ember) && point(ember.at) &&
      fields(ember,["radius","ttl"])) &&
    Array.isArray(board.rewards) && board.rewards.every(reward => object(reward) && point(reward.at) && fields(reward,["gold","ttl"]));
}

export function loadBattle(): {battle:Battle; attempt:Attempt|null} | null {
  const checkpoint = read(battleKey) as {battle?:BattleSnapshot; attempt?:Attempt} | null;
  if (!checkpoint?.battle || !valid(checkpoint.battle)) return null;
  const attempt = !checkpoint.attempt ? null : validAttempt(checkpoint.attempt) ? checkpoint.attempt
    : {rules:RULESET,steps:MAX_STEPS + 1,orders:[]} as Attempt;
  return {battle:Battle.restore(SECTORS[checkpoint.battle.index],checkpoint.battle),attempt};
}
export const saveBattle = (battle: Battle | null, attempt: Attempt | null = null) =>
  write(battleKey,battle ? {battle:battle.checkpoint(),attempt} : null);
