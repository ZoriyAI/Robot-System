import type { Profile } from "./types";

const theme = [220, 261.63, 329.63, 196, 220, 261.63, 293.66, 196, 174.61, 220, 261.63, 196, 164.81, 196, 246.94, 293.66];
const sounds = {
  build: [330, 494], wave: [185, 277], ability: [520, 343], win: [392, 587], loss: [198, 132], upgrade: [466, 698],
} as const;

export class BeaconAudio {
  private context: AudioContext | null = null;
  private master: GainNode | null = null;
  private beat = 0;
  private next = 0;

  constructor(private settings: Profile) {}

  unlock() {
    if (!this.context) {
      try {
        this.context = new AudioContext();
        this.master = this.context.createGain();
        this.master.connect(this.context.destination);
        this.update();
      } catch { return; }
    }
    void this.context.resume().catch(() => undefined);
  }

  update() {
    if (this.context && this.master) this.master.gain.setTargetAtTime(this.settings.volume, this.context.currentTime, .04);
  }

  private tone(frequency: number, time: number, length: number, level: number, type: OscillatorType) {
    if (!this.context || !this.master) return;
    const oscillator = this.context.createOscillator();
    const envelope = this.context.createGain();
    oscillator.type = type;
    oscillator.frequency.value = frequency;
    envelope.gain.setValueAtTime(.001, time);
    envelope.gain.exponentialRampToValueAtTime(level, time + .016);
    envelope.gain.exponentialRampToValueAtTime(.001, time + length);
    oscillator.connect(envelope);
    envelope.connect(this.master);
    oscillator.start(time);
    oscillator.stop(time + length + .02);
  }

  effect(name: keyof typeof sounds) {
    if (!this.settings.effects || !this.context || this.context.state !== "running") return;
    const now = this.context.currentTime;
    sounds[name].forEach((freq, i) => this.tone(freq, now + i * .085, .29, .12, "triangle"));
  }

  tick(active: boolean) {
    if (!this.context || this.context.state !== "running") return;
    const now = this.context.currentTime;
    if (!active || !this.settings.music) { this.next = now + .03; return; }
    if (this.next < now) this.next = now + .02;
    while (this.next < now + .09) {
      const note = theme[this.beat % theme.length];
      this.tone(note, this.next, .63, .038, "sine");
      if (this.beat % 4 === 0) this.tone(note / 2, this.next, 1.02, .067, "triangle");
      this.beat++;
      this.next += .38;
    }
  }
}
