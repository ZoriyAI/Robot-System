import { GUARDS, SCENE_COLORS, SIZE, statsFor, TOWERS } from "./content";
import { positionOn } from "./rules";
import { HEROES, HERO_ORDER } from "./heroes";
import type { Battle } from "./battle";
import type { Point, TowerKind } from "./types";

const sprites = Object.fromEntries(["pulse", "arc", "frost", "barracks", "scout", "ram", "swarm", "boss", "guard"].map(kind => {
  const image = new Image();
  image.src = "./art/field-" + kind + ".webp";
  return [kind, image];
})) as Record<string, HTMLImageElement>;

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

function disc(ctx: CanvasRenderingContext2D, x: number, y: number, r: number, color: string) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fillStyle = color; ctx.fill();
}

const road = new Image();
road.src = "./art/field-path.webp";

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
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  for (const route of game.routes) {
    ctx.beginPath();
    route.points.forEach(([x, y], index) => index === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
    ctx.strokeStyle = "#12181048"; ctx.lineWidth = 49; ctx.stroke();
    ctx.strokeStyle = "#4b38266e"; ctx.lineWidth = 39; ctx.stroke();
    ctx.strokeStyle = "#786444"; ctx.lineWidth = 32; ctx.stroke();
    if (roadPaint) {
      ctx.globalAlpha = .74;
      ctx.strokeStyle = roadPaint; ctx.lineWidth = 30; ctx.stroke();
      ctx.globalAlpha = 1;
    }
    const [x1, y1] = route.points[0];
    const [x2, y2] = route.points[route.points.length - 1];
    disc(ctx, x1, y1, 8, "#ec846f");
    const beacon = ctx.createRadialGradient(x2, y2, 3, x2, y2, 37);
    beacon.addColorStop(0, accent + "b0"); beacon.addColorStop(1, accent + "00");
    ctx.fillStyle = beacon; ctx.fillRect(x2 - 37, y2 - 37, 74, 74);
    disc(ctx, x2, y2, 13, accent);
    disc(ctx, x2, y2, 7, "#263328");
  }
  boards.set(game.index, {ready,surface});
  return surface;
}

