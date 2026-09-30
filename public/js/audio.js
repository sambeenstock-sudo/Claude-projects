// Audio engine: pentatonic tap voices + a gliding synth, in three themes.
// Tone.js is loaded as a classic script (vendor/tone/Tone.js) and exposes `Tone`.
const Tone = window.Tone;

// C major pentatonic, one note per object (bottom object = lowest note).
// Any combination of these notes sounds consonant together.
const SCALE_MIDI = [60, 62, 64, 67, 69, 72, 74]; // C4 D4 E4 G4 A4 C5 D5
const PENTATONIC_CLASSES = [0, 2, 4, 7, 9];

// The glide synth spans this range from the bottom to the top of the screen.
const GLIDE_LOW = 48; // C3
const GLIDE_HIGH = 79; // G5
// 0 = pure continuous glide, 1 = hard snap to the scale. In between, the pitch
// slides freely but leans toward pentatonic notes so it stays in key.
const SCALE_MAGNET = 0.6;

const THEMES = [
  {
    id: 'marimba',
    label: 'Marimba',
    transpose: -12,
    duration: 0.5,
    reverb: 0.22,
    delay: 0.08,
    voice: () => new Tone.PolySynth(Tone.FMSynth, {
      maxPolyphony: 10,
      volume: -4,
      harmonicity: 4,
      modulationIndex: 1.6,
      oscillator: { type: 'sine' },
      modulation: { type: 'sine' },
      envelope: { attack: 0.002, decay: 0.7, sustain: 0, release: 0.5 },
      modulationEnvelope: { attack: 0.002, decay: 0.12, sustain: 0, release: 0.1 },
    }),
    glide: () => new Tone.Synth({
      volume: -10,
      portamento: 0.06,
      oscillator: { type: 'triangle' },
      envelope: { attack: 0.06, decay: 0.2, sustain: 0.85, release: 0.6 },
    }),
  },
  {
    id: 'pad',
    label: 'Synth pad',
    transpose: 0,
    duration: 1.4,
    reverb: 0.45,
    delay: 0.12,
    voice: () => new Tone.PolySynth(Tone.Synth, {
      maxPolyphony: 10,
      volume: -11,
      oscillator: { type: 'fatsawtooth', count: 3, spread: 24 },
      envelope: { attack: 0.18, decay: 0.8, sustain: 0.45, release: 2.2 },
    }),
    glide: () => new Tone.Synth({
      volume: -13,
      portamento: 0.12,
      oscillator: { type: 'fatsawtooth', count: 2, spread: 18 },
      envelope: { attack: 0.25, decay: 0.3, sustain: 0.9, release: 1.2 },
    }),
  },
  {
    id: 'bells',
    label: 'Bells',
    transpose: 12,
    duration: 0.4,
    reverb: 0.4,
    delay: 0.18,
    voice: () => new Tone.PolySynth(Tone.FMSynth, {
      maxPolyphony: 10,
      volume: -5,
      harmonicity: 3.01,
      modulationIndex: 12,
      oscillator: { type: 'sine' },
      modulation: { type: 'sine' },
      envelope: { attack: 0.001, decay: 2.4, sustain: 0, release: 2.4 },
      modulationEnvelope: { attack: 0.002, decay: 1.1, sustain: 0, release: 0.8 },
    }),
    glide: () => new Tone.Synth({
      volume: -12,
      portamento: 0.05,
      oscillator: { type: 'sine' },
      envelope: { attack: 0.03, decay: 0.2, sustain: 0.8, release: 0.9 },
    }),
  },
];

function nearestPentatonic(midi) {
  const octave = Math.floor(midi / 12);
  let best = midi;
  let bestDist = Infinity;
  for (let o = octave - 1; o <= octave + 1; o++) {
    for (const pc of PENTATONIC_CLASSES) {
      const m = o * 12 + pc;
      const d = Math.abs(m - midi);
      if (d < bestDist) { bestDist = d; best = m; }
    }
  }
  return best;
}

const midiToHz = (m) => 440 * Math.pow(2, (m - 69) / 12);
const clamp01 = (v) => Math.min(1, Math.max(0, v));

export function createAudio() {
  let ready = false;
  let themeIndex = 0;
  let voices = [];
  let glides = [];
  let glideFilter;
  let vibrato;
  let delay;
  let reverb;
  let glideActive = false;

  async function start() {
    if (ready) return;
    // Let iOS play through the ringer/silent switch where supported.
    try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch { /* ignore */ }
    await Tone.start();
    // Shorter scheduling lookahead = snappier response to taps.
    Tone.getContext().lookAhead = 0.02;

    const limiter = new Tone.Limiter(-1).toDestination();
    reverb = new Tone.Reverb({ decay: 4.5, preDelay: 0.02, wet: THEMES[0].reverb }).connect(limiter);
    delay = new Tone.FeedbackDelay({ delayTime: '8n.', feedback: 0.3, wet: THEMES[0].delay }).connect(reverb);
    const bus = new Tone.Gain(1.4).connect(delay);

    glideFilter = new Tone.Filter({ type: 'lowpass', frequency: 1800, Q: 1.5 }).connect(bus);
    vibrato = new Tone.Vibrato({ frequency: 5, depth: 0.08 }).connect(glideFilter);

    voices = THEMES.map((t) => t.voice().connect(bus));
    glides = THEMES.map((t) => t.glide().connect(vibrato));

    await reverb.ready;
    ready = true;
  }

  function theme() {
    return THEMES[themeIndex];
  }

  /** Play the note belonging to object `index`. */
  function playNote(index, velocity = 0.85) {
    if (!ready) return;
    const t = theme();
    const midi = SCALE_MIDI[index % SCALE_MIDI.length] + t.transpose;
    voices[themeIndex].triggerAttackRelease(midiToHz(midi), t.duration, Tone.now(), velocity);
  }

  function glidePitch(y01) {
    const raw = GLIDE_LOW + clamp01(y01) * (GLIDE_HIGH - GLIDE_LOW);
    const snapped = nearestPentatonic(raw);
    return midiToHz(raw + (snapped - raw) * SCALE_MAGNET);
  }

  function glideCutoff(x01) {
    return 500 * Math.pow(10, clamp01(x01) * 0.9); // ~500 Hz .. ~4 kHz
  }

  /** y01: 0 = bottom of screen, 1 = top. x01: 0 = left, 1 = right. */
  function glideStart(y01, x01) {
    if (!ready) return;
    const synth = glides[themeIndex];
    glideFilter.frequency.value = glideCutoff(x01);
    synth.triggerAttack(glidePitch(y01), Tone.now(), 0.8);
    glideActive = true;
  }

  function glideMove(y01, x01) {
    if (!ready || !glideActive) return;
    glides[themeIndex].setNote(glidePitch(y01));
    glideFilter.frequency.rampTo(glideCutoff(x01), 0.08);
  }

  function glideEnd() {
    if (!ready || !glideActive) return;
    glides[themeIndex].triggerRelease(Tone.now());
    glideActive = false;
  }

  function cycleTheme() {
    glideEnd();
    themeIndex = (themeIndex + 1) % THEMES.length;
    const t = theme();
    if (ready) {
      reverb.wet.rampTo(t.reverb, 0.3);
      delay.wet.rampTo(t.delay, 0.3);
    }
    return t;
  }

  return {
    start,
    playNote,
    glideStart,
    glideMove,
    glideEnd,
    cycleTheme,
    get theme() { return theme(); },
    get ready() { return ready; },
    noteCount: SCALE_MIDI.length,
  };
}
