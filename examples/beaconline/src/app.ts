import { Battle } from "./battle";
import { BattleClock } from "./clock";
import { BeaconAudio } from "./audio";
import { ENEMIES, GUARDS, INITIAL_PROFILE, SCENE_KEYS, SECTORS, TECHNIQUES, TOWERS, XP_RANKS, validateSector } from "./content";
import { paint, towerArt } from "./render";
import { positionOn } from "./rules";
import { fieldSize, toField, toWorld, worldDirection } from "./view";
import { ENEMY_NAMES, summarizeWave } from "./forecast";
import { HEROES, HERO_ORDER, purchaseTalent, restoreTalents, talentPrice, TALENTS, unspentXp } from "./heroes";
import type { Point, Profile, Tower, TowerKind } from "./types";

const storageKey = "moonward-campaign-v1";
const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const button = (id: string) => get<HTMLButtonElement>(id);
const dialog = (id: string) => get<HTMLDialogElement>(id);
const input = (id: string) => get<HTMLInputElement>(id);
const text = (id: string, value: string | number) => {
  const node = get(id);
  if (node.textContent !== String(value)) node.textContent = String(value);
};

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
const portraitField = matchMedia("(max-width: 600px) and (orientation: portrait)");
let current: Battle | null = null;
let previewKind: TowerKind | null = null;
let slot = -1;
let speed = 1;
let aiming = false;
let placingHero = false;
let rallySlot: number | null = null;
let rallyCursor: Point | null = null;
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
  closeTowerMenu();
  document.body.classList.remove("playing");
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

function towerOptions() {
  const grid = get("tower-choices");
  for (const kind of towerKinds) {
    const option = document.createElement("button");
    option.type = "button";
    option.className = "tower-choice";
    option.dataset.tower = kind;
    option.append(image(towerArt(kind,1)), nameWithDetail(TOWERS[kind].name, ""));
    option.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse") previewKind = kind;
    });
    option.addEventListener("pointerleave", () => { previewKind = null; });
    option.addEventListener("focus", () => { previewKind = kind; });
    option.addEventListener("blur", () => { previewKind = null; });
    option.addEventListener("click", () => {
      if (!current?.build(slot, kind)) return;
      playTowerChange("build", TOWERS[kind].name + " готовы к бою.");
      closeTowerMenu(true);
    });
    grid.append(option);
  }
}

function padButton(position: number) {
  return get("pads").querySelector<HTMLButtonElement>('[data-slot="' + position + '"]');
}

function closeTowerMenu(restoreFocus = false) {
  if (slot < 0) return;
  const tile = padButton(slot);
  slot = -1;
  previewKind = null;
  get("tower-menu").hidden = true;
  repaintHud(true);
  if (restoreFocus) tile?.focus({preventScroll:true});
}

