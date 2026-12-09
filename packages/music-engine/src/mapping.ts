// Mood → musical parameters (docs/zene-terv.md, step 3). Pure function, no audio: the table the
// thesis describes, and later a JSON config. Starting values, to be tuned by ear.

import type { ModeName } from './theory';

/** The engine's input; structurally the plugin's MoodVector (extra fields are ignored). */
export interface Mood {
  /** -1..1 */
  valence: number;
  /** 0..1 */
  arousal: number;
  /** 0..1 */
  tension: number;
}

export interface MusicParams {
  // Discrete: change on the next chord (bar boundary), with hysteresis.
  mode: ModeName;
  /** Arpeggio notes: 0 = halves, 1 = quarters, 2 = eighths, 3 = sixteenths. */
  density: 0 | 1 | 2 | 3;
  /** 0 = consonant, 1 = + tritone, 2 = + minor 9th. */
  dissonance: 0 | 1 | 2;
  /** 0 = off, 1 = halves, 2 = quarters (a heartbeat; eighths were too fast at high tempo). */
  pulse: 0 | 1 | 2;
  /** A high tonic held in the pad chord (suspense), played by the pad itself so that it blends. */
  pedal: boolean;
  /** A low eighth-note ostinato (D–D–D–E♭) for the most tense passages. */
  ostinato: boolean;
  // Continuous: ramped.
  bpm: number;
  /** Pad attack, seconds. */
  padAttack: number;
  /** Reverb mix 0..1: drier (closer, warmer) for positive valence. */
  reverbWet: number;
  /** Chance that an arpeggio step rests: fewer rests (a flowing line) for positive valence. */
  arpRest: number;
  /** Pad low-pass cutoff, Hz: darker for negative valence. */
  brightness: number;
  /** Drone and noise (a low rumble) levels, dB (SILENT = off). */
  droneDb: number;
  noiseDb: number;
  /** Speed of the rumble's filter sweep, Hz: follows arousal (still when calm, even if tense). */
  sweepHz: number;
}

export const SILENT = -60;

/** Hysteresis around the thresholds: a value this close to a boundary keeps the previous level. */
const HYSTERESIS = 0.05;

/**
 * The thresholds of the discrete levels sit on the label grid. The plugin's moods come from 1..5
 * labels (A, T = (x - 1) / 4: 0, 0.25, 0.5, 0.75, 1), so a threshold is put halfway below a label
 * level: every label is then 0.125 away from any threshold, always on one side of it and outside
 * the hysteresis (on a label value the hysteresis would keep the previous level instead of
 * deciding). `fromLevel(4)` = 0.625: reached by labels 4 and 5.
 */
const fromLevel = (label: 2 | 3 | 4 | 5) => (label - 1.5) / 4;

/**
 * Before the first label, e.g. on the title page (no segment) or after a book change. On the label
 * grid (V3, A2, T1): a quiet pad and arpeggio, no drone, rumble or pulse. (The old 0.3 / 0.2 was
 * past the T2 threshold, so the drone and the rumble made the title page sound tense.)
 */
export const NEUTRAL_MOOD: Mood = { valence: 0, arousal: 0.25, tension: 0 };

export function clampMood(m: Mood): Mood {
  const clamp = (x: number, lo: number, hi: number) => (Number.isFinite(x) ? Math.min(hi, Math.max(lo, x)) : (lo + hi) / 2);
  return { valence: clamp(m.valence, -1, 1), arousal: clamp(m.arousal, 0, 1), tension: clamp(m.tension, 0, 1) };
}

/** `prev` (the current parameters) enables the hysteresis of the discrete levels. */
export function mapMood(mood: Mood, prev?: MusicParams): MusicParams {
  const { valence: v, arousal: a, tension: t } = clampMood(mood);
  const modeLevel = level(v, [-0.3, 0.3], prev && MODES.indexOf(prev.mode));
  return {
    mode: MODES[modeLevel],
    // A1 halves, A2 quarters, A3 eighths, A4–5 sixteenths.
    density: level(a, [fromLevel(2), fromLevel(3), fromLevel(4)], prev?.density) as MusicParams['density'],
    // T3 + tritone, T4–5 + minor 9th.
    dissonance: level(t, [fromLevel(3), fromLevel(4)], prev?.dissonance) as MusicParams['dissonance'],
    // A4 or T4 halves, A5 or T5 quarters.
    pulse: level(Math.max(a, t), [fromLevel(4), fromLevel(5)], prev?.pulse) as MusicParams['pulse'],
    // T4–5. (Most Baskervilles segments are T4–5: see docs/zene-hangolas.md, open question 1.)
    pedal: level(t, [fromLevel(4)], prev && Number(prev.pedal)) === 1,
    ostinato: level(t, [fromLevel(4)], prev && Number(prev.ostinato)) === 1,
    bpm: lerp(56, 112, a) + 12 * Math.max(0, v),
    padAttack: lerp(4, 1, a) * (1 - 0.5 * Math.max(0, v)),
    reverbWet: lerp(0.5, 0.3, Math.max(0, v)),
    arpRest: lerp(0.25, 0.05, (v + 1) / 2),
    brightness: lerp(400, 2000, (v + 1) / 2),
    // Both from T2.
    droneDb: t < fromLevel(2) ? SILENT : lerp(-34, -10, t),
    noiseDb: t < fromLevel(2) ? SILENT : lerp(-48, -34, t),
    sweepHz: lerp(0.03, 0.4, a),
  };
}

const MODES: readonly ModeName[] = ['aeolian', 'dorian', 'ionian'];

/** The number of thresholds reached; stays at `prev` while within HYSTERESIS of the boundary between them. */
export function level(value: number, thresholds: readonly number[], prev?: number): number {
  const next = thresholds.filter(th => value >= th).length;
  if (prev === undefined || prev < 0 || next === prev) return next;
  const boundary = thresholds[Math.min(next, prev)];
  return Math.abs(value - boundary) < HYSTERESIS ? prev : next;
}

function lerp(from: number, to: number, x: number): number {
  return from + (to - from) * x;
}
