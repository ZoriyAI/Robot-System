import { Battle } from "./battle";
import { BattleClock } from "./clock";
import { BeaconAudio } from "./audio";
import { ENEMIES, GUARDS, INITIAL_PROFILE, SCENE_KEYS, SECTORS, SIZE, TOWERS, XP_RANKS, validateSector } from "./content";
import { paint } from "./render";
import { ENEMY_NAMES, summarizeWave } from "./forecast";
import { HEROES, HERO_ORDER, purchaseTalent, restoreTalents, talentPrice, TALENTS, unspentXp } from "./heroes";
import type { Point, Profile, TowerKind } from "./types";

const storageKey = "moonward-campaign-v1";
const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const button = (id: string) => get<HTMLButtonElement>(id);
const dialog = (id: string) => get<HTMLDialogElement>(id);
const input = (id: string) => get<HTMLInputElement>(id);
const text = (id: string, value: string | number) => { get(id).textContent = String(value); };

const towerKinds: TowerKind[] = ["barracks", "pulse", "frost", "arc"];

function load(): Profile {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey) || "{}") as Partial<Profile>;
    const finite = (n: unknown, min: number, max: number, fallback: number) =>
      typeof n === "number" && Number.isFinite(n) ? Math.max(min, Math.min(n, max)) : fallback;
    const cleared = Math.floor(finite(stored.cleared, 0, SECTORS.length, 0));
    const xp = Math.floor(finite(stored.xp, 0, 10000, 0));
    const hero = HERO_ORDER.find(kind => kind === stored.hero && (kind !== "ivo" || cleared > 0)) ?? "mira";
    return {
      cleared, xp,
      best: SECTORS.map((_, i) => finite(stored.best?.[i], 0, 16, 0)),
      hero, talents: restoreTalents(stored.talents, xp),
      music: stored.music === true, effects: stored.effects !== false,
      volume: finite(stored.volume, 0, 1, INITIAL_PROFILE.volume), reduceMotion: stored.reduceMotion === true,
    };
  } catch { return {...INITIAL_PROFILE, best: [...INITIAL_PROFILE.best]}; }
}

const profile = load();
const audio = new BeaconAudio(profile);
const canvas = get<HTMLCanvasElement>("board");
const battleClock = new BattleClock();
const mediaMotion = matchMedia("(prefers-reduced-motion: reduce)");
let current: Battle | null = null;
let chosen: TowerKind = "pulse";
let slot = -1;
let speed = 1;
let aiming = false;
let placingHero = false;
let paused = false;
let nextSector = 0;
let briefingReturn: "pause-dialog" | "result" | null = null;
let castPoint: Point | null = null;
let castAt = 0;
let last = 0;
let lastHud = "";

function save() {
  try { localStorage.setItem(storageKey, JSON.stringify(profile)); } catch { /* game is still playable */ }
}

function asset(name: string, image: HTMLImageElement): void {
  image.src = "./art/" + name + ".webp";
}
function image(name: string) {
  const element = document.createElement("img");
  element.alt = "";
  asset(name, element);
  return element;
}

function nameWithDetail(title: string, detail: string) {
  const box = document.createElement("span");
  const name = document.createElement("strong");
  const small = document.createElement("small");
  name.textContent = title;
  small.textContent = detail;
  box.append(name, small);
  return box;
}

function renderMenu() {
  const list = get("sector-list");
  list.replaceChildren();
  for (const [index, sector] of SECTORS.entries()) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "sector-card";
    card.dataset.sector = String(index);
    card.disabled = index > profile.cleared;
    const status = card.disabled ? "Откроется после предыдущей миссии" :
      profile.best[index] ? "Печать устояла · " + profile.best[index] + "/16" : sector.waves.length + " волн";
    card.append(image(SCENE_KEYS[index]), nameWithDetail(sector.name, status));
    card.addEventListener("click", () => brief(index));
    list.append(card);
  }
  text("campaign-progress", "Пройдено " + profile.cleared + " из " + SECTORS.length);
  text("hero-progress", "Доступно " + unspentXp(profile) + " XP · ранг " +
    XP_RANKS.filter(rank => profile.xp >= rank).length);
  button("continue").textContent = profile.cleared === 0 ? "Начать кампанию" :
    profile.cleared < SECTORS.length ? "Продолжить кампанию" : "Повторить финал";
  const operators = get("hero-select");
  operators.replaceChildren();
  for (const kind of HERO_ORDER) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "hero-card";
    card.dataset.hero = kind;
    card.setAttribute("aria-pressed", String(profile.hero === kind));
    card.disabled = kind === "ivo" && profile.cleared === 0;
    const hero = HEROES[kind];
    card.append(image(hero.fieldArt), nameWithDetail(hero.name + " · " + hero.title,
      card.disabled ? "Откроется после первой победы" : hero.description));
    card.addEventListener("click", () => {
      profile.hero = kind; save(); renderMenu();
      operators.querySelector<HTMLButtonElement>('[data-hero="' + kind + '"]')?.focus();
    });
    operators.append(card);
  }
  renderTraining();
}

