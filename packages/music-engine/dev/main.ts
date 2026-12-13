// Dev page: V/A/T sliders → setMood(), presets, and the engine's state.
import { type Mood, createMusicEngine } from '../src';

const engine = createMusicEngine();

const input = (id: string) => document.getElementById(id) as HTMLInputElement;
const sliders = { valence: input('valence'), arousal: input('arousal'), tension: input('tension') };
const volume = input('volume');

/** The 1..5 labels of the plugin (Qwen) mapped like MoodVector: V = (v-3)/2, A, T = (x-1)/4. */
const fromLabels = (v: number, a: number, t: number): Mood => ({ valence: (v - 3) / 2, arousal: (a - 1) / 4, tension: (t - 1) / 4 });

const PRESETS: Record<string, Mood> = {
  'calm, bright': fromLabels(4, 1, 1),
  'calm, dark': fromLabels(2, 2, 2),
  'tense, slow': fromLabels(2, 2, 4),
  'climax, slow': fromLabels(2, 2, 5),
  'action': fromLabels(1, 5, 5),
  'Anne (mean)': { valence: 0.3, arousal: 0.51, tension: 0.29 },
  'Baskervilles (mean)': { valence: -0.11, arousal: 0.65, tension: 0.71 },
};

function currentMood(): Mood {
  return {
    valence: Number(sliders.valence.value),
    arousal: Number(sliders.arousal.value),
    tension: Number(sliders.tension.value),
  };
}

function showValues() {
  for (const [key, el] of Object.entries(sliders)) {
    document.getElementById(`${key}-out`)!.textContent = Number(el.value).toFixed(2);
  }
  document.getElementById('volume-out')!.textContent = Number(volume.value).toFixed(2);
}

for (const el of Object.values(sliders)) {
  el.addEventListener('input', () => {
    showValues();
    engine.setMood(currentMood());
  });
}
volume.addEventListener('input', () => {
  showValues();
  engine.setVolume(Number(volume.value));
});

const presets = document.getElementById('presets')!;
for (const [name, mood] of Object.entries(PRESETS)) {
  const button = document.createElement('button');
  button.textContent = name;
  button.addEventListener('click', () => {
    sliders.valence.value = String(mood.valence);
    sliders.arousal.value = String(mood.arousal);
    sliders.tension.value = String(mood.tension);
    showValues();
    engine.setMood(currentMood());
  });
  presets.appendChild(button);
}

document.getElementById('start')!.addEventListener('click', () => {
  engine.setMood(currentMood());
  engine.setVolume(Number(volume.value));
  void engine.start();
});
document.getElementById('stop')!.addEventListener('click', () => engine.stop());

const stateEl = document.getElementById('state')!;
setInterval(() => {
  const s = engine.getState();
  const p = (x: typeof s.active) =>
    `mode ${x.mode}, density ${x.density}, dissonance ${x.dissonance}, pulse ${x.pulse}, pedal ${x.pedal}, ostinato ${x.ostinato}`;
  stateEl.textContent = [
    `running   ${s.running}`,
    `playing   ${p(s.active)}`,
    `target    ${p(s.target)}`,
    `bpm ${s.target.bpm.toFixed(0)}, pad attack ${s.target.padAttack.toFixed(1)} s, reverb ${s.target.reverbWet.toFixed(2)}, arp rests ${s.target.arpRest.toFixed(2)}, brightness ${s.target.brightness.toFixed(0)} Hz`,
    `drone ${s.target.droneDb.toFixed(0)} dB, rumble ${s.target.noiseDb.toFixed(0)} dB, sweep ${s.target.sweepHz.toFixed(2)} Hz`,
    `chord #${s.chord}: ${s.chordNotes.join(' ')}`,
  ].join('\n');
}, 250);

showValues();
