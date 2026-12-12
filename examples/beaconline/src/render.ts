import { ENEMIES, HEROES, SCENE_COLORS, SIZE, statsFor, TOWERS } from "./content";
import { positionOn } from "./rules";
import type { Battle } from "./battle";
import type { Point } from "./types";

const icons = Object.fromEntries(["pulse", "arc", "frost", "scout", "ram", "swarm", "boss"].map(kind => {
  const image = new Image();
  image.src = "./assets/" + kind + ".webp";
  return [kind, image];
})) as Record<string, HTMLImageElement>;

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
  field.addColorStop(0, "#151e35"); field.addColorStop(1, "#091a28");
  ctx.fillStyle = field; ctx.fillRect(0, 0, SIZE.width, SIZE.height);
  const accent = SCENE_COLORS[game.index];
  ctx.strokeStyle = "#62bba523"; ctx.lineWidth = 1;
  for (let x = 20; x < SIZE.width; x += 40) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, SIZE.height); ctx.stroke();
  }
  for (let y = 20; y < SIZE.height; y += 40) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(SIZE.width, y); ctx.stroke();
  }
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  for (const route of game.routes) {
    ctx.beginPath();
    route.points.forEach(([x, y], index) => index === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y));
    ctx.strokeStyle = "#2b4f59"; ctx.lineWidth = 37; ctx.stroke();
    ctx.strokeStyle = "#314557"; ctx.lineWidth = 30; ctx.stroke();
    ctx.strokeStyle = "#7ea7ae"; ctx.lineWidth = 2; ctx.setLineDash([6, 13]);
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
    for (let i = 0; i < tower.level; i++) disc(ctx, tower.at[0] + (i - (tower.level - 1)/2) * 8, tower.at[1] + 30, 2.8, "#edf8fc");
  }
  for (const enemy of game.board.enemies) {
    const [x, y] = positionOn(game.routes[enemy.route], enemy.distance);
    const radius = enemy.kind === "boss" ? 33 : enemy.kind === "ram" ? 17 : 12;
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
  if (cast) {
    disc(ctx, ...cast, game.radius, HEROES[game.hero].color + "35");
    ctx.beginPath(); ctx.arc(...cast, game.radius, 0, Math.PI * 2); ctx.strokeStyle = HEROES[game.hero].color;
    ctx.lineWidth = 3; ctx.stroke();
  }
}