function renderTraining() {
  const panel = get("training-choices");
  panel.replaceChildren();
  const selected = HEROES[profile.hero];
  text("training-title", "Обучение · " + selected.name);
  for (const kind of TALENTS) {
    const level = profile.talents[profile.hero]?.[kind] ?? 0;
    const price = talentPrice(kind, level);
    const upgrade = document.createElement("button");
    upgrade.type = "button";
    upgrade.id = "talent-" + kind;
    upgrade.disabled = price === null || price > unspentXp(profile);
    const title = (kind === "weapon" ? "Обычная атака" : selected.power) + " · " + level + "/3";
    const detail = kind === "weapon" ? "Больше урона за удар" : "Сильнее, дальше и быстрее перезаряжается";
    upgrade.append(nameWithDetail(title, detail + (price === null ? " · максимум" : " · " + price + " XP")));
    upgrade.onclick = () => {
      if (!purchaseTalent(profile, kind)) return;
      save();
      renderMenu();
      const next = button(upgrade.id);
      if (!next.disabled) next.focus();
      else get("training-title").focus();
    };
    panel.append(upgrade);
  }
}

function menu() {
  current = null;
  paused = false;
  get("game").hidden = true;
  get("home").hidden = false;
  renderMenu();
  window.scrollTo(0, 0);
}

function brief(index: number, returnTo: typeof briefingReturn = null) {
  briefingReturn = returnTo;
  const sector = SECTORS[index];
  if (!sector || index > profile.cleared) return;
  audio.unlock();
  nextSector = index;
  text("briefing-index", "Сектор " + (index + 1) + " из " + SECTORS.length);
  text("briefing-title", sector.name);
  text("briefing-copy", sector.story);
  get("briefing-art").style.setProperty("--scene-art", 'url("art/' + SCENE_KEYS[index] + '.webp")');
  dialog("briefing").showModal();
}

function labels() {
  const grid = get("tower-choices");
  grid.replaceChildren();
  for (const kind of towerKinds) {
    const tower = TOWERS[kind];
    const option = document.createElement("button");
    option.type = "button";
    option.className = "tower-choice";
    option.dataset.tower = kind;
    option.title = tower.description;
    const heading = document.createTextNode(tower.name);
    const price = document.createElement("small");
    price.textContent = tower.tiers[0].cost + " ◈";
    option.append(image(kind), heading, price);
    option.addEventListener("click", () => { chosen = kind; repaintHud(true); });
    grid.append(option);
  }
}

function launch(index: number) {
  current = new Battle(SECTORS[index], index, profile.hero, profile.xp, profile.talents[profile.hero]);
  battleClock.reset();
  paused = false;
  aiming = false;
  placingHero = false;
  speed = 1;
  slot = -1;
  castPoint = null;
  get("home").hidden = true;
  get("game").hidden = false;
  text("mission-index", "Сектор " + (index + 1) + " из " + SECTORS.length);
  text("mission-title", current.sector.name);
  text("operator-name", HEROES[profile.hero].name);
  asset(HEROES[profile.hero].fieldArt, get<HTMLImageElement>("operator-img"));
  text("feedback", "Выберите площадку, постройте башни и запустите волну.");
  const pads = get("pads");
  pads.replaceChildren();
  for (const [position, at] of current.sector.pads.entries()) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "pad";
    tile.dataset.slot = String(position);
    tile.style.left = (at[0] / SIZE.width * 100) + "%";
    tile.style.top = (at[1] / SIZE.height * 100) + "%";
    tile.addEventListener("click", () => {
      if (!current?.builds.has(position)) {
        if (aiming) { cast(at); return; }
        if (placingHero) { orderHero(at); return; }
      }
      aiming = false;
      placingHero = false;
      slot = position;
      repaintHud(true);
    });
    pads.append(tile);
  }
  repaintHud(true);
  window.scrollTo(0, 0);
  pads.querySelector("button")?.focus({preventScroll:true});
}

