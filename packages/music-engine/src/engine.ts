// The Tone.js engine: pad, arpeggio, drone, noise and pulse, driven by mapMood().
// Smoothing (instead of the later director): continuous parameters ramp over RAMP seconds;
// discrete ones (mode, density, dissonance, pulse) change on the next chord.
// Tone.js has one global context and transport: use one engine at a time.

import * as Tone from 'tone';

import { type Mood, type MusicParams, NEUTRAL_MOOD, SILENT, clampMood, mapMood } from './mapping';
import { TONIC, chordNotes, progression } from './theory';

export interface MusicEngine {
  /**
   * Starts (or resumes) the music with a fade-in. Call it from a user gesture (autoplay rules).
   * Right after a stop() it waits for the fade-out to end; a stop() in the meantime cancels it.
   */
  start(): Promise<void>;
  /** Fades out and pauses. */
  stop(): void;
  /** 0..1 */
  setVolume(volume: number): void;
  setMood(mood: Mood): void;
  /** For the debug view. */
  getState(): EngineState;
  /** Releases the audio nodes. */
  dispose(): void;
}

export interface EngineState {
  running: boolean;
  mood: Mood;
  /** What the mood asks for now. */
  target: MusicParams;
  /** What is playing (the discrete ones lag until the next chord). */
  active: MusicParams;
  /** Chord counter since the start. */
  chord: number;
  /** The current chord, as note names. */
  chordNotes: string[];
}

export interface EngineOptions {
  /** Seconds over which the continuous parameters follow a mood change. Default 8. */
  rampSeconds?: number;
}

/** Master level at volume 1, dB. */
const MASTER_DB = -8;
const FADE_IN = 3;
const FADE_OUT = 2;
/** Target chord length; rounded to whole bars at the current tempo. */
const CHORD_SECONDS = 5;
/**
 * Above this tempo the ostinato plays quarters instead of eighths. On the label grid the tempos are
 * 56 + 14·(A − 1), plus 6 at V4 and 12 at V5: A3 with V ≤ 3 is exactly 84 (eighths) and the next
 * value up is 90 (A3, V4: quarters). Halfway between them, so that no label sits on the boundary.
 */
const OSTINATO_QUARTERS_ABOVE_BPM = 87;
/** The pad filter's slow sweep, so that a held chord does not sound frozen. */
const PAD_SWEEP_HZ = 0.07;

type Graph = ReturnType<typeof buildGraph>;

