// The speaking character: lip-sync, blinking and gentle head movement.
//
// There are two kinds of face:
//   "drawing" - an illustration, one per person in static/faces/ (face-drawing.js)
//   "photo"   - Swami Vivekananda's 1893 photograph, moved with WebGL (face-photo.js)
// Everyone has a drawing. For Swami Vivekananda, FACE_STYLE in the .env file chooses
// between the two; ?face=photo or ?face=drawing in the address gives a quick look.
// This file does the lip-sync and decides how the face should look; the face files draw it.
//
// How the lip-sync works (no video needed):
//   Every sound the page plays goes through one Web Audio "analyser". About 60 times a
//   second we measure how loud the voice is right now, and how its energy is spread
//   between low, middle and high pitches:
//     loud            -> mouth opens         quiet / pause  -> mouth closes
//     more high pitch -> wider lips ("ee")   more low pitch -> rounder lips ("oo")
//     hissing sounds  -> teeth showing ("s", "f")
//   Because we measure the sound that is actually playing, the lips stay in time with
//   the voice and close as soon as it stops.
window.Avatar = (() => {
  "use strict";

  const root = document.getElementById("avatar");
  const frameEl = root && root.querySelector(".avatar-frame");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));

  // ---------- Listening to the voice ----------
  let analyser = null;
  let timeData = null;
  let freqData = null;
  let peak = 0.12;   // loudest recent level, so quiet and loud voices both move the lips well

  // Each voice is a little different, so the "ee", "oo" and "s" signals are compared
  // with that voice's own running average instead of fixed numbers.
  const stats = {
    bright: { mean: -1.2, sd: 0.4 },
    round: { mean: 0.1, sd: 0.4 },
    hiss: { mean: -2.0, sd: 0.5 },
  };
  function zScore(name, value, learn) {
    const s = stats[name];
    if (learn) {
      const a = 0.03;
      s.mean += a * (value - s.mean);
      s.sd = Math.max(0.15, Math.sqrt((1 - a) * s.sd * s.sd + a * (value - s.mean) ** 2));
    }
    return (value - s.mean) / s.sd;
  }

  // Returns the node that every speech sound should be connected to.
  function connect(ctx) {
    if (analyser && analyser.context === ctx) return analyser;
    try {
      analyser = ctx.createAnalyser();
      analyser.fftSize = 1024;
      analyser.smoothingTimeConstant = 0.35;
      analyser.connect(ctx.destination);
      timeData = new Float32Array(analyser.fftSize);
      freqData = new Float32Array(analyser.frequencyBinCount);
      return analyser;
    } catch (err) {
      console.warn("Lip-sync is not available:", err);
      analyser = null;
      return ctx.destination;
    }
  }

  function bandPower(fromHz, toHz) {
    const binHz = analyser.context.sampleRate / analyser.fftSize;
    const a = Math.max(1, Math.floor(fromHz / binHz));
    const b = Math.min(freqData.length - 1, Math.ceil(toHz / binHz));
    let sum = 0;
    for (let i = a; i <= b; i++) sum += Math.pow(10, freqData[i] / 10); // dB -> power
    return sum / (b - a + 1) + 1e-12;
  }

  // What the mouth should look like for the sound playing right now.
  function targetFromAudio(dt) {
    analyser.getFloatTimeDomainData(timeData);
    let sum = 0;
    for (let i = 0; i < timeData.length; i++) sum += timeData[i] * timeData[i];
    const rms = Math.sqrt(sum / timeData.length);

    peak = Math.max(rms, Math.max(0.05, peak * Math.pow(0.9997, dt)));
    const floor = 0.008;
    const loud = clamp((rms - floor) / (peak * 0.75 - floor));
    if (loud < 0.07) return { open: 0, wide: 0, round: 0, teeth: 0, level: loud };

    analyser.getFloatFrequencyData(freqData);
    const low = bandPower(150, 700);
    const mid = bandPower(700, 1800);
    const high = bandPower(1800, 4000);
    const hiss = bandPower(4000, 9000);
    const learn = loud > 0.2;
    const zBright = zScore("bright", Math.log10(high / (low + mid)), learn);
    const zRound = zScore("round", Math.log10(low / mid), learn);
    const zHiss = zScore("hiss", Math.log10(hiss / (low + mid)), learn);

    const wide = clamp((zBright - 0.3) / 1.4);
    const round = clamp((zRound - 0.4) / 1.4) * (1 - wide);
    const teeth = clamp((zHiss - 0.9) / 1.0);
    let open = Math.pow(loud, 0.8) * (1 - 0.35 * wide);
    if (teeth > 0.3) open = Math.min(open, 0.28);
    return { open, wide, round, teeth, level: loud };
  }

  // ---------- Pretend lip movement (only for the browser's backup voice) ----------
  // The browser's built-in voice can't be measured, so we make natural-looking
  // syllables while it talks, and close the mouth briefly at each new word.
  let fake = false;
  let syllable = { until: 0, shape: null };
  function targetFromPattern(now) {
    if (now >= syllable.until) {
      const gap = Math.random() < 0.25;
      syllable = {
        until: now + (gap ? 70 : 130 + Math.random() * 140),
        shape: gap ? null : {
          open: 0.35 + Math.random() * 0.6,
          wide: Math.random() < 0.3 ? Math.random() : 0,
          round: Math.random() < 0.25 ? Math.random() : 0,
          teeth: Math.random() < 0.12 ? 0.8 : 0,
        },
      };
    }
    const s = syllable.shape;
    return s ? { ...s, level: s.open } : { open: 0, wide: 0, round: 0, teeth: 0, level: 0 };
  }
  function wordBoundary() { syllable = { until: performance.now() + 60, shape: null }; }

  // ---------- Blinking ----------
  let blinkStart = -1;
  const BLINK_MS = 190;                 // close and open again
  function blinkAmount(now) {
    if (blinkStart < 0) return 0;
    const t = (now - blinkStart) / BLINK_MS;
    if (t >= 1) { blinkStart = -1; return 0; }
    return t < 0.4 ? t / 0.4 : 1 - (t - 0.4) / 0.6;   // fast close, slower open
  }
  function scheduleBlink() {
    setTimeout(() => {
      blinkStart = performance.now();
      if (Math.random() < 0.2) setTimeout(() => { blinkStart = performance.now(); }, 280);
      scheduleBlink();
    }, 2400 + Math.random() * 3600);
  }

  // ---------- Animation loop ----------
  // ?pose=open,wide,round,teeth,blink in the address holds the face still (for checking the face).
  const poseParam = new URLSearchParams(location.search).get("pose");
  const heldPose = poseParam && (() => {
    const [open = 0, wide = 0, round = 0, teeth = 0, blink = 0] = poseParam.split(",").map(Number);
    return { open, wide, round, teeth, blink };
  })();
  let face = null;        // the face being shown (it can draw itself)
  let faceName = null;
  let state = "idle";
  const mouth = { open: 0, wide: 0, round: 0, teeth: 0 };
  let level = 0;
  let last = performance.now();
  let sway = 0;
  let nod = 0;

  function frame(now) {
    const dt = Math.min(100, now - last);
    last = now;

    let target = { open: 0, wide: 0, round: 0, teeth: 0, level: 0 };
    if (state === "speaking") {
      if (fake) target = targetFromPattern(now);
      else if (analyser) target = targetFromAudio(dt);
    }

    // Opening is quick, closing a little slower: this looks like real speech.
    for (const k of ["open", "wide", "round", "teeth"]) {
      const rate = target[k] > mouth[k] ? 0.6 : 0.38;
      mouth[k] += (target[k] - mouth[k]) * (1 - Math.pow(1 - rate, dt / 16.7));
    }
    level += (target.level - level) * (1 - Math.pow(0.85, dt / 16.7));
    root.style.setProperty("--level", level.toFixed(3));

    // Gentle head movement: slow breathing always, a little more while speaking.
    let angle = 0, scale = 1, dy = 0;
    if (!reducedMotion) {
      const want = state === "speaking"
        ? Math.sin(now / 1100) * 0.7 + Math.sin(now / 470) * 0.35 * level
        : state === "listening" ? 0.6 : Math.sin(now / 2300) * 0.25;
      sway += (want - sway) * (1 - Math.pow(0.94, dt / 16.7));
      nod += ((state === "speaking" ? level * 1.6 : 0) - nod) * (1 - Math.pow(0.8, dt / 16.7));
      angle = sway;
      scale = 1 + 0.004 * Math.sin(now / 1600);   // breathing
      dy = nod;
    }

    if (face) {
      if (heldPose) face.draw({ ...heldPose, angle: 0, scale: 1, dx: 0, dy: 0, level: 0 });
      else face.draw({ ...mouth, blink: blinkAmount(now), angle, scale, dx: 0, dy, level });
    }
    requestAnimationFrame(frame);
  }

  // ---------- Choosing the face ----------
  // The server says which face to show; ?face=photo or ?face=drawing at the end of the
  // address overrides that. Only faces this person has (data-faces in the page) count.
  const ALL_FACES = { photo: window.FacePhoto, drawing: window.FaceDrawing };
  const FACES = {};
  for (const name of (root ? root.dataset.faces.split(" ") : [])) FACES[name] = ALL_FACES[name];
  const faceFromAddress = new URLSearchParams(location.search).get("face");

  function setFace(name) {
    if (!root) return;
    if (FACES[faceFromAddress]) name = faceFromAddress;
    if (!FACES[name]) name = Object.keys(FACES)[0];
    if (name === faceName) return;
    faceName = name;
    root.classList.remove(...Object.keys(FACES).map((n) => `face-${n}`));
    root.classList.add(`face-${name}`);
    face = FACES[name].create(frameEl);
  }

  // ---------- Public ----------
  // "idle", "listening", "thinking" or "speaking"
  function setState(next) {
    if (!root) return;
    state = next;
    if (next !== "speaking") fake = false;
    root.classList.remove("is-idle", "is-listening", "is-thinking", "is-speaking");
    root.classList.add(`is-${next}`);
  }

  if (!root) {
    const noop = () => {};
    return { connect: (ctx) => ctx.destination, setState: noop, setFace: noop, fakeTalk: noop, wordBoundary: noop, level: 0 };
  }

  if (FACES[faceFromAddress]) setFace(faceFromAddress);
  if (heldPose || /[?&]face-debug\b/.test(location.search)) {
    document.body.dataset.stage = "talk";   // checking mode: skip the Start button
  }
  requestAnimationFrame(frame);
  scheduleBlink();

  return {
    connect,
    setState,
    setFace,
    // Browser backup voice: true while it talks (lips follow a pattern, not the sound).
    fakeTalk(on) { fake = on; if (on) setState("speaking"); },
    wordBoundary,
    get state() { return state; },
    get level() { return level; },          // how loud the voice is now, 0 to 1 (voice-line.js)
    get mouth() { return { ...mouth }; },   // current mouth shape (for checking)
    get face() { return faceName; },        // "photo" or "drawing"
  };
})();
