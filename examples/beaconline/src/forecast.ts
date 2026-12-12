import type { EnemyKind, WaveGroup } from "./types";

export const ENEMY_NAMES: Record<EnemyKind, string> = {
  scout: "Теневые волки",
  ram: "Каменные големы",
  swarm: "Крылатые бесы",
  boss: "Рогатый король",
};

export function summarizeWave(groups: readonly WaveGroup[], rewards: Readonly<Record<EnemyKind, number>>) {
  const counts = new Map<EnemyKind, number>();
  const lanes = new Set<number>();
  let gold = 0;
  for (const [kind, count, , lane] of groups) {
    if (count <= 0) continue;
    counts.set(kind, (counts.get(kind) ?? 0) + count);
    gold += count * rewards[kind];
    lanes.add(lane);
  }
  return { types: [...counts].map(([kind, count]) => ({ kind, count })), gold, lanes: lanes.size };
}