export function createMusicEngine(options: EngineOptions = {}): MusicEngine {
  const ramp = options.rampSeconds ?? 8;
  let mood = NEUTRAL_MOOD;
  let target = mapMood(mood);
  let active = target;
  let volumeDb = MASTER_DB;
  let running = false;
  let graph: Graph | null = null;
  /**
   * Bumped by every start() and stop(): a start() that waited (for the audio context, the reverb or
   * a fade-out) gives up if the user pressed stop or start again in the meantime.
   */
  let request = 0;
  /** When the fade-out of the last stop() ends (Tone time); a start() before that waits for it. */
  let stoppedAt = 0;
  let chord = 0;
  let notes: number[] = [];

  /** Bars left in the current chord. */
  let barsLeft = 0;
  function onBar(time: number) {
    if (!graph) return;
    if (--barsLeft > 0) return;
    active = target; // discrete changes take effect on the chord boundary
    // A chord lasts about CHORD_SECONDS whatever the tempo: 1 bar when slow, 2 when fast.
    const barSeconds = (4 * 60) / Tone.getTransport().bpm.value;
    barsLeft = Math.max(1, Math.round(CHORD_SECONDS / barSeconds));
    graph.pad.set({ envelope: { attack: active.padAttack } });
    ostinatoEvery = Tone.getTransport().bpm.value > OSTINATO_QUARTERS_ABOVE_BPM ? 2 : 1;
    const prog = progression(active.mode, Math.floor(chord / 8)); // the variant changes every 8 chords
    notes = chordNotes(active.mode, prog[chord % prog.length], active.dissonance);
    if (active.pedal) notes.push(TONIC + 24); // D5, held through the chord
    graph.pad.triggerAttackRelease(notes.map(midiHz), barsLeft * barSeconds, time, 0.6);
    chord++;
  }

  let arpStep = 0;
  function onArp(time: number) {
    if (!graph || notes.length === 0) return;
    const every = [8, 4, 2, 1][active.density]; // in sixteenths
    const step = arpStep++;
    if (step % every !== 0 || Math.random() < active.arpRest) return;
    // In major a music box, two octaves up; otherwise the softer bell, one octave up
    // (a music box in a dark scene would be a horror cliché).
    const box = active.mode === 'ionian';
    const upper = notes.slice(0, 4).map(n => n + (box ? 24 : 12)); // the consonant part
    const note = upper[(step / every) % upper.length];
    const voice = box ? graph.musicBox : graph.arp;
    voice.triggerAttackRelease(midiHz(note), '8n', time, 0.3 + Math.random() * 0.3);
  }

  let pulseStep = 0;
  /** On quarter notes: level 1 every half note, level 2 every beat (at most ~112 a minute). */
  function onPulse(time: number) {
    if (!graph) return;
    const step = pulseStep++;
    if (active.pulse === 0 || (active.pulse === 1 && step % 2 !== 0)) return;
    graph.pulse.triggerAttackRelease(midiHz(TONIC - 24), '16n', time, step % 4 === 0 ? 0.8 : 0.5);
  }

  /** Eighths on the tonic two octaves down, with a half-step neighbour (E♭) closing each group of four. */
  /** Played in eighths when slow, in quarters when fast: about 2 notes a second either way. */
  const OSTINATO = [0, 0, 0, 1];
  let ostinatoStep = 0;
  let ostinatoNote = 0;
  let ostinatoEvery = 1; // in eighths; set on each chord, so it never changes mid-pattern
  function onOstinato(time: number) {
    if (!graph) return;
    const step = ostinatoStep++;
    if (!active.ostinato || step % ostinatoEvery !== 0) return;
    const n = ostinatoNote++;
    const note = TONIC - 12 + OSTINATO[n % OSTINATO.length];
    graph.ostinato.triggerAttackRelease(midiHz(note), '16n', time, n % 2 === 0 ? 0.8 : 0.55);
  }

  function applyContinuous(seconds: number) {
    if (!graph) return;
    Tone.getTransport().bpm.rampTo(target.bpm, seconds);
    graph.padFilter.frequency.rampTo(target.brightness, seconds);
    graph.reverb.wet.rampTo(target.reverbWet, seconds);
    graph.drone.volume.rampTo(target.droneDb, seconds);
    graph.noise.volume.rampTo(target.noiseDb, seconds);
    graph.noiseFilter.frequency.rampTo(target.sweepHz, seconds);
  }

  return {
    async start() {
      const mine = ++request;
      await Tone.start();
      if (!graph) {
        graph = buildGraph(target, { onBar, onArp, onPulse, onOstinato });
        await graph.reverb.ready;
      }
      // A stop() schedules the transport, drone and noise to stop at the end of its fade-out; a
      // restart before that would be cut off by them, so it waits until they have stopped.
      const wait = stoppedAt - Tone.now();
      if (wait > 0) await new Promise(resolve => setTimeout(resolve, wait * 1000 + 50));
      if (mine !== request || running || !graph) return;
      running = true;
      applyContinuous(0.05);
      graph.master.volume.cancelScheduledValues(Tone.now());
      graph.master.volume.value = SILENT;
      graph.master.volume.rampTo(volumeDb, FADE_IN);
      graph.drone.triggerAttack(midiHz(TONIC - 24));
      graph.noise.start();
      Tone.getTransport().start('+0.1');
    },

    stop() {
      ++request;
      if (!graph || !running) return;
      running = false;
      graph.master.volume.rampTo(SILENT, FADE_OUT);
      stoppedAt = Tone.now() + FADE_OUT + 0.1;
      const end = `+${FADE_OUT + 0.1}`;
      graph.drone.triggerRelease(end);
      graph.noise.stop(end);
      Tone.getTransport().stop(end);
    },

    setVolume(volume) {
      const v = Math.min(1, Math.max(0, volume));
      volumeDb = v <= 0.001 ? SILENT : MASTER_DB + 20 * Math.log10(v);
      if (graph && running) graph.master.volume.rampTo(volumeDb, 0.3);
    },

    setMood(next) {
      mood = clampMood(next);
      target = mapMood(mood, target);
      if (running) applyContinuous(ramp);
    },

    getState() {
      return {
        running,
        mood,
        target,
        active,
        chord,
        chordNotes: notes.map(n => Tone.Frequency(n, 'midi').toNote()),
      };
    },

    dispose() {
      ++request;
      if (!graph) return;
      Tone.getTransport().stop();
      Tone.getTransport().cancel();
      graph.dispose();
      graph = null;
      running = false;
    },
  };
}

