import type { Point, Route, Enemy, Combat, TowerStats } from "./types";

export function positionOn(route: Route, distance: number): Point {
  const d = Math.max(0, Math.min(route.total, distance));
  let acc = 0;
  for (let i = 0; i < route.points.length - 1; i++) {
    const span = route.spans[i];
    if (d <= acc + span) {
      const t = span === 0 ? 0 : (d - acc) / span;
      const [x1, y1] = route.points[i];
      const [x2, y2] = route.points[i + 1];
      return [x1 + (x2 - x1) * t, y1 + (y2 - y1) * t];
    }
    acc += span;
  }
  return route.points[route.points.length - 1];
}

function dist(a: Point, b: Point): number {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return Math.sqrt(dx * dx + dy * dy);
}

export function combatStep(state: Combat, routes: Route[], stats: (tower: Combat["towers"][number]) => TowerStats, dt: number): void {
  // 1. Update shots
  for (let i = state.shots.length - 1; i >= 0; i--) {
    state.shots[i].ttl -= dt;
    if (state.shots[i].ttl <= 0) state.shots.splice(i, 1);
  }

  // 2. Move enemies
  for (let i = state.enemies.length - 1; i >= 0; i--) {
    const e = state.enemies[i];
    if (e.health <= 0) continue;

    if (e.slow > 0) {
      e.slow -= dt;
      if (e.slow < 0) e.slow = 0;
    }

    const speedMult = e.slow > 0 ? 0.5 : 1.0;
    const nextDistance = e.distance + e.speed * speedMult * dt;
    e.distance = Math.min(nextDistance, e.haltAt ?? nextDistance);

    const route = routes[e.route];
    if (e.distance >= route.total) {
      state.lives -= e.leak;
      state.enemies.splice(i, 1);
    }
  }

  // 3. Towers fire
  for (const tower of state.towers) {
    if (tower.kind === "barracks") continue;
    if (tower.cooldown > 0) {
      tower.cooldown -= dt;
      if (tower.cooldown < 0) tower.cooldown = 0;
      continue;
    }

    const s = stats(tower);
    const pos = tower.at;

    // Find target: living, in range, highest fraction of route traversed
    let bestEnemy: Enemy | null = null;
    let bestFraction = -1;

    for (const e of state.enemies) {
      if (e.health <= 0) continue;
      const route = routes[e.route];
      const ePos = positionOn(route, e.distance);
      if (dist(pos, ePos) <= s.range) {
        const fraction = e.distance / route.total;
        if (fraction > bestFraction) {
          bestFraction = fraction;
          bestEnemy = e;
        }
      }
    }

    if (bestEnemy) {
      const targetPos = positionOn(routes[bestEnemy.route], bestEnemy.distance);
      state.shots.push({ from: pos, to: targetPos, kind: tower.kind, ttl: 0.15 });

      const armor = tower.kind === "frost" ? bestEnemy.armor * .3 : bestEnemy.armor;
      const baseDamage = Math.max(1, s.damage - armor);

      if (tower.kind === "arc" && s.splash > 0) {
        // Splash damage
        for (const e of state.enemies) {
          if (e.health <= 0) continue;
          const ePos = positionOn(routes[e.route], e.distance);
          if (dist(targetPos, ePos) <= s.splash) {
            e.health -= Math.max(1, s.damage - e.armor);
          }
        }
      } else {
        // Single target damage
        bestEnemy.health -= baseDamage;
      }

      if (tower.kind === "frost") {
        bestEnemy.slow = Math.max(bestEnemy.slow, s.slowSeconds);
      }

      tower.cooldown = s.period;
    }
  }

  for (let i = state.enemies.length - 1; i >= 0; i--) {
    const e = state.enemies[i];
    if (e.health <= 0) {
      state.gold += e.reward;
      state.rewards.push({ at: positionOn(routes[e.route], e.distance), gold: e.reward, ttl: .95 });
      state.kills++;
      state.enemies.splice(i, 1);
    }
  }
}
