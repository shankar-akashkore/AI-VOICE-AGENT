// The painted line between the pale upper wall and the dark lower wall.
//
// It lies still while nobody talks. When he speaks, ripples run along it from under his
// portrait, as if he were shaking a rope: the height of each ripple is the loudness of the
// voice at that moment (measured in avatar.js). While the microphone is listening the
// ripples run the other way, in towards the microphone.
//
//   VoiceLine.play({ from, level, inward })   start moving
//       from    the element the ripples start under (or run towards)
//       level   a function giving the loudness now, 0 to 1; it gets the time in seconds
//       inward  true: the ripples run towards `from` instead of away from it
//   VoiceLine.rest()                          let the line settle
window.VoiceLine = (() => {
  "use strict";

  const SPEED = 540;     // how fast a ripple travels, in pixels per second
  const RATE = 5.4;      // ripples per second
  const REACH = 900;     // a ripple is about a third of its height after this many pixels
  const ENTRY = 620;     // listening: how far from the microphone the ripples start
  const STEP = 1 / 120;  // the voice is remembered in steps this long (seconds)
  const SOFTEN = 1 - Math.exp(-STEP / 0.045);  // sudden jumps in loudness become slopes
  const MEMORY = 5;      // and for this long: enough to cross a very wide screen
  const GAP = 6;         // pixels between two points of the drawn line

  const paint = document.querySelector(".paint");
  if (!paint) return { play() {}, rest() {} };

  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  const fill = document.createElementNS(NS, "path");
  const stripe = document.createElementNS(NS, "path");
  svg.setAttribute("class", "voice-line");
  fill.setAttribute("class", "voice-line-paint");
  stripe.setAttribute("class", "voice-line-stripe");
  svg.append(fill, stripe);
  paint.append(svg);
  paint.classList.add("has-line");

  // What the source did over the last few seconds. Every point of the line repeats it a
  // little later: the further from the source, the later.
  const signal = new Float32Array(Math.round(MEMORY / STEP));
  let head = 0;          // where the next value goes
  let phase = 0;
  let strength = 0;      // the loudness, smoothed
  let quietFor = MEMORY; // seconds since the source last moved

  const still = { from: null, inward: false, level: () => 0 };
  let now = still;       // what the line is doing
  let next = null;       // what it should do after fading out
  let fade = 1;
  let raf = 0;
  let last = 0;
  let owed = 0;          // time not yet written to `signal`
  let width = 0, height = 0, centre = 0;

  function remember(level) {
    phase += 2 * Math.PI * RATE * STEP;
    strength += (level - strength) * SOFTEN;
    signal[head] = strength * Math.sin(phase);
    head = (head + 1) % signal.length;
    quietFor = strength > 0.01 ? 0 : quietFor + STEP;
  }
  function recall(ago) {
    const steps = ago / STEP;
    if (steps < 0 || steps >= signal.length - 2) return 0;
    const whole = Math.floor(steps);
    const a = signal[(head - 1 - whole + 2 * signal.length) % signal.length];
    const b = signal[(head - 2 - whole + 2 * signal.length) % signal.length];
    return a + (b - a) * (steps - whole);
  }

  function measure() {
    const box = svg.getBoundingClientRect();
    width = Math.ceil(box.width);
    height = box.height;
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    if (now.from) {
      const r = now.from.getBoundingClientRect();
      centre = r.left + r.width / 2 - box.left;
    }
  }

  function draw() {
    const middle = height / 2;
    const tallest = middle - 8;                 // keep the crests inside the picture
    let d = "";
    let px = 0, py = 0;                         // the point before this one
    for (let x = -GAP; x <= width + GAP; x += GAP) {
      // A steady hand is never perfectly straight: this is the painter's wobble.
      let y = middle + 0.7 * Math.sin(x / 97) + 0.5 * Math.sin(x / 41 + 1);
      if (now.from) {
        const far = Math.sqrt((x - centre) ** 2 + 900) - 30;   // rounded off at the source
        let move;
        if (now.inward) {
          const entering = Math.min(1, Math.max(0, (ENTRY - far) / 220));
          move = recall((ENTRY - far) / SPEED) * entering;
        } else {
          move = recall(far / SPEED) * Math.exp(-far / REACH);
        }
        y -= tallest * fade * move;
      }
      // Curve through the points instead of joining them with straight pieces.
      d += d ? `Q${px} ${py.toFixed(1)} ${(px + x) / 2} ${((py + y) / 2).toFixed(1)}` : `M${x} ${y.toFixed(1)}`;
      px = x;
      py = y;
    }
    d += `L${px} ${py.toFixed(1)}`;
    stripe.setAttribute("d", d);
    fill.setAttribute("d", `${d}L${width + GAP} ${height}L${-GAP} ${height}Z`);
  }

  function frame(time) {
    const dt = Math.min(0.1, (time - last) / 1000);
    last = time;
    if (next) {
      // Let the old ripples sink before the new ones start somewhere else.
      fade -= dt / 0.14;
      if (fade <= 0) {
        now = next;
        next = null;
        fade = 1;
        signal.fill(0);
        strength = 0;
        measure();
      }
    }
    const level = Math.min(1, Math.max(0, now.level(time / 1000) || 0));
    for (owed += dt; owed >= STEP; owed -= STEP) remember(level);
    draw();
    // Once the last ripple has left the screen the line is still: stop working.
    if (!next && now.level === still.level && quietFor >= MEMORY) { raf = 0; return; }
    raf = requestAnimationFrame(frame);
  }

  function wake() {
    if (raf) return;
    last = performance.now();
    raf = requestAnimationFrame(frame);
  }

  function play({ from, level, inward = false }) {
    svg.classList.add("is-active");
    if (calm.matches) return;                   // no movement: the line only gets thicker
    const wanted = { from, level, inward };
    const samePlace = now.from === from && now.inward === inward;
    if (samePlace && !next) now = wanted;
    else if (quietFor >= MEMORY && !next) { now = wanted; measure(); }
    else next = wanted;
    wake();
  }

  // The voice has stopped: the ripples already on their way still run to the end.
  function rest() {
    svg.classList.remove("is-active");
    if (next) next = { ...next, level: still.level };
    else now = { ...now, level: still.level };
  }

  const redraw = () => { measure(); draw(); };
  window.addEventListener("resize", redraw);
  document.fonts?.ready.then(redraw);           // the layout can move when the font arrives
  redraw();

  return { play, rest };
})();
