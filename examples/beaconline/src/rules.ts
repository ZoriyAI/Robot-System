import { TECHNIQUES } from "./content";
import { traitFor } from "./specializations";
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

export function enemyTravel(enemy: Enemy, dt: number): number {
  const moving = Math.max(0, dt - (enemy.frozen ?? 0));
  return enemy.speed * moving * (enemy.slow > dt ? .5 : 1);
}

function otherTargets(enemies: Enemy[], routes: Route[], main: Enemy, center: Point, range: number, count: number) {
  return enemies.filter(enemy => enemy !== main && enemy.health > 0 &&
    dist(center, positionOn(routes[enemy.route], enemy.distance)) <= range)
    .sort((a, b) => b.distance / routes[b.route].total - a.distance / routes[a.route].total)
    .slice(0, count);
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

    const nextDistance = e.distance + enemyTravel(e, dt);
    e.slow = Math.max(0, e.slow - dt);
    if (e.frozen) e.frozen = Math.max(0, e.frozen - dt);
    e.distance = Math.min(nextDistance, e.haltAt ?? nextDistance);

    const route = routes[e.route];
    if (e.distance >= route.total) {
      state.lives -= e.leak;
      state.enemies.splice(i, 1);
    }
  }

  for (let i = state.embers.length - 1; i >= 0; i--) {
    const fire = state.embers[i];
    const damage = Math.min(dt, fire.ttl) * TECHNIQUES.arc.damagePerSecond;
    for (const enemy of state.enemies) {
      if (enemy.kind !== "swarm" && enemy.health > 0 &&
          dist(fire.at, positionOn(routes[enemy.route], enemy.distance)) <= fire.radius) enemy.health -= damage;
    }
    fire.ttl -= dt;
    if (fire.ttl <= 0) state.embers.splice(i, 1);
  }

  // Resolve bolts at the point they were aimed at, after this step's enemy movement.
  for (let i = state.bolts.length - 1; i >= 0; i--) {
    const bolt = state.bolts[i];
    bolt.remaining -= dt;
    if (bolt.remaining > 0) continue;
    for (const enemy of state.enemies) {
      if (enemy.health <= 0) continue;
      const at = positionOn(routes[enemy.route], enemy.distance);
      if (dist(bolt.to, at) > bolt.splash) continue;
      enemy.health -= Math.max(1, bolt.damage - enemy.armor * (bolt.armorScale ?? 1));
      if (bolt.shockSeconds && enemy.kind !== "swarm") enemy.slow = Math.max(enemy.slow, bolt.shockSeconds);
    }
    if (bolt.ignites) {
      state.embers.push({at:bolt.to, radius:bolt.splash * TECHNIQUES.arc.radiusFactor, ttl:TECHNIQUES.arc.duration});
    }
    state.shots.push({from:bolt.from, to:bolt.to, kind:"arc", ttl:.15, splash:bolt.splash});
    state.bolts.splice(i, 1);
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
    const trait = traitFor(tower);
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
      if (tower.kind === "arc") {
        const seconds = Math.max(.08, dist(pos, targetPos) / 540);
        state.bolts.push({from:pos, to:targetPos, seconds, remaining:seconds, splash:s.splash,
          damage:s.damage, ignites:tower.technique,
          armorScale:trait?.kind === "pierce" ? trait.armorScale : undefined,
          shockSeconds:trait?.kind === "shock" ? trait.seconds : undefined});
      } else {
        state.shots.push({from:pos, to:targetPos, kind:tower.kind, ttl:.15, splash:0});
        const armorScale = tower.kind === "frost" ? .3 : trait?.kind === "pierce" ? trait.armorScale : 1;
        const armor = bestEnemy.armor * armorScale;
        bestEnemy.health -= Math.max(1, s.damage - armor);
        if (tower.kind === "frost") {
          bestEnemy.slow = Math.max(bestEnemy.slow, s.slowSeconds);
          const freeze = trait?.kind === "freeze" ? trait
            : tower.technique ? {every:TECHNIQUES.frost.every, seconds:TECHNIQUES.frost.duration} : null;
          if (freeze) {
            tower.frostCharge = ((tower.frostCharge ?? 0) + 1) % freeze.every;
            if (tower.frostCharge === 0 && bestEnemy.kind !== "boss") {
              bestEnemy.frozen = Math.max(bestEnemy.frozen ?? 0, freeze.seconds);
            }
          }
          if (trait?.kind === "chain") {
            const links = otherTargets(state.enemies, routes, bestEnemy, targetPos, trait.radius, trait.targets);
            for (const enemy of links) {
              enemy.health -= Math.max(1, Math.round(s.damage * trait.fraction) - enemy.armor * .3);
              enemy.slow = Math.max(enemy.slow, s.slowSeconds * .55);
              const at = positionOn(routes[enemy.route], enemy.distance);
              state.shots.push({from:targetPos, to:at, kind:"frost", ttl:.15, splash:0});
            }
          }
        } else if (tower.technique || trait?.kind === "spread") {
          const extraTargets = trait?.kind === "spread" ? trait.targets + (tower.technique ? 1 : 0)
            : TECHNIQUES.pulse.extraTargets;
          const fraction = trait?.kind === "spread" ? trait.fraction : TECHNIQUES.pulse.fraction;
          const targets = otherTargets(state.enemies, routes, bestEnemy, pos, s.range, extraTargets);
          for (const enemy of targets) {
            enemy.health -= Math.max(1, Math.round(s.damage * fraction) - enemy.armor);
            const at = positionOn(routes[enemy.route], enemy.distance);
            state.shots.push({from:pos, to:at, kind:"pulse", ttl:.15, splash:0});
          }
        }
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