function positionTowerMenu() {
  const popup = get("tower-menu");
  const tile = padButton(slot);
  if (popup.hidden || !tile) return;
  const fieldNode = get("field");
  const field = fieldNode.getBoundingClientRect();
  const anchor = tile.getBoundingClientRect();
  const view = window.visualViewport;
  const margin = 8;
  const leftEdge = (view?.offsetLeft ?? 0) + margin;
  const topEdge = (view?.offsetTop ?? 0) + margin;
  const rightEdge = leftEdge + (view?.width ?? innerWidth) - margin * 2;
  const bottomEdge = topEdge + (view?.height ?? innerHeight) - margin * 2;
  const w = popup.offsetWidth;
  const h = popup.offsetHeight;
  const x = anchor.left + anchor.width / 2;
  const y = anchor.top + anchor.height / 2;

  const critical = "[data-slot], #next-wave, #ability, #move-hero, #speed, #pause, #gold, #wave, #lives, #incoming";
  const targets = Array.from(document.querySelectorAll(critical))
    .filter(el => el !== tile && !(el instanceof HTMLButtonElement && el.disabled))
    .map(el => {
      const rect = el.getBoundingClientRect();
      const penalty = el.hasAttribute("data-slot") ? 40 : el.tagName === "DD" ? 36 : 620;
      return {x:rect.left + rect.width / 2, y:rect.top + rect.height / 2, penalty};
    });
  targets.push({x, y, penalty: 10000});

  const gap = 6;
  const candidates = [
    {left:x-w/2, top:anchor.bottom+gap, side:"below"},
    {left:x-w/2, top:anchor.top-h-gap, side:"above"},
    {left:anchor.right+gap, top:y-h/2, side:"right"},
    {left:anchor.left-w-gap, top:y-h/2, side:"left"},
    {left:leftEdge, top:anchor.bottom+gap, side:"below"},
    {left:rightEdge-w, top:anchor.bottom+gap, side:"below"},
    {left:leftEdge, top:anchor.top-h-gap, side:"above"},
    {left:rightEdge-w, top:anchor.top-h-gap, side:"above"},
  ].map(place => {
    const left = Math.max(leftEdge, Math.min(place.left, rightEdge - w));
    const top = Math.max(topEdge, Math.min(place.top, bottomEdge - h));
    const score = targets.reduce((cost, t) => cost +
      (t.x >= left && t.x <= left + w && t.y >= top && t.y <= top + h ? t.penalty : 0), 0)
      + (Math.abs(x - left - w / 2) + Math.abs(y - top - h / 2)) / 20;
    return {...place, left, top, score};
  }).sort((a,b) => a.score - b.score);
  const best = candidates[0];
  popup.dataset.side = best.side;
  popup.style.left = (best.left - field.left - fieldNode.clientLeft) + "px";
  popup.style.top = (best.top - field.top - fieldNode.clientTop) + "px";
  popup.style.setProperty("--anchor-x", (x - best.left) + "px");
  popup.style.setProperty("--anchor-y", (y - best.top) + "px");
}

function layoutField() {
  const portrait = portraitField.matches;
  get("game").dataset.view = portrait ? "portrait" : "landscape";
  if (!current) return;
  const dimensions = fieldSize(portrait);
  for (const [index, at] of current.sector.pads.entries()) {
    const [x, y] = toField(at, portrait);
    const tile = padButton(index);
    if (!tile) continue;
    tile.style.left = (x * 100 / dimensions.width) + "%";
    tile.style.top = (y * 100 / dimensions.height) + "%";
  }
  positionTowerMenu();
}

function playTowerChange(effect: "build" | "upgrade", message: string) {
  audio.effect(effect);
  text("feedback", message);
  const tile = padButton(slot);
  if (tile) {
    tile.getAnimations().forEach(animation => animation.cancel());
    if (!profile.reduceMotion && !mediaMotion.matches) {
      tile.animate([
        {boxShadow:"0 0 0 1px #f6d98ac0"},
        {boxShadow:"0 0 0 14px #f6d98a00"},
      ], {duration:340,easing:"ease-out"});
    }
  }
  repaintHud(true);
}

function launch(index: number) {
  current = new Battle(SECTORS[index], index, profile.hero, profile.xp, profile.talents[profile.hero]);
  battleClock.reset();
  paused = false;
  aiming = false;
  placingHero = false;
  cancelRally();
  speed = 1;
  slot = -1;
  castPoint = null;
  get("home").hidden = true;
  document.body.classList.add("playing");
  get<HTMLDetailsElement>("wave-preview").open = false;
  get("tower-menu").hidden = true;
  get("game").hidden = false;
  text("mission-index", "Сектор " + (index + 1) + " из " + SECTORS.length);
  text("mission-title", current.sector.name);
  text("operator-name", HEROES[profile.hero].name);
  asset(HEROES[profile.hero].fieldArt, get<HTMLImageElement>("operator-img"));
  text("feedback", "Выберите площадку, постройте башни и запустите волну.");
  const pads = get("pads");
  pads.replaceChildren();
  for (const [position] of current.sector.pads.entries()) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "pad";
    tile.dataset.slot = String(position);
    tile.setAttribute("aria-controls", "tower-menu");
    tile.addEventListener("click", event => {
      if (!current?.canAct()) return;
      if (position === slot) { closeTowerMenu(true); return; }
      aiming = false;
      placingHero = false;
      cancelRally();
      previewKind = null;
      slot = position;
      repaintHud(true);
      if (event.detail === 0) get("tower-menu").focus({preventScroll:true});
    });
    pads.append(tile);
  }
  layoutField();
  repaintHud(true);
  window.scrollTo(0, 0);
  pads.querySelector("button")?.focus({preventScroll:true});
}