function updateAimState() {
  get("field").classList.toggle("aiming", aiming);
  get("ability").setAttribute("aria-pressed", String(aiming));
  get("field").classList.toggle("moving", placingHero);
  get("move-hero").setAttribute("aria-pressed", String(placingHero));
}

function cast(at: Point) {
  if (!current || !aiming) return;
  if (!current.cast(at)) {
    text("feedback", "Выберите врага в зоне навыка или подведите героя ближе.");
    return;
  }
  audio.effect("ability");
  text("feedback", "Навык применён.");
  castPoint = at; castAt = performance.now();
  aiming = false;
  updateAimState();
  repaintHud(true);
}

function orderHero(at: Point) {
  if (!current?.moveHero(at)) return;
  placingHero = false;
  text("feedback", "Герой идёт к выбранной точке.");
  repaintHud(true);
}

const waveRewards = {
  scout:ENEMIES.scout.reward, ram:ENEMIES.ram.reward, swarm:ENEMIES.swarm.reward, boss:ENEMIES.boss.reward,
};

function repaintForecast(game: Battle) {
  const panel = get("wave-preview");
  panel.hidden = game.phase !== "prep";
  if (panel.hidden || panel.dataset.wave === String(game.wave) && panel.dataset.sector === String(game.index)) return;
  panel.dataset.wave = String(game.wave);
  panel.dataset.sector = String(game.index);
  const forecast = summarizeWave(game.sector.waves[game.wave] ?? [], waveRewards);
  const list = get("wave-threats");
  list.replaceChildren();
  for (const type of forecast.types) {
    const threat = document.createElement("li");
    threat.textContent = ENEMY_NAMES[type.kind] + " ×" + type.count;
    list.append(threat);
  }
  text("wave-bounty", "До " + forecast.gold + " ◈ за врагов");
  const has = (kind: string) => forecast.types.some(type => type.kind === kind);
  const counter = has("swarm") ? "Бесы пролетают мимо казармы. Подойдут лучники или маги." :
    has("boss") ? "Король проходит мимо щитоносцев. Сосредоточьте дальний огонь." :
      has("ram") ? "Броню големов лучше пробивают маги." : "Волков можно остановить щитоносцами у поворота.";
  text("wave-hint", (forecast.lanes > 1 ? "Угроза на двух тропах. " : "") + counter);
}

function repaintHud(force = false) {
  if (!current) return;
  const game = current;
  const { board, phase } = game;
  const clock = Math.ceil(game.ability);
  const signature = [board.lives,board.gold,board.kills,board.enemies.length,game.pending,game.wave,phase,clock,slot,chosen,
    slot < 0 ? "-" : game.builds.get(slot)?.level, Math.floor(game.builds.get(slot)?.guard?.health ?? 0),speed,aiming,placingHero,Boolean(game.destination)].join("/");
  if (signature === lastHud && !force) return;
  lastHud = signature;
  repaintForecast(game);
  text("lives", board.lives);
  text("gold", board.gold);
  text("wave", Math.min(game.wave + 1, game.sector.waves.length) + "/" + game.sector.waves.length);
  text("incoming", phase === "prep" ? game.forecast : board.enemies.length + game.pending);
  text("speed", "×" + speed);
  text("rank", "Ранг " + game.rank);
  const next = XP_RANKS[game.rank];
  text("xp", game.xp + " XP" + (next ? " / " + next : " · высший ранг"));
  text("hero-status", game.destination ? "В движении" : "На позиции");
  button("move-hero").disabled = !game.canAct();
  text("ability", HEROES[game.hero].power + (clock > 0 ? " · " + clock + " с" : aiming ? " · выберите цель" : ""));
  button("ability").disabled = phase !== "wave" || clock > 0;
  updateAimState();
  button("next-wave").disabled = phase !== "prep";
  text("next-wave", phase === "wave" ? "Отбиваем волну" : "Начать волну " + (game.wave + 1));
  const active = game.builds.get(slot);
  const upgrade = game.upgradeCost(slot);
  let actionPrice: number | null = null;
  button("sell").hidden = !active;
  button("sell").disabled = !game.canAct();
  if (active) {
    const info = TOWERS[active.kind].tiers[active.level - 1];
    const label = TOWERS[active.kind].name + " · уровень " + active.level;
    const guard = active.guard;
    const detail = guard
      ? " · щитоносцы " + GUARDS[active.level - 1].capacity + " · строй " + Math.max(0, Math.ceil(guard.health)) +
        (guard.recovery > 0 && guard.health <= 0 ? " · пополнение через " + Math.ceil(guard.recovery) + " с" : "")
      : " · урон " + info.damage + " · дальность " + info.range;
    text("selected-slot", label + detail);
    actionPrice = upgrade;
    text("build", upgrade === null ? "Максимальный уровень" : "Усилить до " + (active.level + 1) + " · " + upgrade + " ◈");
    button("build").disabled = upgrade === null || board.gold < upgrade || !game.canAct();
    text("sell", "Вернуть " + Math.floor(active.spent * .55) + " ◈");
  } else {
    const tower = TOWERS[chosen];
    text("selected-slot", slot >= 0 ? "Площадка " + (slot + 1) + " · " + tower.description : "Коснитесь площадки или башни на карте.");
    text("build", "Построить за " + tower.tiers[0].cost + " ◈");
    const unreachable = chosen === "barracks" && slot >= 0 && !game.canPostGuards(slot);
    if (unreachable) text("selected-slot", "Отсюда воины не достают до тропы. Поставьте казарму ближе к дороге.");
    if (slot >= 0 && !unreachable) actionPrice = tower.tiers[0].cost;
    button("build").disabled = actionPrice === null || board.gold < actionPrice || !game.canAct();
  }
  const missing = actionPrice === null ? 0 : Math.max(0, actionPrice - board.gold);
  const goldStatus = get("tower-gold-status");
  const warning = missing > 0 && game.canAct() ? "Не хватает " + missing + " ◈. Золото дают враги." : "";
  if (goldStatus.textContent !== warning) goldStatus.textContent = warning;
  for (const option of document.querySelectorAll<HTMLButtonElement>("[data-tower]"))
    option.setAttribute("aria-pressed", String(chosen === option.dataset.tower));
  for (const tile of document.querySelectorAll<HTMLButtonElement>("[data-slot]")) {
    const position = Number(tile.dataset.slot);
    const tower = game.builds.get(position);
    tile.classList.toggle("occupied", !!tower);
    tile.dataset.level = tower ? String(tower.level) : "";
    tile.setAttribute("aria-pressed", String(position === slot));
    tile.setAttribute("aria-label", "Площадка " + (position + 1) + (tower ?
      ": " + TOWERS[tower.kind].name + ", уровень " + tower.level : ", свободна"));
  }
}

