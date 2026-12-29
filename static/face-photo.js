// The real-photo face: Swami Vivekananda's photograph from Chicago, September 1893,
// made to talk by a small WebGL program that redraws the photo every frame. It moves
// the jaw and lower lip down and the upper lip up, paints the inside of the mouth (with
// a hint of teeth, lit like the photo) in the gap between the lips, closes the eyelids
// to blink and moves the head very slightly.
//
// avatar.js does the lip-sync and decides how the face should look; this file only draws it.
window.FacePhoto = (() => {
  "use strict";

  // ---------- Where things are on the photo ----------
  // Pixel positions on static/img/vivekananda-1893.jpg (480 x 600; x to the right, y down).
  // If you use a different photo, change these. Open the page with ?face-debug at the
  // end of the address to see them drawn on top of the photo.
  const FACE = {
    image: "img/vivekananda-1893.jpg",
    width: 480,
    height: 600,
    mouth: {
      left: [187, 416],      // left corner of the mouth
      middle: [230, 413.5],  // middle of the line between the lips
      right: [274, 419.5],   // right corner
      upperLipTop: 400,      // top edge of the upper lip
    },
    chinY: 470,              // bottom of the chin
    jaw: { centerX: 245, halfWidth: 110 },
    // x, half width, upper eyelid y, lower eyelid y, y just below the eyebrow
    eyes: [
      { x: 187, halfWidth: 19, upperLid: 314, lowerLid: 332, brow: 303 },
      { x: 278, halfWidth: 27, upperLid: 312, lowerLid: 334, brow: 299 },
    ],
    pivot: [245, 530],       // the neck: head movement turns around this point
  };

  // How far things move when the mouth is fully open (photo pixels).
  const MOVE = { lowerLip: 5, jaw: 7, upperLip: 2.5, spreadWide: 0.06, spreadRound: 0.1, narrowRound: 0.25 };

  // ---------- WebGL renderer ----------
  const VERTEX = `
    attribute vec2 aPos;
    uniform vec2 uImage;
    varying vec2 vPix;
    void main() {
      vPix = vec2(aPos.x * 0.5 + 0.5, 0.5 - aPos.y * 0.5) * uImage;  // output pixel, y down
      gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

  const FRAGMENT = `
    precision highp float;
    varying vec2 vPix;
    uniform sampler2D uTex;
    uniform vec2 uImage;
    uniform vec2 uL, uM, uR;          // mouth corners and middle of the lip line
    uniform float uUpperLen;          // how far above the lip line the upper lip moves
    uniform float uChinT;             // distance from the lip line to the chin
    uniform vec2 uJaw;                // jaw centre x, half width
    uniform float uDropLip, uDropJaw, uLift, uSpread, uNarrow, uTeeth;
    uniform vec4 uEye0, uEye1;        // x, half width, upper lid y, lower lid y
    uniform vec2 uBrows;              // y below each eyebrow
    uniform float uBlink;
    uniform mat3 uHead;               // output pixel -> photo pixel (head movement)
    uniform float uSepia;

    float lipY(float x) {
      x = clamp(x, uL.x, uR.x);
      float a = (x - uM.x) * (x - uR.x) / ((uL.x - uM.x) * (uL.x - uR.x));
      float b = (x - uL.x) * (x - uR.x) / ((uM.x - uL.x) * (uM.x - uR.x));
      float c = (x - uL.x) * (x - uM.x) / ((uR.x - uL.x) * (uR.x - uM.x));
      return uL.y * a + uM.y * b + uR.y * c;
    }
    float mouthU(float x) {           // -1 at the left corner, 0 middle, 1 right corner
      return (x - (uL.x + uR.x) * 0.5) / ((uR.x - uL.x) * 0.5 * (1.0 - uNarrow));
    }
    float mouthMask(float x) {        // 1 in the middle of the mouth, 0 near the corners
      float u = mouthU(x) / 0.85;     // real lips stay closed close to the corners
      return pow(clamp(1.0 - u * u, 0.0, 1.0), 0.8);
    }
    float jawMask(float x) {
      return 1.0 - smoothstep(0.55, 1.0, abs(x - uJaw.x) / uJaw.y);
    }
    // How far a photo point below the lip line moves down.
    float dropAt(vec2 s) {
      float t = max(s.y - lipY(s.x), 0.0) / uChinT;
      float m = mouthMask(s.x);
      float lip = uDropLip * m * (1.0 - smoothstep(0.0, 0.55, t));
      float jaw = uDropJaw * jawMask(s.x) * mix(smoothstep(0.0, 0.9, t), 1.0, m)
                * (1.0 - smoothstep(1.0, 1.7, t));
      return lip + jaw;
    }
    // How far a photo point above the lip line moves up.
    float liftAt(vec2 s) {
      float d = max(lipY(s.x) - s.y, 0.0) / uUpperLen;
      return uLift * mouthMask(s.x) * (1.0 - smoothstep(0.0, 1.0, d));
    }
    // Sideways movement of the lips: wider for "ee", narrower for "oo".
    float spreadAt(vec2 s) {
      float cx = (uL.x + uR.x) * 0.5;
      float hw = (uR.x - uL.x) * 0.5;
      float v = 1.0 - smoothstep(0.0, 1.0, abs(s.y - lipY(s.x)) / 24.0);
      float h = 1.0 - smoothstep(1.0, 1.9, abs(s.x - cx) / hw);
      return (s.x - cx) * uSpread * v * h;
    }
    // Blink: the upper eyelid slides down over the eye along an almond-shaped edge.
    // Above the moving lid edge, the skin between eyebrow and lid is stretched down;
    // below it, the eye stays where it is.
    vec2 blinkMap(vec2 s, vec4 e, float brow) {
      float k = (s.x - e.x) / e.y;
      float w = 1.0 - k * k;
      if (uBlink <= 0.0 || w <= 0.0 || s.y < brow) return s;
      float r = sqrt(w);
      float mid = (e.z + e.w) * 0.5;
      float upper = mid - (mid - e.z) * r;        // upper lid edge
      float lower = mid + (e.w - mid) * r;        // lower lid edge
      float lid = upper + uBlink * (lower - upper);
      if (s.y >= lid) return s;
      s.y = brow + (s.y - brow) * (upper - brow) / max(lid - brow, 0.001);
      return s;
    }
    float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
    float photo(vec2 s) { return luma(texture2D(uTex, s / uImage).rgb); }
    float grain(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453) - 0.5; }

    void main() {
      vec2 p = (uHead * vec3(vPix, 1.0)).xy;   // undo the head movement

      // Sideways lip movement (two steps of an inverse lookup).
      float sx = p.x - spreadAt(p);
      sx = p.x - spreadAt(vec2(sx, p.y));
      vec2 q = vec2(sx, p.y);

      float line = lipY(q.x);
      float top = line - liftAt(vec2(q.x, line - 0.001));
      float bottom = line + dropAt(vec2(q.x, line + 0.001));

      // Photo colour: above the gap the upper lip moved up, below it the jaw moved down.
      vec2 s = q;
      if (q.y < (top + bottom) * 0.5) {
        for (int i = 0; i < 4; i++) s.y = q.y + liftAt(s);
        s.y = min(s.y, line);
      } else {
        s.y = q.y - dropAt(q);
        for (int i = 0; i < 4; i++) s.y = q.y - dropAt(vec2(q.x, max(s.y, line)));
        s.y = max(s.y, line);
      }
      s = blinkMap(s, uEye0, uBrows.x);
      s = blinkMap(s, uEye1, uBrows.y);
      float lum = photo(s);

      // Inside of the mouth, in the gap between the lips: dark, lit like the face around
      // it, with the upper teeth (and the lower ones for "s" sounds) catching some light.
      float gap = bottom - top;
      if (gap > 0.05) {
        float y = q.y - top;
        float inside = smoothstep(-0.9, 0.9, y) * (1.0 - smoothstep(gap - 0.9, gap + 0.9, y));
        if (inside > 0.0) {
          float f = clamp(y / max(gap, 0.001), 0.0, 1.0);
          float u = mouthU(q.x);
          float light = photo(vec2(q.x, line - 16.0));   // how brightly this side of the face is lit
          float teethH = min(gap * (0.42 + 0.3 * uTeeth), 5.5 + 2.0 * uTeeth);
          float upper = 1.0 - smoothstep(teethH - 1.2, teethH + 0.8, y);
          float lowerH = uTeeth * (2.5 + 2.0 * uTeeth);
          float lower = uTeeth * smoothstep(gap - lowerH - 0.8, gap - lowerH + 0.8, y);
          float side = 1.0 - smoothstep(0.3, 0.9, abs(u));          // teeth fade into shadow at the sides
          float teeth = max(upper, lower) * side * smoothstep(2.0, 6.0, gap);
          // Faint gaps between teeth: front teeth wider, mostly visible near their edge.
          float seam = abs(fract((q.x - uM.x) / (7.0 - 2.0 * abs(u)) + 0.5) - 0.5);
          float seamShow = 0.09 * smoothstep(0.35 * teethH, teethH, y) * upper;
          float teethLum = (0.28 + 0.42 * light) * (1.0 - seamShow * smoothstep(0.38, 0.5, seam))
                         * mix(0.7, 1.0, smoothstep(0.0, 2.0, y));   // shadow under the upper lip
          float cavity = (0.07 + 0.08 * light) * (0.75 + 0.25 * smoothstep(0.0, 0.35, f) * smoothstep(1.0, 0.6, f))
                       + 0.05 * light * smoothstep(0.55, 1.0, f) * (1.0 - teeth);  // tongue
          float mouthLum = mix(cavity, teethLum, teeth) + 0.03 * grain(vPix);
          lum = mix(lum, mouthLum, inside);
        }
      }

      vec3 tone = mix(vec3(1.0), vec3(1.07, 0.99, 0.86), uSepia);   // warm old-photo tone
      gl_FragColor = vec4(clamp(lum * tone, 0.0, 1.0), 1.0);
    }`;

  function createRenderer(canvas) {
    const gl = canvas.getContext("webgl", { antialias: false, premultipliedAlpha: false });
    if (!gl) return null;

    const compile = (type, src) => {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
      return sh;
    };
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);

    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const aPos = gl.getAttribLocation(prog, "aPos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    const U = {};
    for (const name of ["uTex", "uImage", "uL", "uM", "uR", "uUpperLen", "uChinT", "uJaw", "uDropLip",
      "uDropJaw", "uLift", "uSpread", "uNarrow", "uTeeth", "uEye0", "uEye1", "uBrows", "uBlink", "uHead", "uSepia"]) {
      U[name] = gl.getUniformLocation(prog, name);
    }

    // Fixed values: where things are on the photo.
    const m = FACE.mouth;
    gl.uniform2f(U.uImage, FACE.width, FACE.height);
    gl.uniform2f(U.uL, ...m.left);
    gl.uniform2f(U.uM, ...m.middle);
    gl.uniform2f(U.uR, ...m.right);
    gl.uniform1f(U.uUpperLen, m.middle[1] - m.upperLipTop + 8);
    gl.uniform1f(U.uChinT, FACE.chinY - m.middle[1]);
    gl.uniform2f(U.uJaw, FACE.jaw.centerX, FACE.jaw.halfWidth);
    const [e0, e1] = FACE.eyes;
    gl.uniform4f(U.uEye0, e0.x, e0.halfWidth, e0.upperLid, e0.lowerLid);
    gl.uniform4f(U.uEye1, e1.x, e1.halfWidth, e1.upperLid, e1.lowerLid);
    gl.uniform2f(U.uBrows, e0.brow, e1.brow);
    gl.uniform1f(U.uSepia, 0.55);
    gl.uniform1i(U.uTex, 0);

    let ready = false;
    const tex = gl.createTexture();
    const img = new Image();
    img.onload = () => {
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
      ready = true;
    };
    img.onerror = () => console.warn("Could not load the portrait photo");
    img.src = FACE.image;

    // Head movement as a matrix that maps each screen pixel back to the photo.
    function headMatrix(angleDeg, scale, dx, dy) {
      const zoom = 1.035 * scale;               // a little zoom hides the photo's edges
      const a = (-angleDeg * Math.PI) / 180;
      const c = Math.cos(a) / zoom;
      const s = Math.sin(a) / zoom;
      const [px, py] = FACE.pivot;
      // photo = pivot + R(-angle)/zoom * (screen - pivot - (dx, dy))
      const tx = px - c * (px + dx) + s * (py + dy);
      const ty = py - s * (px + dx) - c * (py + dy);
      return new Float32Array([c, s, 0, -s, c, 0, tx, ty, 1]); // column-major
    }

    function resize() {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(1, Math.round(rect.width * dpr));
      const h = Math.max(1, Math.round(rect.height * dpr));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
        gl.viewport(0, 0, w, h);
      }
    }

    function draw(look) {
      if (!ready) return;
      resize();
      gl.uniform1f(U.uDropLip, MOVE.lowerLip * look.open + 1.5 * look.teeth);
      gl.uniform1f(U.uDropJaw, MOVE.jaw * look.open + 1.0 * look.teeth);
      gl.uniform1f(U.uLift, MOVE.upperLip * look.open + 1.0 * look.teeth);
      gl.uniform1f(U.uSpread, MOVE.spreadWide * look.wide - MOVE.spreadRound * look.round);
      gl.uniform1f(U.uNarrow, MOVE.narrowRound * look.round);
      gl.uniform1f(U.uTeeth, look.teeth);
      gl.uniform1f(U.uBlink, look.blink);
      gl.uniformMatrix3fv(U.uHead, false, headMatrix(look.angle, look.scale, look.dx, look.dy));
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
    return { draw };
  }

  // ---------- Optional: show the face points (add ?face-debug to the address) ----------
  function drawDebugPoints(canvas) {
    const overlay = document.createElement("canvas");
    overlay.className = "avatar-debug";
    canvas.parentElement.appendChild(overlay);
    const fit = () => {
      const r = canvas.getBoundingClientRect();
      overlay.width = r.width; overlay.height = r.height;
      const g = overlay.getContext("2d");
      const k = r.width / FACE.width;
      const [px, py] = FACE.pivot;                 // same zoom as the renderer
      const P = (x, y) => [(px + (x - px) * 1.035) * k, (py + (y - py) * 1.035) * k];
      g.clearRect(0, 0, r.width, r.height);
      g.lineWidth = 1.5;
      g.strokeStyle = "red";
      const m = FACE.mouth;
      for (const pt of [m.left, m.middle, m.right]) { const [x, y] = P(...pt); g.beginPath(); g.arc(x, y, 3, 0, 7); g.stroke(); }
      g.strokeStyle = "lime";
      g.beginPath(); g.moveTo(...P(m.left[0], m.upperLipTop)); g.lineTo(...P(m.right[0], m.upperLipTop)); g.stroke();
      g.strokeStyle = "orange";
      g.beginPath(); g.moveTo(...P(FACE.jaw.centerX - FACE.jaw.halfWidth, FACE.chinY)); g.lineTo(...P(FACE.jaw.centerX + FACE.jaw.halfWidth, FACE.chinY)); g.stroke();
      g.strokeStyle = "deepskyblue";
      for (const e of FACE.eyes) {
        const [x0, y0] = P(e.x - e.halfWidth, e.upperLid);
        const [x1, y1] = P(e.x + e.halfWidth, e.lowerLid);
        g.strokeRect(x0, y0, x1 - x0, y1 - y0);
      }
    };
    fit();
    window.addEventListener("resize", fit);
  }

  // Put the photo in the frame and return something that can draw it.
  function create(frame) {
    frame.innerHTML =
      `<img class="avatar-still" src="${FACE.image}" alt="">` +
      `<canvas class="avatar-canvas" role="img" ` +
      `aria-label="Photograph of Swami Vivekananda from 1893. His lips move when he speaks."></canvas>`;
    const canvas = frame.querySelector("canvas");
    let renderer = null;
    try {
      renderer = createRenderer(canvas);
    } catch (err) {
      console.warn("The moving photo is not available; showing the still photo.", err);
    }
    if (!renderer) return { draw() {} };   // the still photo underneath stays visible
    if (/[?&]face-debug\b/.test(location.search)) drawDebugPoints(canvas);
    return renderer;
  }

  return { create };
})();
