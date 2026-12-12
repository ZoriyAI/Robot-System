import { guardStats, SCENE_COLORS, SIZE, statsFor, TOWERS } from "./content";
import { positionOn } from "./rules";
import { HEROES, HERO_ORDER } from "./heroes";
import type { Battle } from "./battle";
import { fieldSize, toField } from "./view";
import { closestRally, rallyTapRadius } from "./rally";
import { specializationFor } from "./specializations";
import type { BranchChoice, Point, Tier, TowerKind } from "./types";

const sprites = Object.fromEntries(["pulse", "arc", "frost", "barracks", "scout", "ram", "swarm", "boss", "guard"].map(kind => {
  const image = new Image();
  image.src = "./art/field-" + kind + ".webp";
  return [kind, image];
})) as Record<string, HTMLImageElement>;

const tierSprites = new Map<string, HTMLImageElement>();
function loadTowerSprite(art: string) {
  const image = new Image();
  image.src = "./art/" + art + ".webp";
  tierSprites.set(art, image);
  return image;
}
for (const kind of ["pulse", "arc", "frost", "barracks"] as const) {
  const levels: Tier[] = kind === "arc" ? [1,2,3] : [2,3];
  for (const level of levels) loadTowerSprite(towerArt(kind, level));
}

export function towerArt(kind: TowerKind, level: Tier, branch?: BranchChoice): string {
  const path = specializationFor({kind,level,branch});
  if (path) return "field-" + path.key + "-" + level;
  return "field-" + kind + (level === 1 && kind !== "arc" ? "" : "-" + Math.min(level,3));
}

const grounds = ["map-grove", "map-pass", "map-rift"].map(key => {
  const image = new Image();
  image.src = "./art/" + key + ".webp";
  return image;
});

const heroSprites = Object.fromEntries(HERO_ORDER.map(kind => {
  const image = new Image();
  image.src = "./art/" + HEROES[kind].fieldArt + ".webp";
  return [kind, image];
}));

function disc(ctx: CanvasRenderingContext2D, x: number, y: number, r: number, color: string | CanvasGradient) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fillStyle = color; ctx.fill();
}

const road = new Image();
road.src = "./art/grove-trail.webp";

const entry = new Image();
entry.src = "./art/grove-entry.webp";
const seal = new Image();
seal.src = "./art/grove-goal.webp";

const shadow = document.createElement("canvas");
shadow.width = 64;
shadow.height = 64;
const shadowContext = shadow.getContext("2d")!;
const shadowGradient = shadowContext.createRadialGradient(30, 32, 4, 32, 32, 32);
shadowGradient.addColorStop(0, "#070b08d8");
shadowGradient.addColorStop(.52, "#070b0866");
shadowGradient.addColorStop(1, "#070b0800");
shadowContext.fillStyle = shadowGradient;
shadowContext.fillRect(0, 0, 64, 64);

const light = [
  {key:"#f9df8729",falloff:"#0d21174d"},
  {key:"#ffd3962c",falloff:"#23161049"},
  {key:"#d2a6ff33",falloff:"#130c2b50"},
].map(palette => {
  const layer = document.createElement("canvas");
  layer.width = SIZE.width; layer.height = SIZE.height;
  const ctx = layer.getContext("2d")!;
  const gradient = ctx.createRadialGradient(270, 122, 14, 340, 230, 540);
  gradient.addColorStop(0, palette.key);
  gradient.addColorStop(.55, "#00000000");
  gradient.addColorStop(1, palette.falloff);
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, SIZE.width, SIZE.height);
  return layer;
});
const boards = new Map<number, {ready:string; surface:HTMLCanvasElement}>();

function contact(ctx: CanvasRenderingContext2D, x: number, y: number, width: number, flying = false) {
  const haze = flying ? width * .29 : width * .38;
  ctx.drawImage(shadow, x - width * .35 + (flying ? 5 : 2), y - haze * .42 + (flying ? 9 : 0), width * .87, haze);
}

