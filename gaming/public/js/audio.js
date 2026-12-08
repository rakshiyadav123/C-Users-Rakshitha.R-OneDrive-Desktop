/* Procedural Web Audio API sound effects (zero external audio files). */
class SoundEngine {
  constructor() {
    this.ctx = null;
    this.muted = false;
  }

  _ensureContext() {
    if (this.muted) return null;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  toggleMute() {
    this.muted = !this.muted;
    return this.muted;
  }

  playTone(freq, endFreq, duration, type = "sine", gainVal = 0.08) {
    const ctx = this._ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    osc.frequency.exponentialRampToValueAtTime(Math.max(30, endFreq), now + duration);
    gain.gain.setValueAtTime(gainVal, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration);
  }

  shoot() {
    this.playTone(720, 220, 0.08, "triangle", 0.06);
  }

  hit() {
    this.playTone(190, 80, 0.09, "sawtooth", 0.07);
  }

  dash() {
    this.playTone(320, 680, 0.12, "sine", 0.06);
  }

  powerup() {
    this.playTone(440, 880, 0.16, "triangle", 0.07);
  }

  kill() {
    this.playTone(260, 55, 0.24, "sawtooth", 0.1);
  }
}

window.soundEngine = new SoundEngine();
