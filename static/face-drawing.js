// The drawn faces: one illustration per person, in static/faces/. This file loads the
// drawing and moves it. The mouth is redrawn from the lip-sync numbers, blinking
// squashes the eyes, and the head turns a little while he speaks.
//
// avatar.js does the lip-sync and decides how the face should look; this file only draws it.
//
// What a drawing needs, so it can move (see static/faces/einstein.svg):
//   #av-head                 everything that moves with the head; data-pivot="x y" is the neck
//   .av-eye                  each eye (squashed to blink)
//   #av-mouth                data-x, data-y: middle of the mouth; data-width: half its width
//   the av-lip, av-teeth, av-mouth and av-tongue shapes inside it
//   #av-moustache            optional: lifts with the upper lip
window.FaceDrawing = (() => {
  "use strict";

  const clamp = (v, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
  const r1 = (v) => Math.round(v * 10) / 10;

  // ---------- Drawing the mouth ----------
  // open: 0 closed .. 1 wide open   wide: spread lips ("ee")   round: pursed lips ("oo")
  // teeth: lips nearly closed with teeth showing ("s", "f")
  function drawMouth(parts, { x: CX, y: CY, width, smile }, { open, wide, round, teeth }) {
    const hw = width * (1 + 0.22 * wide - 0.3 * round);  // half the mouth width
    const lift = open * 3 + teeth * 1.5 + round * open * 2; // upper lip rises
    const drop = open * 15 + teeth * 3;                    // lower lip drops (jaw)
    const upT = 6.5 + round * 2;                           // upper lip thickness
    const loT = 8.5 + round * 3;                           // lower lip thickness
    const cy = CY + open * 1.5;                            // the whole mouth moves down a little
    const cornerY = cy - smile + open * smile * 0.88;      // corners a little higher: a kind smile
    const L = CX - hw, R = CX + hw;
    const pinch = 0.45 - 0.12 * round;                     // rounder opening for "oo"
    // A cubic curve only reaches 3/4 of the way to its control points, so scale by 4/3.
    const ctrl = (apex) => cornerY + (apex - cornerY) / 0.75;
    const topIn = ctrl(cy - lift);
    const botIn = ctrl(cy + drop);
    const botOut = ctrl(cy + drop + loT);
    const peak = cy - upT - lift;

    const innerTop = `C${r1(CX - hw * pinch)} ${r1(topIn)} ${r1(CX + hw * pinch)} ${r1(topIn)} ${r1(R)} ${r1(cornerY)}`;
    const innerTopBack = `C${r1(CX + hw * pinch)} ${r1(topIn)} ${r1(CX - hw * pinch)} ${r1(topIn)} ${r1(L)} ${r1(cornerY)}`;
    const innerBot = `C${r1(CX + hw * pinch)} ${r1(botIn)} ${r1(CX - hw * pinch)} ${r1(botIn)} ${r1(L)} ${r1(cornerY)}`;
    const innerBotFwd = `C${r1(CX - hw * pinch)} ${r1(botIn)} ${r1(CX + hw * pinch)} ${r1(botIn)} ${r1(R)} ${r1(cornerY)}`;
    const start = `M${r1(L)} ${r1(cornerY)}`;

    const opening = `${start} ${innerTop} ${innerBot} Z`;
    parts.inner.setAttribute("d", opening);
    parts.clip.setAttribute("d", opening);
    parts.line.setAttribute("d", opening);

    // Upper lip: outer edge with a small dip in the middle (Cupid's bow), then back
    // along the opening.
    parts.lipTop.setAttribute("d",
      `${start} C${r1(L + hw * 0.25)} ${r1(cy - upT * 0.7 - lift)} ${r1(CX - hw * 0.35)} ${r1(peak - 1)} ${r1(CX - 5)} ${r1(peak + 1)}` +
      ` Q${CX} ${r1(peak + 3)} ${r1(CX + 5)} ${r1(peak + 1)}` +
      ` C${r1(CX + hw * 0.35)} ${r1(peak - 1)} ${r1(R - hw * 0.25)} ${r1(cy - upT * 0.7 - lift)} ${r1(R)} ${r1(cornerY)}` +
      ` ${innerTopBack} Z`);

    // Lower lip: along the opening, then the fuller outer edge back.
    parts.lipBottom.setAttribute("d",
      `${start} ${innerBotFwd} C${r1(CX + hw * 0.55)} ${r1(botOut)} ${r1(CX - hw * 0.55)} ${r1(botOut)} ${r1(L)} ${r1(cornerY)} Z`);
    const shineY = cy + drop + loT * 0.45;
    parts.shine.setAttribute("d",
      `M${r1(CX - hw * 0.35)} ${r1(shineY)} Q${CX} ${r1(shineY + 3)} ${r1(CX + hw * 0.35)} ${r1(shineY)} Q${CX} ${r1(shineY + 1)} ${r1(CX - hw * 0.35)} ${r1(shineY)} Z`);

    // Teeth and tongue sit inside the opening (clipped to it).
    const teethW = hw * 1.5;
    parts.teethTop.setAttribute("x", r1(CX - teethW / 2));
    parts.teethTop.setAttribute("width", r1(teethW));
    parts.teethTop.setAttribute("y", r1(cy - lift - 3));
    parts.teethTop.setAttribute("height", r1(4 + Math.min(1, open * 2) * 3 + teeth * 2));
    parts.teethBottom.setAttribute("x", r1(CX - teethW * 0.45));
    parts.teethBottom.setAttribute("width", r1(teethW * 0.9));
    parts.teethBottom.setAttribute("y", r1(cy + drop - 2 - teeth * 3));
    parts.teethBottom.setAttribute("opacity", r1(clamp(teeth * 1.4)));
    parts.tongue.setAttribute("cy", r1(cy + drop + 2));
    parts.tongue.setAttribute("rx", r1(hw * 0.55));
    parts.tongue.setAttribute("ry", r1(4 + open * 4));
    parts.tongue.setAttribute("opacity", r1(clamp(open * 1.6 - 0.3)));
  }

  // Put the drawing in the frame and return something that can draw it.
  function create(frame) {
    const avatar = frame.parentElement;
    const file = avatar.dataset.drawing;
    let drawing = null;   // filled in when the file has loaded

    fetch(file)
      .then((res) => {
        if (!res.ok) throw new Error(`${file}: ${res.status}`);
        return res.text();
      })
      .then((svg) => {
        frame.innerHTML = svg;
        drawing = prepare(frame);
      })
      .catch((err) => console.error("Could not load the drawing:", err));

    return { draw(look) { if (drawing) drawing.draw(look); } };
  }

  function prepare(frame) {
    const $ = (id) => frame.querySelector(`#${id}`);
    const parts = {
      head: $("av-head"), moustache: $("av-moustache"),
      inner: $("av-mouth-inner"), clip: $("av-mouth-clip-path"),
      lipTop: $("av-lip-top"), lipBottom: $("av-lip-bottom"), shine: $("av-lip-shine"),
      line: $("av-mouth-line"),
      teethTop: $("av-teeth-top"), teethBottom: $("av-teeth-bottom"), tongue: $("av-tongue"),
    };
    const eyes = frame.querySelectorAll(".av-eye");
    const m = $("av-mouth").dataset;
    const place = { x: Number(m.x), y: Number(m.y), width: Number(m.width), smile: Number(m.smile) };
    const pivot = parts.head.dataset.pivot;
    const drawn = { open: -1, wide: -1, round: -1, teeth: -1 };
    const keys = Object.keys(drawn);

    return {
      draw(look) {
        if (keys.some((k) => Math.abs(look[k] - drawn[k]) > 0.004)) {
          drawMouth(parts, place, look);
          keys.forEach((k) => { drawn[k] = look[k]; });
          if (parts.moustache) {
            const lift = look.open * 2.2 + look.teeth;
            parts.moustache.setAttribute("transform", `translate(0 ${r1(-lift)})`);
          }
        }
        const squash = look.blink > 0.01 ? `scaleY(${(1 - 0.92 * look.blink).toFixed(3)})` : "";
        eyes.forEach((e) => { e.style.transform = squash; });
        parts.head.setAttribute("transform",
          `rotate(${(look.angle * 1.6).toFixed(2)} ${pivot}) translate(0 ${(look.dy * 1.2).toFixed(2)})`);
      },
    };
  }

  return { create };
})();