export function paint(canvas: HTMLCanvasElement, game: Battle, selected: number, preview: TowerKind | null, cast: Point | null, age: number, reduced: boolean) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const view = canvas.getBoundingClientRect();
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  const width = Math.round(view.width * ratio);
  const height = Math.round(view.height * ratio);
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width; canvas.height = height;
  }
  ctx.setTransform(width / SIZE.width, 0, 0, height / SIZE.height, 0, 0);
  ctx.drawImage(battlefield(game), 0, 0);
  const accent = SCENE_COLORS[game.index];
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  if (selected >= 0) {
    const [x, y] = game.sector.pads[selected];
    const turret = game.builds.get(selected);
    const range = turret ? statsFor(turret).range : preview ? TOWERS[preview].tiers[0].range : 0;
    if (range > 0) {
      disc(ctx, x, y, range, "#f6d98a24");
      ctx.beginPath(); ctx.arc(x, y, range, 0, Math.PI * 2);
      ctx.strokeStyle = "#f8dfa4a0"; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.beginPath(); ctx.arc(x, y, 29, 0, Math.PI * 2); ctx.strokeStyle = accent; ctx.lineWidth = 3; ctx.stroke();
  }
  const scenery: {depth:number; draw:() => void}[] = [];
  for (const tower of game.board.towers) {
    const [x, y] = tower.at;
    const size = tower.kind === "frost" || tower.kind === "pulse" ? 67 : 56;
    const foot = y + 14;
    contact(ctx, x, foot, 56);
    scenery.push({depth:foot,draw:() => actor(ctx, sprites[tower.kind], x, foot, size)});
    const guard = tower.guard;
    if (guard && guard.health > 0) {
      const [gx, gy] = positionOn(game.routes[guard.route], guard.distance);
      const troops = GUARDS[tower.level - 1].capacity;
      for (let soldier = 0; soldier < troops; soldier++) {
        const offset = (soldier - (troops - 1) / 2) * 16;
        const step = reduced || soldier >= guard.engaged ? 0 : Math.abs(Math.sin(age * 15 + soldier)) * 2.8;
        contact(ctx, gx + offset, gy + 3, 21);
        scenery.push({depth:gy,draw:() => actor(ctx, sprites.guard, gx + offset, gy + 3 - step, 33, offset < 0)});
      }
    }
  }
  for (const enemy of game.board.enemies) {
    const [x, y] = positionOn(game.routes[enemy.route], enemy.distance);
    const size = enemy.kind === "boss" ? 82 : enemy.kind === "ram" ? 50 : 35;
    const flying = enemy.kind === "swarm";
    const motion = reduced || enemy.haltAt !== undefined ? 0 : Math.abs(Math.sin(age * (flying ? 13 : 9) + enemy.distance / 14)) * (flying ? 6 : 2.4);
    const hover = flying ? 13 : 0;
    const [nextX] = positionOn(game.routes[enemy.route], enemy.distance + 2);
    contact(ctx, x, y, size * .8, flying);
    scenery.push({depth:y,draw:() => {
      if (enemy.slow > 0) disc(ctx, x, y, size * .31, "#9d77ee6f");
      actor(ctx, sprites[enemy.kind], x, y + 3 - motion - hover, size, nextX < x);
      const half = size * .3;
      const barY = y - size - hover - 5;
      ctx.fillStyle = "#090d12"; ctx.fillRect(x - half, barY, half * 2, 4);
      ctx.fillStyle = "#94dfa6"; ctx.fillRect(x - half, barY, half * 2 * Math.max(0, enemy.health / enemy.maxHealth), 4);
    }});
  }
  const hero = HEROES[game.hero];
  const [hx, hy] = game.heroAt;
  if (game.destination) {
    ctx.setLineDash([5, 9]);
    ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(...game.destination);
    ctx.strokeStyle = hero.color + "b0"; ctx.lineWidth = 2; ctx.stroke(); ctx.setLineDash([]);
    disc(ctx, ...game.destination, 6, hero.color);
  }
  contact(ctx, hx, hy + 4, 48);
  const heroBob = !reduced && game.destination ? Math.abs(Math.sin(age * 15)) * 4 : 0;
  scenery.push({depth:hy,draw:() => {
    disc(ctx, hx, hy, 13, hero.color + "55");
    actor(ctx, heroSprites[game.hero], hx, hy + 8 - heroBob, 70, Boolean(game.destination && game.destination[0] < hx));
  }});
  scenery.sort((a,b) => a.depth - b.depth);
  for (const entry of scenery) entry.draw();
  for (const bolt of game.board.bolts) {
    const [fx, fy] = bolt.from;
    const [tx, ty] = bolt.to;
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
    const [x, y] = shot.to;
    const progress = 1 - shot.ttl / .15;
    const ink = TOWERS[shot.kind].color;
    ctx.save();
    ctx.globalAlpha = reduced ? .65 : 1 - progress * .85;
    if (shot.kind === "frost" || shot.kind === "arc") {
      disc(ctx, x, y, reduced ? 14 : 11 + progress * 12, ink);
    } else {
      const [startX, startY] = shot.from;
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
    const [x, y] = coin.at;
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
    ctx.beginPath(); ctx.moveTo(hx, hy - 12); ctx.lineTo(...game.heroStrike.to);
    ctx.strokeStyle = hero.color; ctx.lineWidth = game.hero === "warrior" ? 5 : 3; ctx.stroke();
  }
  if (cast) {
    if (hero.line) {
      ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(...cast);
      ctx.strokeStyle = hero.color + "63"; ctx.lineWidth = game.radius; ctx.stroke();
      ctx.strokeStyle = hero.color; ctx.lineWidth = 4; ctx.stroke();
    } else {
      disc(ctx, ...cast, game.radius, hero.color + "35");
      ctx.beginPath(); ctx.arc(...cast, game.radius, 0, Math.PI * 2); ctx.strokeStyle = hero.color;
      ctx.lineWidth = 3; ctx.stroke();
    }
  }
}