function buildGraph(
  p: MusicParams,
  on: Record<'onBar' | 'onArp' | 'onPulse' | 'onOstinato', (time: number) => void>,
) {
  const master = new Tone.Volume(SILENT).toDestination();
  const reverb = new Tone.Reverb({ decay: 9, wet: 0.5 }).connect(master);

  // The mood sets the pad's brightness (padFilter, ramped); a slow sweep on top keeps it moving.
  const padSweep = new Tone.AutoFilter({ frequency: PAD_SWEEP_HZ, baseFrequency: 400, octaves: 2.5, depth: 0.6 })
    .connect(reverb)
    .start();
  // -24 dB/octave: rounder than the default -12, fewer buzzy saw harmonics.
  const padFilter = new Tone.Filter({ frequency: p.brightness, type: 'lowpass', rolloff: -24 }).connect(padSweep);
  const pad = new Tone.PolySynth(Tone.Synth, {
    // Triangle: soft, flute-like (the sawtooth was too buzzy against the other voices).
    // Fewer harmonics sound quieter at the same level, hence -24 dB rather than the saw's -26.
    oscillator: { type: 'fattriangle', count: 3, spread: 18 },
    envelope: { attack: p.padAttack, decay: 1, sustain: 0.8, release: 5 },
    volume: -24,
  }).connect(padFilter);
  pad.maxPolyphony = 24; // long releases overlap the next chord

  const arp = new Tone.FMSynth({
    harmonicity: 2,
    modulationIndex: 3,
    envelope: { attack: 0.005, decay: 0.4, sustain: 0, release: 1.2 },
    volume: -24,
  }).connect(reverb);

  // A music box: a bright metallic ping (short modulation envelope), then a pure decaying tone.
  // Polyphonic, so that the notes ring over each other.
  const musicBox = new Tone.PolySynth(Tone.FMSynth, {
    harmonicity: 4,
    modulationIndex: 6,
    oscillator: { type: 'sine' },
    modulation: { type: 'sine' },
    envelope: { attack: 0.001, decay: 1.4, sustain: 0, release: 1.4 },
    modulationEnvelope: { attack: 0.001, decay: 0.2, sustain: 0, release: 0.2 },
    volume: -22,
  }).connect(reverb);

  const droneFilter = new Tone.Filter(220, 'lowpass').connect(reverb);
  const drone = new Tone.FMSynth({ harmonicity: 0.5, modulationIndex: 2, volume: p.droneDb }).connect(droneFilter);

  // A low rumble, not a hiss: the filter stays below ~450 Hz.
  const noiseFilter = new Tone.AutoFilter({ frequency: p.sweepHz, baseFrequency: 80, octaves: 2.5 }).connect(reverb).start();
  const noise = new Tone.Noise({ type: 'brown', volume: p.noiseDb }).connect(noiseFilter);


  const pulse = new Tone.MembraneSynth({
    pitchDecay: 0.03,
    octaves: 3,
    envelope: { attack: 0.001, decay: 0.25, sustain: 0, release: 0.2 },
    volume: -18,
  }).connect(master);

  // A muted low string: a saw with a short filter envelope; dry for definition, a little reverb for space.
  const ostinato = new Tone.MonoSynth({
    oscillator: { type: 'sawtooth' },
    filter: { Q: 1.5, type: 'lowpass' },
    filterEnvelope: { attack: 0.005, decay: 0.15, sustain: 0.1, release: 0.2, baseFrequency: 110, octaves: 2.5 },
    envelope: { attack: 0.005, decay: 0.2, sustain: 0.15, release: 0.25 },
    volume: -20,
  });
  ostinato.connect(master);
  ostinato.connect(reverb);

  Tone.getTransport().bpm.value = p.bpm;
  const loops = [
    new Tone.Loop(on.onBar, '1m').start(0),
    new Tone.Loop(on.onArp, '16n').start(0),
    new Tone.Loop(on.onPulse, '4n').start(0),
    new Tone.Loop(on.onOstinato, '8n').start(0),
  ];

  return {
    master, reverb, padFilter, pad, arp, musicBox, droneFilter, drone, noiseFilter, noise, pulse, ostinato,
    dispose() {
      for (const node of [...loops, pad, arp, musicBox, drone, droneFilter, noise, noiseFilter, pulse, ostinato, padFilter, padSweep, reverb, master]) {
        node.dispose();
      }
    },
  };
}

function midiHz(note: number): number {
  return Tone.Frequency(note, 'midi').toFrequency();
}