function updateAimState() {
  get("field").classList.toggle("aiming", aiming);
  get("ability").setAttribute("aria-pressed", String(aiming));
  get("field").classList.toggle("moving", placingHero);
  get("field").classList.toggle("rallying", rallySlot !== null);
  button("rally-cancel").hidden = rallySlot === null;
  get("rally-tip").hidden = rallySlot === null;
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
  text("wave-clear-bonus", "За отражение волны · +" + game.clearBonus + " ◈");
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

function cancelRally(restoreFocus = false) {
  const tile = rallySlot === null ? null : padButton(rallySlot);
  rallySlot = null;
  rallyCursor = null;
  if (restoreFocus) tile?.focus({preventScroll:true});
}

function confirmRally(point: Point) {
  if (rallySlot === null || !current) return;
  if (!current.orderGuards(rallySlot, point)) {
    text("feedback", "Выберите выделенный отрезок тропы в радиусе казармы.");
    return;
  }
  cancelRally(true);
  audio.effect("build");
  text("feedback", "Точка сбора выбрана. Щитоносцы займут её.");
  repaintHud(true);
}

function showTowerStats(tower: Tower) {
  const {kind, level} = tower;
  const tiers = TOWERS[kind].tiers;
  const now = tiers[level - 1];
  const next = level === 3 ? undefined : tiers[level];
  const compare = (value: number, upgrade?: number, unit = "") => {
    const format = (amount: number) => String(amount).replace(".", ",") + unit;
    return format(value) + (upgrade === undefined || upgrade === value ? "" : " → " + format(upgrade));
  };
  const nextGuard = level === 3 ? undefined : GUARDS[level];
  const entries = tower.guard
    ? [
        ["Бойцы", compare(GUARDS[level - 1].capacity, nextGuard?.capacity)],
        ["Макс. здоровье", compare(GUARDS[level - 1].health, nextGuard?.health)],
        ["Урон в секунду", compare(now.damage, next?.damage)],
        ["Радиус сбора", compare(now.range, next?.range)],
      ]
    : [
        ["Урон за удар", compare(now.damage, next?.damage)],
        ["Дальность", compare(now.range, next?.range)],
        ["Между атаками", compare(now.period, next?.period, " с")],
        ...(kind === "frost" ? [["Замедление", compare(now.slowSeconds, next?.slowSeconds, " с")]]
          : kind === "arc" ? [["Радиус взрыва", compare(now.splash, next?.splash)]] : []),
      ];
  for (let index = 0; index < 4; index++) {
    const label = get("stat-label-" + index);
    label.parentElement!.hidden = !entries[index];
    if (entries[index]) {
      text(label.id, entries[index][0]);
      text("stat-value-" + index, entries[index][1]);
    }
  }
}

function repaintHud(force = false) {
  if (!current) return;
  const game = current;
  const { board, phase } = game;
  const clock = Math.ceil(game.ability);
  const signature = [board.lives,board.gold,board.kills,board.enemies.length,game.pending,game.wave,phase,clock,slot,
    slot < 0 ? "-" : game.builds.get(slot)?.level, Math.floor(game.builds.get(slot)?.guard?.health ?? 0),speed,aiming,placingHero,rallySlot,Boolean(game.destination)].join("/");
  if (signature === lastHud && !force) return;
  lastHud = signature;
  repaintForecast(game);
  text("lives", board.lives);
  text("gold", board.gold);
  text("wave", Math.min(game.wave + 1, game.sector.waves.length) + "/" + game.sector.waves.length);
  text("incoming", phase === "prep" ? game.forecast : board.enemies.length + game.pending);
  text("speed", "×" + speed);
  text("hero-status", game.destination ? "В движении" : "На позиции");
  button("move-hero").disabled = !game.canAct();
  text("ability", HEROES[game.hero].power + (clock > 0 ? " · " + clock + " с" : aiming ? " · выберите цель" : ""));
  const ability = button("ability");
  ability.disabled = phase !== "wave" || clock > 0;
  ability.title = phase === "prep" ? "Навык доступен во время волны" : "";
  updateAimState();
  button("next-wave").disabled = phase !== "prep";
  const waveLabel = {
    prep: "Начать волну " + (game.wave + 1),
    wave: "Отбиваем волну",
    won: "Сектор удержан",
    lost: "Печать разрушена",
  };
  text("next-wave", waveLabel[phase]);
  const popup = get("tower-menu");
  popup.hidden = slot < 0 || !game.canAct();
  if (!popup.hidden) {
    const active = game.builds.get(slot);
    get("tower-choices").hidden = Boolean(active);
    get("tower-actions").hidden = !active;
    const illustration = get<HTMLImageElement>("selected-tower-art");
    illustration.hidden = !active;
    if (active) {
      const tower = TOWERS[active.kind];
      const upgrade = game.upgradeCost(slot);
      const downgrade = game.downgradeRefund(slot);
      const missing = upgrade === null ? 0 : Math.max(0, upgrade - board.gold);
      text("selected-slot", tower.name + " · ур. " + active.level);
      text("tower-detail", upgrade === null ? "Характеристики" : "Сейчас → после усиления");
      const art = towerArt(active.kind, active.level);
      if (!illustration.src.endsWith("/" + art + ".webp")) asset(art, illustration);
      showTowerStats(active);
      button("rally-order").hidden = !active.guard;
      const technique = TECHNIQUES[active.kind];
      const techniquePrice = game.techniqueCost(slot);
      const techniqueShortfall = techniquePrice === null ? 0 : Math.max(0, techniquePrice - board.gold);
      get("tower-technique").hidden = active.level < 3;
      text("learn-technique", active.technique ? technique.name + " · действует" : technique.name + " · " + technique.cost + " ◈");
      button("learn-technique").disabled = active.technique === true || techniqueShortfall > 0;
      button("learn-technique").dataset.active = String(active.technique === true);
      const techniqueStatus = active.technique ? " При понижении приём сбрасывается."
        : techniqueShortfall > 0 ? " Не хватает " + techniqueShortfall + " ◈." : "";
      text("technique-detail", technique.description + techniqueStatus);
      text("build", upgrade === null ? "Максимальный уровень" : "Усилить до " + (active.level + 1) + " · " + upgrade + " ◈");
      button("build").hidden = upgrade === null;
      button("build").disabled = upgrade === null || missing > 0;
      button("downgrade").hidden = downgrade === null;
      text("downgrade", "Понизить · +" + downgrade + " ◈");
      button("downgrade").title = active.technique ? "Приём будет сброшен с частичным возвратом цены" : "";
      text("sell", "Разобрать · +" + game.saleRefund(slot) + " ◈");
      get("tower-gold-status").hidden = missing === 0;
      text("tower-gold-status", missing > 0 ? "Не хватает " + missing + " ◈. Золото дают враги." : "");
    } else {
      text("selected-slot", "Площадка " + (slot + 1));
      text("tower-detail", "Выберите башню");
      for (const option of get("tower-choices").querySelectorAll<HTMLButtonElement>("[data-tower]")) {
        const kind = option.dataset.tower as TowerKind;
        const cost = TOWERS[kind].tiers[0].cost;
        const missing = Math.max(0, cost - board.gold);
        const blocked = kind === "barracks" && !game.canPostGuards(slot);
        option.disabled = blocked || missing > 0;
        option.querySelector("small")!.textContent = cost + " ◈" +
          (blocked ? " · далеко от тропы" : missing ? " · не хватает " + missing : "");
      }
    }
    positionTowerMenu();
  }
  for (const tile of document.querySelectorAll<HTMLButtonElement>("[data-slot]")) {
    const position = Number(tile.dataset.slot);
    const tower = game.builds.get(position);
    tile.classList.toggle("occupied", !!tower);
    tile.classList.toggle("specialized", !!tower?.technique);
    tile.dataset.level = tower ? String(tower.level) : "";
    if (tower) tile.dataset.art = towerArt(tower.kind, tower.level);
    else delete tile.dataset.art;
    tile.setAttribute("aria-pressed", String(position === slot));
    tile.setAttribute("aria-expanded", String(position === slot && !popup.hidden));
    const price = game.upgradeCost(position);
    const ready = price !== null && board.gold >= price && game.canAct();
    tile.classList.toggle("upgrade-ready", ready);
    tile.setAttribute("aria-label", "Площадка " + (position + 1) + (tower ?
      ": " + TOWERS[tower.kind].name + ", уровень " + tower.level + (ready ? ", доступно усиление" : "") : ", свободна"));
  }
}

function complete(game: Battle) {
  closeTowerMenu();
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
  dialog("result").dataset.outcome = won ? "victory" : "defeat";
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
button("pause-help").onclick = () => { dialog("pause-dialog").close(); dialog("help").showModal(); };
dialog("help").addEventListener("close", () => {
  if (current && paused && !dialog("pause-dialog").open) dialog("pause-dialog").showModal();
});
button("pause-settings").onclick = () => { dialog("pause-dialog").close(); showSettings(); };
button("next-wave").onclick = () => {
  if (!current?.start()) return;
  cancelRally();
  closeTowerMenu();
  audio.effect("wave");
  text("feedback", "Защита вступила в бой. Строить и улучшать можно и во время волны.");
  repaintHud(true);
};
button("rally-order").onclick = () => {
  const guard = current?.builds.get(slot)?.guard;
  if (!current || !guard) return;
  rallySlot = slot;
  const post = guard.march?.target ?? guard;
  rallyCursor = positionOn(current.routes[post.route], post.distance);
  aiming = false;
  placingHero = false;
  closeTowerMenu();
  text("feedback", "Коснитесь выделенной тропы. С клавиатуры используйте стрелки и Enter.");
  canvas.focus({preventScroll:true});
};
button("rally-cancel").onclick = () => {
  cancelRally(true);
  text("feedback", "Выбор точки сбора отменён.");
  repaintHud(true);
};
button("close-tower").onclick = () => closeTowerMenu(true);
button("build").onclick = () => {
  if (!current?.upgrade(slot)) return;
  playTowerChange("upgrade", "Башня усилена.");
  if (button("build").hidden) {
    const next = button("learn-technique");
    (next.disabled ? get("tower-menu") : next).focus({preventScroll:true});
  }
};
button("learn-technique").onclick = () => {
  const tower = current?.builds.get(slot);
  if (tower && current?.learnTechnique(slot)) {
    playTowerChange("upgrade", TECHNIQUES[tower.kind].name + " теперь действует.");
  }
};
button("downgrade").onclick = () => {
  if (!current?.downgrade(slot)) return;
  text("feedback", "Уровень понижен. Часть золота возвращена.");
  repaintHud(true);
  if (button("downgrade").hidden) get("tower-menu").focus({preventScroll:true});
};
button("sell").onclick = () => {
  if (!current?.sell(slot)) return;
  text("feedback", "Площадка освобождена. Часть золота возвращена.");
  closeTowerMenu(true);
};
document.addEventListener("click", event => {
  if (event.target instanceof Element && !event.target.closest("#tower-menu, [data-slot]")) closeTowerMenu();
});
document.addEventListener("keydown", event => {
  if (event.key !== "Escape" || document.querySelector("dialog[open]")) return;
  if (rallySlot !== null) {
    event.preventDefault();
    button("rally-cancel").click();
  } else if (slot >= 0) {
    event.preventDefault();
    closeTowerMenu(true);
  }
});
window.addEventListener("resize", positionTowerMenu);
portraitField.addEventListener("change", layoutField);
window.addEventListener("scroll", positionTowerMenu, {passive:true});
window.visualViewport?.addEventListener("resize", positionTowerMenu);
window.visualViewport?.addEventListener("scroll", positionTowerMenu);
button("ability").onclick = () => {
  cancelRally();
  closeTowerMenu();
  aiming = !aiming;
  placingHero = false;
  if (aiming) text("feedback", "Коснитесь земли рядом с врагами, чтобы применить навык.");
  repaintHud(true);
};
button("move-hero").onclick = () => {
  cancelRally();
  closeTowerMenu();
  placingHero = !placingHero;
  aiming = false;
  if (placingHero) text("feedback", "Нажмите на карту, чтобы отправить героя туда.");
  repaintHud(true);
};

canvas.addEventListener("pointerup", event => {
  if (slot >= 0) { closeTowerMenu(); return; }
  const bounds = canvas.getBoundingClientRect();
  const portrait = portraitField.matches;
  const dimensions = fieldSize(portrait);
  const position = toWorld([(event.clientX - bounds.left) * dimensions.width / bounds.width,
    (event.clientY - bounds.top) * dimensions.height / bounds.height], portrait);
  if (rallySlot !== null) confirmRally(position);
  else if (aiming) cast(position);
  else orderHero(position);
});

canvas.addEventListener("keydown", event => {
  if (!current) return;
  const keys: Record<string, Point> = { ArrowLeft: [-55, 0], ArrowRight: [55, 0], ArrowUp: [0, -55], ArrowDown: [0, 55] };
  const direction = keys[event.key];
  if (rallyCursor) {
    if (event.key === "Enter") {
      event.preventDefault();
      confirmRally(rallyCursor);
    } else if (direction) {
      event.preventDefault();
      const [dx, dy] = worldDirection(direction, portraitField.matches);
      const dimensions = fieldSize(false);
      rallyCursor = [
        Math.max(0, Math.min(dimensions.width, rallyCursor[0] + dx / 2)),
        Math.max(0, Math.min(dimensions.height, rallyCursor[1] + dy / 2)),
      ];
    }
    return;
  }
  if (!direction) return;
  event.preventDefault();
  closeTowerMenu();
  aiming = false;
  const [x,y] = current.destination ?? current.heroAt;
  const [dx, dy] = worldDirection(direction, portraitField.matches);
  orderHero([x + dx, y + dy]);
});
button("speed").onclick = () => { speed = speed === 1 ? 2 : speed === 2 ? 3 : 1; repaintHud(true); };
button("pause").onclick = () => {
  if (!current) return;
  cancelRally();
  closeTowerMenu();
  repaintHud(true);
  paused = true;
  dialog("pause-dialog").showModal();
};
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
      if (!current.canAct()) {
        placingHero = false;
        cancelRally();
      }
      if (before === "wave" && current.phase === "prep") {
        text("feedback", "Волна отбита. Усильте оборону перед следующим заходом.");
      }
      if (before === "wave" && (current.phase === "won" || current.phase === "lost")) complete(current);
    }
    if (castPoint && now - castAt > 450) castPoint = null;
    paint(canvas, current, slot, previewKind, castPoint, current.time,
      profile.reduceMotion || mediaMotion.matches, portraitField.matches, rallySlot, rallyCursor);
    repaintHud();
  }
  requestAnimationFrame(animate);
}

if (!SECTORS.every(validateSector)) throw Error("Invalid campaign configuration");
document.documentElement.classList.toggle("reduce-motion", profile.reduceMotion);
towerOptions();
menu();
requestAnimationFrame(animate);