function complete(game: Battle) {
  const won = game.phase === "won";
  if (won) {
    profile.best[game.index] = Math.max(profile.best[game.index], game.board.lives);
    if (profile.cleared <= game.index) {
      profile.cleared = game.index + 1;
      profile.xp += game.board.kills + (game.index + 1) * 6;
    }
    save();
  }
  audio.effect(won ? "win" : "loss");
  text("result-kicker", won ? "Сектор удержан" : "Круг обороны разбит");
  text("result-title", won ? game.index === SECTORS.length - 1 ? "Разлом запечатан" : "Победа" : "Печать разрушена");
  text("result-detail", won ? "Печать: " + game.board.lives + "/16. Накопленный опыт: " + profile.xp + "."
    : "Попробуйте сгруппировать башни у поворота, добавить замедление и вовремя применить способность героя.");
  button("result-training").hidden = !won || unspentXp(profile) < 12;
  text("result-next", won ? game.index === SECTORS.length - 1 ? "В кампанию" : "Следующая миссия" : "Переиграть миссию");
  dialog("result").showModal();
}

button("continue").onclick = () => brief(Math.min(profile.cleared, SECTORS.length - 1));
button("briefing-start").onclick = () => {
  briefingReturn = null;
  dialog("briefing").close();
  launch(nextSector);
};
dialog("briefing").addEventListener("close", () => {
  const returnTo = briefingReturn;
  briefingReturn = null;
  if (returnTo && !dialog(returnTo).open) dialog(returnTo).showModal();
});
button("open-help").onclick = () => dialog("help").showModal();
button("open-settings").onclick = () => showSettings();
button("pause-settings").onclick = () => { dialog("pause-dialog").close(); showSettings(); };
button("next-wave").onclick = () => {
  if (!current?.start()) return;
  audio.effect("wave");
  text("feedback", "Защита вступила в бой. Строить и улучшать можно и во время волны.");
  repaintHud(true);
};
button("build").onclick = () => {
  if (!current) return;
  const installed = current.builds.has(slot);
  const success = installed ? current.upgrade(slot) : current.build(slot, chosen);
  if (success) {
    audio.effect(installed ? "upgrade" : "build");
    text("feedback", installed ? "Башня усилена." : "Башня на позиции.");
    repaintHud(true);
  }
};
button("sell").onclick = () => {
  if (current?.sell(slot)) { text("feedback", "Площадка освобождена. Часть золота возвращена."); repaintHud(true); }
};
button("ability").onclick = () => {
  aiming = !aiming;
  placingHero = false;
  if (aiming) text("feedback", "Коснитесь земли рядом с врагами, чтобы применить навык.");
  repaintHud(true);
};
button("move-hero").onclick = () => {
  placingHero = !placingHero;
  aiming = false;
  if (placingHero) text("feedback", "Нажмите на карту, чтобы отправить героя туда.");
  repaintHud(true);
};

