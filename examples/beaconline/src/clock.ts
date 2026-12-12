const STEP_SECONDS = 1 / 60;
const MAX_FRAME_SECONDS = .08;

export class BattleClock {
  private remainder = 0;

  reset(): void {
    this.remainder = 0;
  }

  advance(frameSeconds: number, speed: number, tick: (seconds: number) => void): void {
    this.remainder += Math.max(0, Math.min(MAX_FRAME_SECONDS, frameSeconds)) * speed;
    const steps = Math.floor((this.remainder + 1e-9) / STEP_SECONDS);
    this.remainder = Math.max(0, this.remainder - steps * STEP_SECONDS);
    for (let i = 0; i < steps; i++) tick(STEP_SECONDS);
  }
}
