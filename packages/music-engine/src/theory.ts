// Modes, chord progressions and voicings. Pure functions, MIDI note numbers.

/** Parallel modes on one tonic: a valence change colours the harmony without a key jump. */
export type ModeName = 'aeolian' | 'dorian' | 'ionian';

const SCALES: Record<ModeName, readonly number[]> = {
  ionian: [0, 2, 4, 5, 7, 9, 11], // major: bright
  dorian: [0, 2, 3, 5, 7, 9, 10], // minor with a raised 6th: in between
  aeolian: [0, 2, 3, 5, 7, 8, 10], // natural minor: dark
};

/** Chord roots as scale degrees (0 = tonic). Two variants per mode, alternating, against monotony. */
const PROGRESSIONS: Record<ModeName, readonly (readonly number[])[]> = {
  aeolian: [[0, 5, 2, 6], [0, 3, 5, 4]], // i–VI–III–VII, i–iv–VI–v
  dorian: [[0, 3, 0, 6], [0, 1, 3, 0]], // i–IV–i–VII, i–ii–IV–i
  ionian: [[0, 3, 5, 4], [0, 4, 5, 3]], // I–IV–vi–V, I–V–vi–IV
};

/** D3. One tonic for the whole engine. */
export const TONIC = 50;

export function progression(mode: ModeName, variant: number): readonly number[] {
  const all = PROGRESSIONS[mode];
  return all[variant % all.length];
}

/** The MIDI note of a scale degree (degrees may go past 6: next octave). */
export function degreeNote(mode: ModeName, degree: number, tonic = TONIC): number {
  const scale = SCALES[mode];
  return tonic + 12 * Math.floor(degree / 7) + scale[((degree % 7) + 7) % 7];
}

/**
 * A pad voicing on a scale degree, spread for an open sound: root, 5th, 7th, 10th; in major
 * root, 5th, octave, 10th (the major 7th sounded dreamy and floating rather than happy).
 * dissonance 1 adds a tritone above the root, 2 also a minor 9th.
 */
export function chordNotes(mode: ModeName, degree: number, dissonance: 0 | 1 | 2): number[] {
  const root = degreeNote(mode, degree);
  const colour = mode === 'ionian' ? root + 12 : degreeNote(mode, degree + 6);
  const notes = [root, degreeNote(mode, degree + 4), colour, degreeNote(mode, degree + 9)];
  if (dissonance >= 1) notes.push(root + 6 + 12);
  if (dissonance >= 2) notes.push(root + 13);
  return notes;
}