canvas.addEventListener("pointerup", event => {
  const bounds = canvas.getBoundingClientRect();
  const position: Point = [(event.clientX - bounds.left) * SIZE.width / bounds.width,
    (event.clientY - bounds.top) * SIZE.height / bounds.height];
  if (aiming) cast(position);
  else orderHero(position);
});

canvas.addEventListener("keydown", event => {
  if (!current) return;
  const keys: Record<string, Point> = { ArrowLeft: [-55, 0], ArrowRight: [55, 0], ArrowUp: [0, -55], ArrowDown: [0, 55] };
  const direction = keys[event.key];
  if (!direction) return;
  event.preventDefault();
  aiming = false;
  const [x,y] = current.destination ?? current.heroAt;
  orderHero([x + direction[0], y + direction[1]]);
});
button("speed").onclick = () => { speed = speed === 1 ? 2 : speed === 2 ? 3 : 1; repaintHud(true); };
button("pause").onclick = () => { if (!current) return; paused = true; dialog("pause-dialog").showModal(); };
button("resume").onclick = () => { paused = false; dialog("pause-dialog").close(); };
dialog("pause-dialog").addEventListener("cancel", () => { paused = false; });
button("restart").onclick = () => { if (!current) return; dialog("pause-dialog").close(); brief(current.index, "pause-dialog"); };
button("menu").onclick = () => { dialog("pause-dialog").close(); menu(); };
button("result-menu").onclick = () => { dialog("result").close(); menu(); };
button("result-training").onclick = () => {
  dialog("result").close();
  menu();
  get("training-title").scrollIntoView({block: "center"});
  get("training-title").focus({preventScroll: true});
};
button("result-next").onclick = () => {
  if (!current) return;
  dialog("result").close();
  if (current.phase === "won" && current.index === SECTORS.length - 1) { menu(); return; }
  brief(current.index + (current.phase === "won" ? 1 : 0), "result");
};
dialog("result").addEventListener("cancel", (event) => event.preventDefault());

function showSettings() {
  input("music").checked = profile.music;
  input("effects").checked = profile.effects;
  input("volume").value = String(Math.round(100 * profile.volume));
  input("reduced").checked = profile.reduceMotion;
  dialog("settings").showModal();
}
for (const id of ["music", "effects", "volume", "reduced"]) {
  input(id).addEventListener("input", () => {
    profile.music = input("music").checked; profile.effects = input("effects").checked;
    profile.volume = Number(input("volume").value) / 100; profile.reduceMotion = input("reduced").checked;
    audio.unlock(); audio.update(); save();
    document.documentElement.classList.toggle("reduce-motion", profile.reduceMotion);
  });
}
dialog("settings").addEventListener("close", () => {
  if (current && paused && !dialog("pause-dialog").open) dialog("pause-dialog").showModal();
});
document.addEventListener("visibilitychange", () => { last = performance.now(); battleClock.reset(); });

function animate(now: number) {
  const delta = (now - (last || now)) / 1000;
  last = now;
  const modal = document.querySelector("dialog[open]");
  audio.tick(!document.hidden && (!modal || modal.id === "briefing") && !paused);
  if (current && !get("game").hidden) {
    if (!paused && !modal && !document.hidden) {
      const before = current.phase;
      const game = current;
      battleClock.advance(delta, speed, step => game.tick(step));
      if (before === "wave" && current.phase !== "wave") aiming = false;
      if (!current.canAct()) placingHero = false;
      if (before === "wave" && current.phase === "prep") {
        text("feedback", "Волна отбита. Усильте оборону перед следующим заходом.");
      }
      if (before === "wave" && (current.phase === "won" || current.phase === "lost")) complete(current);
    }
    if (castPoint && now - castAt > 450) castPoint = null;
    paint(canvas, current, slot, castPoint, current.time, profile.reduceMotion || mediaMotion.matches);
    repaintHud();
  }
  requestAnimationFrame(animate);
}

if (!SECTORS.every(validateSector)) throw Error("Invalid campaign configuration");
document.documentElement.classList.toggle("reduce-motion", profile.reduceMotion);
labels();
menu();
requestAnimationFrame(animate);