function actor(ctx: CanvasRenderingContext2D, image: HTMLImageElement, x: number, y: number, height: number, flip = false) {
  if (!image.complete || !image.naturalWidth) return;
  const width = height * image.naturalWidth / image.naturalHeight;
  ctx.save();
  ctx.translate(x, y);
  if (flip) ctx.scale(-1, 1);
  ctx.drawImage(image, -width / 2, -height, width, height);
  ctx.restore();
}

function battlefield(game: Battle): HTMLCanvasElement {
  const terrain = grounds[game.index];
  const hasGround = terrain.complete && terrain.naturalWidth > 0;
  const hasRoad = road.complete && road.naturalWidth > 0;
  const ready = String(hasGround) + String(hasRoad);
  const cached = boards.get(game.index);
  if (cached?.ready === ready) return cached.surface;
  const surface = document.createElement("canvas");
  surface.width = SIZE.width; surface.height = SIZE.height;
  const ctx = surface.getContext("2d")!;
  const field = ctx.createLinearGradient(0, 0, SIZE.width, SIZE.height);
  field.addColorStop(0, "#344a2d"); field.addColorStop(1, "#16221c");
  ctx.fillStyle = field; ctx.fillRect(0, 0, SIZE.width, SIZE.height);
  const accent = SCENE_COLORS[game.index];
  if (hasGround) {
    ctx.globalAlpha = .88;
    ctx.drawImage(terrain, 0, 0, SIZE.width, SIZE.height);
    ctx.globalAlpha = 1;
  }
  ctx.drawImage(light[game.index], 0, 0);
  const roadPaint = hasRoad ? ctx.createPattern(road, "repeat") : null;
  roadPaint?.setTransform(new DOMMatrix().scale(.46));
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  for (const route of game.routes) {
    ctx.beginPath();
    route.points.forEach(([x, y], index) => index === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
    ctx.strokeStyle = "#15170f66"; ctx.lineWidth = 45; ctx.stroke();
    ctx.strokeStyle = "#58472c69"; ctx.lineWidth = 37; ctx.stroke();
    ctx.strokeStyle = roadPaint ?? "#796446";
    if (roadPaint) {
      // Let the terrain show through along the edges of the worn track.
      ctx.globalAlpha = .24; ctx.lineWidth = 39; ctx.stroke();
      ctx.globalAlpha = .48; ctx.lineWidth = 33; ctx.stroke();
      ctx.globalAlpha = .74; ctx.lineWidth = 25; ctx.stroke();
      ctx.globalAlpha = 1;
    } else {
      ctx.lineWidth = 30; ctx.stroke();
    }
    const [x2, y2] = route.points[route.points.length - 1];
    const beacon = ctx.createRadialGradient(x2, y2, 3, x2, y2, 37);
    beacon.addColorStop(0, accent + "b0"); beacon.addColorStop(1, accent + "00");
    ctx.fillStyle = beacon; ctx.fillRect(x2 - 37, y2 - 37, 74, 74);
  }
  boards.set(game.index, {ready,surface});
  return surface;
}

function rallyMark(ctx: CanvasRenderingContext2D, [x, y]: Point, color: string) {
  disc(ctx, x, y, 11, "#102522");
  ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke();
  disc(ctx, x, y, 3.5, color);
}

export function paint(canvas: HTMLCanvasElement, game: Battle, selected: number, preview: TowerKind | null, cast: Point | null, age: number, reduced: boolean, portrait: boolean,
  rallySlot: number | null, rallyCursor: Point | null) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const view = canvas.getBoundingClientRect();
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  const width = Math.round(view.width * ratio);
  const height = Math.round(view.height * ratio);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width; canvas.height = height;
  }
  const dimensions = fieldSize(portrait);
  const project = (point: Point) => toField(point, portrait);
  ctx.setTransform(width / dimensions.width, 0, 0, height / dimensions.height, 0, 0);
  ctx.save();
  if (portrait) {
    ctx.translate(dimensions.width, 0);
    ctx.rotate(Math.PI / 2);
  }
  ctx.drawImage(battlefield(game), 0, 0);
  ctx.restore();
  const accent = SCENE_COLORS[game.index];
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  const focused = rallySlot ?? selected;
  if (focused >= 0) {
    const [x, y] = project(game.sector.pads[focused]);
    const turret = game.builds.get(focused);
    const range = turret ? statsFor(turret).range : preview ? TOWERS[preview].tiers[0].range : 0;
    if (range > 0) {
      disc(ctx, x, y, range, "#f6d98a24");
      ctx.beginPath(); ctx.arc(x, y, range, 0, Math.PI * 2);
      ctx.strokeStyle = "#f8dfa4a0"; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.beginPath(); ctx.arc(x, y, 29, 0, Math.PI * 2); ctx.strokeStyle = accent; ctx.lineWidth = 3; ctx.stroke();
  }
  if (rallySlot !== null) {
    const lanes = game.guardLanes(rallySlot);
    ctx.beginPath();
    for (const lane of lanes) {
      ctx.moveTo(...project(lane.from));
      ctx.lineTo(...project(lane.to));
    }
    ctx.strokeStyle = "#102e2c"; ctx.lineWidth = 14; ctx.stroke();
    ctx.strokeStyle = "#87e9c8"; ctx.lineWidth = 7; ctx.stroke();
    if (rallyCursor) {
      const target = closestRally(lanes, rallyCursor, rallyTapRadius);
      const point = target ? positionOn(game.routes[target.route], target.distance) : rallyCursor;
      rallyMark(ctx, project(point), target ? "#fce2a1" : "#e78774");
    }
  }

  for (const burn of game.board.embers) {
    const [x, y] = project(burn.at);
    const heat = ctx.createRadialGradient(x, y, 0, x, y, burn.radius);
    heat.addColorStop(0, "#d06130bb");
    heat.addColorStop(.62, "#be542988");
    heat.addColorStop(1, "#9f361000");
    ctx.save();
    ctx.globalAlpha = Math.min(1, burn.ttl * 2);
    disc(ctx, x, y, burn.radius, heat);
    ctx.setLineDash([2,7]);
    ctx.strokeStyle = "#f9af634f"; ctx.lineWidth = 1.6; ctx.stroke();
    ctx.restore();
  }

  const scenery: {depth:number; draw:() => void}[] = [];
  for (const route of game.routes) {
    for (const [point, sprite, color, height] of [
      [route.points[0], entry, "#ec846f", 35],
      [route.points[route.points.length - 1], seal, accent, 39],
    ] as const) {
      const [px, py] = project(point);
      // The art stays within the plate when a route reaches its edge.
      const x = Math.max(19, Math.min(dimensions.width - 19, px));
      const foot = Math.max(height + 2, Math.min(dimensions.height - 2, py + 12));
      scenery.push({depth:foot, draw:() => {
        if (sprite.complete && sprite.naturalWidth) {
          contact(ctx, x, foot, height);
          actor(ctx, sprite, x, foot, height);
        } else {
          disc(ctx, px, py, 8, color);
        }
      }});
    }
  }
  for (const tower of game.board.towers) {
    const [x, y] = project(tower.at);
    const size = (tower.kind === "frost" || tower.kind === "pulse" ? 67 : 56) + (tower.level - 1) * 4;
    const foot = y + 14;
    const key = towerArt(tower.kind, tower.level, tower.branch);
    const art = tierSprites.get(key) ?? (tower.level >= 4 ? loadTowerSprite(key) : undefined);
    contact(ctx, x, foot, 56);
    scenery.push({depth:foot,draw:() => {
      const sprite = art?.complete && art.naturalWidth ? art : sprites[tower.kind];
      actor(ctx, sprite, x, foot, size);
      if (tower.technique) disc(ctx, x, foot - size + 5, 3.3, TOWERS[tower.kind].color);
    }});
    const guard = tower.guard;
    if (guard && guard.health > 0) {
      const post = guard.march?.target ?? guard;
      const postPoint = positionOn(game.routes[post.route], post.distance);
      const [gx, gy] = project(guard.march?.at ?? postPoint);
      if (guard.march || tower === game.builds.get(focused)) rallyMark(ctx, project(postPoint), "#87e9c8");
      const troops = guardStats(tower).capacity;
      for (let soldier = 0; soldier < troops; soldier++) {
        const offset = (soldier - (troops - 1) / 2) * 16;
        const stepping = Boolean(guard.march) || soldier < guard.engaged;
        const step = reduced || !stepping ? 0 : Math.abs(Math.sin(age * 15 + soldier)) * 2.8;
        contact(ctx, gx + offset, gy + 3, 21);
        scenery.push({depth:gy,draw:() => actor(ctx, sprites.guard, gx + offset, gy + 3 - step, 33, offset < 0)});
      }
      const maxHealth = guardStats(tower).health;
      if (guard.health < maxHealth || tower === game.builds.get(focused)) {
        scenery.push({depth:gy,draw:() => {
          const width = Math.max(20, troops * 12);
          ctx.fillStyle = "#0f191b";
          ctx.fillRect(gx - width / 2, gy - 34, width, 4);
          ctx.fillStyle = "#87e9c8";
          ctx.fillRect(gx - width / 2, gy - 34, width * Math.min(1, guard.health / maxHealth), 4);
        }});
      }
    }
  }
  for (const enemy of game.board.enemies) {
    const [x, y] = project(positionOn(game.routes[enemy.route], enemy.distance));
    const size = enemy.kind === "boss" ? 82 : enemy.kind === "ram" ? 50 : 35;
    const flying = enemy.kind === "swarm";
    const motion = reduced || enemy.haltAt !== undefined || enemy.frozen ? 0 : Math.abs(Math.sin(age * (flying ? 13 : 9) + enemy.distance / 14)) * (flying ? 6 : 2.4);
    const hover = flying ? 13 : 0;
    const [nextX] = project(positionOn(game.routes[enemy.route], enemy.distance + 2));
    contact(ctx, x, y, size * .8, flying);
    scenery.push({depth:y,draw:() => {
      if (enemy.slow > 0) disc(ctx, x, y, size * .31, "#9d77ee6f");
      actor(ctx, sprites[enemy.kind], x, y + 3 - motion - hover, size, nextX < x);
      if (enemy.frozen) {
        disc(ctx, x, y - size * .35 - hover, size * .46, "#abf1ff49");
        ctx.strokeStyle = "#bdedff"; ctx.lineWidth = 1.4; ctx.stroke();
      }
      const half = size * .3;
      const barY = y - size - hover - 5;
      ctx.fillStyle = "#090d12"; ctx.fillRect(x - half, barY, half * 2, 4);
      ctx.fillStyle = "#94dfa6"; ctx.fillRect(x - half, barY, half * 2 * Math.max(0, enemy.health / enemy.maxHealth), 4);
    }});
  }
  const hero = HEROES[game.hero];
  const [hx, hy] = project(game.heroAt);
  if (game.destination) {
    ctx.setLineDash([5, 9]);
    ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(...project(game.destination));
    ctx.strokeStyle = hero.color + "b0"; ctx.lineWidth = 2; ctx.stroke(); ctx.setLineDash([]);
    disc(ctx, ...project(game.destination), 6, hero.color);
  }
  contact(ctx, hx, hy + 4, 48);
  const heroBob = !reduced && game.destination ? Math.abs(Math.sin(age * 15)) * 4 : 0;
  scenery.push({depth:hy,draw:() => {
    disc(ctx, hx, hy, 13, hero.color + "55");
    actor(ctx, heroSprites[game.hero], hx, hy + 8 - heroBob, 70, Boolean(game.destination && project(game.destination)[0] < hx));
  }});
  scenery.sort((a,b) => a.depth - b.depth);
  for (const entry of scenery) entry.draw();
  for (const bolt of game.board.bolts) {
    const [fx, fy] = project(bolt.from);
    const [tx, ty] = project(bolt.to);
    const t = 1 - bolt.remaining / bolt.seconds;
    const rise = reduced ? 0 : Math.sin(t * Math.PI) * 12;
    const x = fx + (tx - fx) * t;
    const y = fy + (ty - fy) * t - rise;
    const length = Math.max(1, Math.hypot(tx - fx, ty - fy));
    ctx.beginPath(); ctx.moveTo(x - (tx - fx) * 15 / length, y - (ty - fy) * 15 / length);
    ctx.lineTo(x, y); ctx.strokeStyle = "#f7cca0"; ctx.lineWidth = 4; ctx.stroke();
    disc(ctx, x, y, 3, "#fff2c7");
  }
  for (const shot of game.board.shots) {
    const [x, y] = project(shot.to);
    const progress = 1 - shot.ttl / .15;
    const ink = TOWERS[shot.kind].color;
    ctx.save();
    ctx.globalAlpha = reduced ? .65 : 1 - progress * .85;
    if (!reduced && (shot.splash > 0 || shot.kind === "frost" || shot.kind === "arc")) {
      const radius = Math.max(24, shot.splash * .8);
      const light = ctx.createRadialGradient(x, y, 0, x, y, radius);
      light.addColorStop(0, "#ffe7ab88");
      light.addColorStop(.38, ink + "70");
      light.addColorStop(1, ink + "00");
      ctx.globalCompositeOperation = "screen";
      disc(ctx, x, y, radius, light);
      ctx.globalCompositeOperation = "source-over";
    }
    if (shot.kind === "frost" || shot.kind === "arc") {
      disc(ctx, x, y, reduced ? 14 : 11 + progress * 12, ink);
    } else {
      const [startX, startY] = project(shot.from);
      const trail = reduced ? .5 : Math.min(.86, .35 + progress * .5);
      ctx.beginPath(); ctx.moveTo(startX + (x - startX) * trail, startY + (y - startY) * trail); ctx.lineTo(x, y);
      ctx.strokeStyle = ink; ctx.lineWidth = 3; ctx.stroke();
    }
    if (shot.splash > 0) {
      ctx.beginPath(); ctx.arc(x, y, shot.splash * (reduced ? 1 : .3 + progress * .7), 0, Math.PI * 2);
      ctx.strokeStyle = ink; ctx.lineWidth = 3; ctx.stroke();
    }
    ctx.restore();
  }
  for (const coin of game.board.rewards) {
    const [x, y] = project(coin.at);
    const rise = reduced ? 12 : 10 + (1 - coin.ttl) * 28;
    ctx.save();
    ctx.globalAlpha = reduced ? 1 : Math.min(1, coin.ttl * 2.5);
    ctx.font = "bold 24px system-ui";
    ctx.textAlign = "center";
    ctx.lineWidth = 5;
    ctx.strokeStyle = "#261b11";
    ctx.fillStyle = "#ffe6a4";
    ctx.strokeText("+" + coin.gold, x, y - rise);
    ctx.fillText("+" + coin.gold, x, y - rise);
    ctx.restore();
  }
  if (game.heroStrike) {
    ctx.beginPath(); ctx.moveTo(hx, hy - 12); ctx.lineTo(...project(game.heroStrike.to));
    ctx.strokeStyle = hero.color; ctx.lineWidth = game.hero === "warrior" ? 5 : 3; ctx.stroke();
  }
  if (cast) {
    if (hero.line) {
      ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(...project(cast));
      ctx.strokeStyle = hero.color + "63"; ctx.lineWidth = game.radius; ctx.stroke();
      ctx.strokeStyle = hero.color; ctx.lineWidth = 4; ctx.stroke();
    } else {
      disc(ctx, ...project(cast), game.radius, hero.color + "35");
      ctx.beginPath(); ctx.arc(...project(cast), game.radius, 0, Math.PI * 2); ctx.strokeStyle = hero.color;
      ctx.lineWidth = 3; ctx.stroke();
    }
  }
}
