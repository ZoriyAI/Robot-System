import { ENEMIES, GUARDS, SCENE_COLORS, SIZE, statsFor, TOWERS } from "./content";
import { positionOn } from "./rules";
import { HEROES, HERO_ORDER } from "./heroes";
import type { Battle } from "./battle";
import type { Point } from "./types";

const icons = Object.fromEntries(["pulse", "arc", "frost", "barracks", "scout", "ram", "swarm", "boss"].map(kind => {
  const image = new Image();
  image.src = "./art/" + kind + ".webp";
  return [kind, image];
})) as Record<string, HTMLImageElement>;

const grounds = ["moon-grove", "ashen-pass", "rift-heart"].map(key => {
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

function sprite(ctx: CanvasRenderingContext2D, kind: string, x: number, y: number, radius: number, color: string) {
  const icon = icons[kind];
  disc(ctx, x, y, radius + 3, color);
  disc(ctx, x, y, radius + 1.5, "#0b192a");
  if (icon.complete && icon.naturalWidth > 0) {
    ctx.save();
    ctx.beginPath(); ctx.arc(x, y, radius, 0, Math.PI * 2); ctx.clip();
    ctx.drawImage(icon, x - radius, y - radius, radius * 2, radius * 2);
    ctx.restore();
  } else {
    const sides = kind === "boss" || kind === "ram" ? 6 : kind === "arc" ? 4 : 3;
    ctx.beginPath();
    for (let i=0;i<sides;i++) {
      const angle=i*Math.PI*2/sides-Math.PI/2;
      ctx.lineTo(x+Math.cos(angle)*radius*.7, y+Math.sin(angle)*radius*.7);
    }
    ctx.closePath(); ctx.fillStyle=color; ctx.fill();
    disc(ctx, x, y, radius * .2, "#fbfbde");
  }
}

export function paint(canvas: HTMLCanvasElement, game: Battle, selected: number, cast: Point | null, age: number, reduced: boolean) {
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
  const field = ctx.createLinearGradient(0, 0, SIZE.width, SIZE.height);
  field.addColorStop(0, "#344a2d"); field.addColorStop(1, "#16221c");
  ctx.fillStyle = field; ctx.fillRect(0, 0, SIZE.width, SIZE.height);
  const accent = SCENE_COLORS[game.index];
  const terrain = grounds[game.index];
  if (terrain.complete && terrain.naturalWidth) {
    ctx.globalAlpha = .48;
    ctx.drawImage(terrain, 0, 0, SIZE.width, SIZE.height);
    ctx.globalAlpha = 1;
  }
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  for (const route of game.routes) {
    ctx.beginPath();
    route.points.forEach(([x, y], index) => index === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
    ctx.strokeStyle = "#2b2119"; ctx.lineWidth = 37; ctx.stroke();
    ctx.strokeStyle = "#73604a"; ctx.lineWidth = 30; ctx.stroke();
    ctx.strokeStyle = "#f0c88b89"; ctx.lineWidth = 2; ctx.setLineDash([6, 13]);
    ctx.lineDashOffset = reduced ? 0 : -age * 18; ctx.stroke(); ctx.setLineDash([]);
    const [x1, y1] = route.points[0];
    const [x2, y2] = route.points[route.points.length - 1];
    disc(ctx, x1, y1, 11, "#ec846f");
    disc(ctx, x2, y2, 17, accent);
    disc(ctx, x2, y2, 9, "#172530");
  }
  if (selected >= 0) {
    const [x, y] = game.sector.pads[selected];
    const turret = game.builds.get(selected);
    disc(ctx, x, y, turret ? statsFor(turret).range : 149, "#72edce18");
    ctx.beginPath(); ctx.arc(x, y, 29, 0, Math.PI * 2); ctx.strokeStyle = accent; ctx.lineWidth = 3; ctx.stroke();
  }
  for (const tower of game.board.towers) {
    sprite(ctx, tower.kind, ...tower.at, 24, TOWERS[tower.kind].color);
    const guard = tower.guard;
    if (guard && guard.health > 0) {
      const [x, y] = positionOn(game.routes[guard.route], guard.distance);
      const troops = GUARDS[tower.level - 1].capacity;
      for (let soldier = 0; soldier < troops; soldier++) {
        const offset = (soldier - (troops - 1) / 2) * 14;
        const at = x + offset;
        ctx.fillStyle = "#412d21";
        ctx.fillRect(at - 5, y - 16, 10, 19);
        ctx.fillStyle = soldier < guard.engaged ? "#fff4c3" : "#deba75";
        ctx.beginPath();
        ctx.moveTo(at - 6, y - 14); ctx.lineTo(at + 6, y - 14); ctx.lineTo(at, y - 2); ctx.closePath(); ctx.fill();
        disc(ctx, at, y - 20, 4, "#dce3d4");
      }
    }
    for (let i = 0; i < tower.level; i++) disc(ctx, tower.at[0] + (i - (tower.level - 1)/2) * 8, tower.at[1] + 30, 2.8, "#edf8fc");
  }
  for (const enemy of game.board.enemies) {
    const [x, y] = positionOn(game.routes[enemy.route], enemy.distance);
    const radius = enemy.kind === "boss" ? 43 : enemy.kind === "ram" ? 22 : 17;
    sprite(ctx, enemy.kind, x, y, radius, ENEMIES[enemy.kind].color);
    if (enemy.slow > 0) {
      ctx.beginPath(); ctx.arc(x, y, radius + 6, 0, Math.PI * 2); ctx.strokeStyle = "#e0caff"; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.fillStyle = "#050b14"; ctx.fillRect(x-radius,y-radius-11,radius*2,4);
    ctx.fillStyle = "#79f4ba";
    ctx.fillRect(x-radius,y-radius-11,radius*2*Math.max(0,enemy.health/enemy.maxHealth),4);
  }
  for (const shot of game.board.shots) {
    ctx.globalAlpha = reduced ? .5 : Math.min(1, shot.ttl * 5);
    ctx.beginPath(); ctx.moveTo(...shot.from); ctx.lineTo(...shot.to);
    ctx.strokeStyle = TOWERS[shot.kind].color; ctx.lineWidth = shot.kind === "arc" ? 6 : 2.5; ctx.stroke();
    ctx.globalAlpha = 1;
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
  const hero = HEROES[game.hero];
  const [hx, hy] = game.heroAt;
  const size = 70;
  if (game.destination) {
    ctx.setLineDash([5, 9]);
    ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(...game.destination);
    ctx.strokeStyle = hero.color + "b0"; ctx.lineWidth = 2; ctx.stroke(); ctx.setLineDash([]);
    disc(ctx, ...game.destination, 7, hero.color);
  }
  disc(ctx, hx, hy, 21, "#171e14bc");
  ctx.beginPath(); ctx.arc(hx, hy, 21, 0, Math.PI * 2);
  ctx.strokeStyle = hero.color; ctx.lineWidth = 3; ctx.stroke();
  const heroImage = heroSprites[game.hero];
  if (heroImage.complete && heroImage.naturalWidth) {
    const bob = !reduced && game.destination ? Math.abs(Math.sin(age * 15)) * 4 : 0;
    ctx.drawImage(heroImage, hx - size / 2, hy - size + 13 - bob, size, size);
  } else {
    disc(ctx, hx, hy - 9, 13, hero.color);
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
