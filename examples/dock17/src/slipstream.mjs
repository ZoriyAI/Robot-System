/** Find the most effective wake ahead on a closed track. */
export function draftFactor(player, opponents, lapLength) {
  if (!Number.isFinite(lapLength) || lapLength <= 0) return 0;
  let max = 0;
  for (const opponent of opponents) {
    if (opponent === player || opponent.finished) continue;
    const ahead = ((opponent.s - player.s) % lapLength + lapLength) % lapLength;
    if (ahead >= 3 && ahead < 25) {
      const dDiff = Math.abs(opponent.d - player.d);
      if (dDiff < 2) {
        const strength = ((25 - ahead) / 22) * (1 - dDiff / 2);
        if (strength > max) max = strength;
      }
    }
  }
  return max;
}
