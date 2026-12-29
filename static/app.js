// Student page: listen to a question, send it to the server, speak the answer loudly.
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    face: $("avatar"), startBtn: $("start-btn"),
    mic: $("mic-btn"), status: $("status"),
    question: $("question"), questionText: $("question-text"),
    answer: $("answer-text"), source: $("source"),
    replay: $("replay-btn"), stop: $("stop-btn"),
    tryList: $("try"), form: $("ask-form"), input: $("ask-input"),
    player: $("player"),
  };

  const AGENT = document.body.dataset.agent;   // whose page this is, for example "einstein"
  const WORDS = JSON.parse($("words").textContent);   // this page's language, from app/texts.py
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const hasKeyboard = window.matchMedia("(hover: hover)").matches;
  const IDLE_TEXT = !Recognition ? WORDS.no_speech_support
    : hasKeyboard ? WORDS.idle_keyboard
    : WORDS.idle_touch;
  const SOURCES = { faq: WORDS.from_faq, gemini: WORDS.from_gemini };

  let info = null;          // from /api/info
  let history = [];         // last few question/answer pairs, sent for follow-ups
  let lastSpoken = null;    // { text, url?, streamUrl?, buffer? } for Replay
  let busy = false;
  let audioCtx = null;      // Web Audio: plays all speech through the lip-sync analyser
  let speechOut = null;     // where speech sounds are connected (the analyser)
  let playerSynced = false; // true once the <audio> element is routed through the analyser
  let playback = { sources: [], muted: false, resolve: null };
  let speakToken = 0;       // increases with every new thing spoken

  // ---------- Status helpers ----------
  const setStatus = (text) => { els.status.textContent = text; };
  const setBusy = (value) => {
    busy = value;
    els.mic.disabled = value || !Recognition;
    els.form.querySelector("button").disabled = value;
    els.tryList.querySelectorAll("button").forEach((b) => { b.disabled = value; });
  };

  // What is happening now: "idle", "listening", "thinking" or "speaking". The face, the
  // painted line, the buttons and the colours all follow from this.
  let wordHeardAt = 0;      // when the last new word was recognised
  function setState(state) {
    Avatar.setState(state);
    document.body.dataset.state = state;
    els.stop.disabled = state !== "speaking";
    els.replay.disabled = !lastSpoken || state === "listening" || state === "thinking";
    if (state === "speaking") {
      VoiceLine.play({ from: els.face, level: () => Avatar.level ** 0.7 });  // his voice
    } else if (state === "listening") {
      // A small ripple shows the microphone is on; it jumps each time a word is heard.
      const level = () => 0.22 + 0.6 * Math.exp((wordHeardAt - performance.now()) / 260);
      VoiceLine.play({ from: els.mic, level, inward: true });
    } else if (state === "thinking") {
      VoiceLine.play({ from: els.face, level: (t) => 0.32 * Math.max(0, Math.sin(t * 5)) ** 3 });
    } else {
      VoiceLine.rest();
    }
  }

  function showQuestion(text) {
    if (text) els.question.hidden = false;                // no empty space before the first question
    els.question.classList.toggle("is-blank", !text);
    els.questionText.textContent = text;
    fitAnswer();
  }

  function showAnswer(text, source, thinking = false) {
    els.answer.textContent = text;
    els.answer.classList.toggle("is-thinking", thinking);
    els.source.textContent = SOURCES[source] || "";
    fitAnswer();
  }

  // On a laptop or projector the page doesn't scroll, so show the answer as large as it
  // can be while still fitting on the wall.
  function fitAnswer() {
    const box = els.answer;
    box.style.fontSize = "";
    if (getComputedStyle(box).overflowY !== "auto") return;   // phone: the page scrolls instead
    let size = parseFloat(getComputedStyle(box).fontSize);
    while (size > 18 && box.scrollHeight > box.clientHeight + 1) {
      size -= 1;
      box.style.fontSize = `${size}px`;
    }
  }
  window.addEventListener("resize", fitAnswer);
  document.fonts?.ready.then(fitAnswer);

  // ---------- Speaking ----------
  // Browsers only allow sound after a click, so this is first called from a click handler.
  function audioContext() {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
      speechOut = Avatar.connect(audioCtx);
      try {
        // Recorded clips play in the <audio> element; route it through the analyser too.
        audioCtx.createMediaElementSource(els.player).connect(speechOut);
        playerSynced = true;
      } catch (err) {
        console.warn("Recorded clips will play without measured lip-sync:", err);
      }
    }
    if (audioCtx.state === "suspended") audioCtx.resume();
    return audioCtx;
  }

  function stopSpeaking() {
    els.player.pause();
    Avatar.fakeTalk(false);
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    playback.muted = true;
    playback.sources.forEach((s) => { try { s.stop(); } catch { /* already stopped */ } });
    playback.sources = [];
    if (playback.resolve) playback.resolve();
  }

  const setStatusIf = (token, text) => { if (token === speakToken) setStatus(text); };

  // 16-bit little-endian PCM bytes -> numbers between -1 and 1
  function pcmToFloat(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const out = new Float32Array(bytes.byteLength >> 1);
    for (let i = 0; i < out.length; i++) out[i] = view.getInt16(i * 2, true) / 32768;
    return out;
  }

  // Play Gemini's voice while it is still being generated. Each chunk is scheduled
  // right after the previous one. Resolves with the whole clip, kept for Replay.
  async function playStream(url, token, started) {
    const ctx = audioContext();
    if (!ctx) throw new Error("Web Audio is not supported");
    const res = await fetch(url);
    if (!res.ok || !res.body) throw new Error(`Voice stream failed (${res.status})`);
    const rate = Number(res.headers.get("X-Sample-Rate")) || 24000;
    const reader = res.body.getReader();
    const pb = (playback = { sources: [], muted: false, resolve: null });
    const pieces = [];
    let carry = null;   // an odd leftover byte, joined to the next chunk
    let playHead = 0;   // when the next chunk should start
    let total = 0;

    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      let bytes = value;
      if (carry) {
        const joined = new Uint8Array(carry.length + bytes.length);
        joined.set(carry);
        joined.set(bytes, carry.length);
        bytes = joined;
        carry = null;
      }
      if (bytes.length % 2) {
        carry = bytes.slice(-1);
        bytes = bytes.subarray(0, bytes.length - 1);
      }
      if (!bytes.length) continue;

      const samples = pcmToFloat(bytes);
      pieces.push(samples);
      total += samples.length;
      if (pb.muted) continue; // stopped: keep downloading for Replay, but stay silent

      if (playHead === 0) started();
      const buf = ctx.createBuffer(1, samples.length, rate);
      buf.copyToChannel(samples, 0);
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(speechOut);
      playHead = Math.max(playHead, ctx.currentTime + 0.12);
      src.start(playHead);
      playHead += buf.duration;
      pb.sources.push(src);
    }
    if (!total) throw new Error("No audio received");

    const full = ctx.createBuffer(1, total, rate);
    let offset = 0;
    for (const p of pieces) { full.copyToChannel(p, 0, offset); offset += p.length; }

    if (!pb.muted) {
      await new Promise((resolve) => {
        pb.resolve = resolve;
        setTimeout(resolve, Math.max(0, (playHead - ctx.currentTime) * 1000) + 50);
      });
    }
    return full;
  }

  function playBuffer(buffer, started) {
    const ctx = audioContext();
    return new Promise((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.connect(speechOut);
      src.onended = resolve;
      playback = { sources: [src], muted: false, resolve };
      src.start();
      started();
    });
  }

  function pickBrowserVoice() {
    const voices = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
    const speaks = (lang) => voices.find((v) => v.lang && v.lang.replace("_", "-").startsWith(lang));
    const language = WORDS.speech.split("-")[0];
    return speaks(WORDS.speech) || (language === "en" && speaks("en-GB")) || speaks(language) || null;
  }

  // Backup voice built into the browser: used when no recorded/AI audio is available.
  // Its sound can't be measured, so the lips follow a speech-like pattern instead.
  function speakWithBrowser(text, started = () => {}) {
    return new Promise((resolve) => {
      if (!("speechSynthesis" in window)) return resolve();
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      const voice = pickBrowserVoice();
      if (!voice && !WORDS.speech.startsWith("en")) {
        // An English voice can't read Kannada letters, so ask the student to read instead.
        started();
        setStatus(WORDS.no_voice);
        playback = { sources: [], muted: false, resolve };   // Stop ends it
        setTimeout(resolve, 6000);
        return;
      }
      if (voice) u.voice = voice;
      u.lang = voice ? voice.lang : WORDS.speech;
      u.rate = 0.9;     // a little slower than normal, easier to follow
      u.volume = 1;     // maximum
      u.onstart = () => { started(); Avatar.fakeTalk(true); };
      u.onboundary = () => Avatar.wordBoundary();
      const done = () => { Avatar.fakeTalk(false); resolve(); };
      u.onend = done;
      u.onerror = done;
      window.speechSynthesis.speak(u);
    });
  }

  function playUrl(url, started) {
    return new Promise((resolve, reject) => {
      const p = els.player;
      p.onplaying = () => { started(); if (!playerSynced) Avatar.fakeTalk(true); };
      p.onended = () => { Avatar.fakeTalk(false); resolve(); };
      p.onerror = () => reject(new Error("audio failed"));
      p.src = url;
      p.volume = 1;
      p.play().catch(reject);
    });
  }

  // item: { text, url?: recorded clip, streamUrl?: live Gemini voice, buffer?: kept clip }
  async function speak(item) {
    stopSpeaking();
    const token = ++speakToken;
    lastSpoken = item;
    setStatus(item.streamUrl ? WORDS.voice_loading : WORDS.speaking);
    // Called when the sound really starts: the character starts talking.
    const started = () => {
      if (token !== speakToken) return;
      setStatus(WORDS.speaking);
      setState("speaking");
    };
    try {
      if (item.buffer) await playBuffer(item.buffer, started);
      else if (item.url) await playUrl(item.url, started);
      else if (item.streamUrl) {
        const url = item.streamUrl;
        item.streamUrl = null; // each voice stream link works only once
        item.buffer = await playStream(url, token, started);
      } else await speakWithBrowser(item.text, started);
    } catch (err) {
      if (token === speakToken) {   // otherwise it was only cut off by something newer
        console.warn("Using the browser voice instead:", err);
        await speakWithBrowser(item.text, started); // never stay silent
      }
    }
    // Finished (or stopped): the mouth closes and he waits for the next question.
    if (token === speakToken) {
      setState("idle");
      if (!busy) setStatus(IDLE_TEXT);
    }
  }

  // ---------- Asking ----------
  async function ask(question) {
    question = (question || "").trim();
    if (!question || busy) return;
    audioContext();
    stopSpeaking();
    speakToken++; // an answer that was cut off must not overwrite "Thinking…"
    setBusy(true);
    showQuestion(question);
    showAnswer(WORDS.thinking_answer, "", true);
    setStatus(WORDS.thinking);
    setState("thinking");

    let data;
    try {
      const res = await fetch(`/api/${AGENT}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
      if (!res.ok) throw new Error(`Server replied ${res.status}`);
      data = await res.json();
    } catch (err) {
      console.error(err);
      data = {
        source: "error",
        answer: WORDS.answer_failed,
      };
    }

    showAnswer(data.answer, data.source);
    if (data.source !== "error") {
      history = [...history, { question, answer: data.answer }].slice(-3);
    }
    setBusy(false);
    await speak({ text: data.answer, url: data.audio_url || null, streamUrl: data.speech_url || null });
  }

  // ---------- Listening (Chrome / Edge speech recognition) ----------
  // By default Chrome stops listening at the first short pause. We keep it listening
  // ("continuous") and decide ourselves when the student has finished:
  //   - tapping the mic again, or letting go of the Space bar, finishes at once
  //   - otherwise, a pause of SILENCE_AFTER_SPEECH_MS after speaking finishes the question
  const SILENCE_AFTER_SPEECH_MS = 2500; // quiet this long after speaking = question finished
  const WAIT_FOR_SPEECH_MS = 10000;     // give up if nothing at all is said for this long
  const MAX_RESTARTS = 5;               // Chrome sometimes ends a session by itself; restart it

  let rec = null;
  let listening = false;   // true while the student wants us to listen
  let holding = false;     // Space bar held down: only its release finishes
  let heard = "";          // the parts of the question already recognised for sure
  let interim = "";        // the part still being recognised
  let failed = false;
  let restarts = 0;
  let silenceTimer = null;

  const joinWords = (...parts) => parts.map((p) => p.trim()).filter(Boolean).join(" ");

  function setMicUI(on) {
    els.mic.setAttribute("aria-pressed", String(on));
    els.mic.setAttribute("aria-label", on ? WORDS.mic_finish : WORDS.mic_start);
  }

  function armSilenceTimer() {
    clearTimeout(silenceTimer);
    if (!listening || holding) return;
    const spoken = joinWords(heard, interim);
    silenceTimer = setTimeout(finishListening, spoken ? SILENCE_AFTER_SPEECH_MS : WAIT_FOR_SPEECH_MS);
  }

  function newRecognizer() {
    const r = new Recognition();
    r.lang = WORDS.speech;
    r.continuous = true;      // don't stop at the first pause
    r.interimResults = true;  // show words while the student is still speaking
    r.maxAlternatives = 1;

    r.onresult = (e) => {
      interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const text = e.results[i][0].transcript;
        if (e.results[i].isFinal) heard = joinWords(heard, text);
        else interim = joinWords(interim, text);
      }
      showQuestion(joinWords(heard, interim));
      wordHeardAt = performance.now();
      armSilenceTimer(); // every new word restarts the pause countdown
    };

    r.onerror = (e) => {
      // "no-speech" and "aborted" are handled by our own timers and onend.
      if (e.error === "no-speech" || e.error === "aborted") return;
      failed = true;
      listening = false;
      const messages = {
        "not-allowed": WORDS.mic_blocked,
        "service-not-allowed": WORDS.mic_blocked,
        "audio-capture": WORDS.no_mic,
        "network": WORDS.no_internet,
      };
      setStatus(messages[e.error] || WORDS.not_clear);
    };

    r.onend = () => {
      if (rec !== r) return; // an old session
      if (listening && restarts < MAX_RESTARTS) {
        // Chrome ended the session by itself (after a long pause or about a minute).
        // Keep listening and keep the words heard so far.
        heard = joinWords(heard, interim);
        interim = "";
        restarts++;
        try { r.start(); return; } catch (err) { console.warn("Could not restart listening", err); }
      }
      completeListening();
    };
    return r;
  }

  function startListening(hold = false) {
    if (!Recognition || listening || busy) return;
    audioContext();
    stopSpeaking();
    speakToken++; // an answer that was cut off must not overwrite "Listening…"
    heard = ""; interim = ""; failed = false; restarts = 0;
    holding = hold;
    rec = newRecognizer();
    try {
      rec.start();
    } catch (err) {
      console.error(err);
      rec = null;
      return;
    }
    listening = true;
    setMicUI(true);
    setState("listening");
    showQuestion("");
    setStatus(hold ? WORDS.listening_hold : WORDS.listening);
    armSilenceTimer();
  }

  // The student has finished: stop listening. Chrome then sends any last words and calls onend.
  function finishListening() {
    clearTimeout(silenceTimer);
    if (!listening) return;
    listening = false;
    holding = false;
    if (!rec) return completeListening();
    try { rec.stop(); } catch { completeListening(); }
  }

  function completeListening() {
    clearTimeout(silenceTimer);
    listening = false;
    holding = false;
    rec = null;
    setMicUI(false);
    setState("idle");
    const question = joinWords(heard, interim);
    if (question) ask(question);
    else if (!failed) setStatus(WORDS.nothing_heard);
  }

  // ---------- Wiring ----------
  els.mic.addEventListener("click", () => (listening ? finishListening() : startListening(false)));

  // Hold Space to talk (not while typing in the text box).
  const typing = (e) => e.target === els.input;
  document.addEventListener("keydown", (e) => {
    if (e.code !== "Space" || e.repeat || typing(e) || document.body.dataset.stage === "start") return;
    e.preventDefault();
    startListening(true);
  });
  document.addEventListener("keyup", (e) => {
    if (e.code !== "Space" || typing(e)) return;
    e.preventDefault();
    if (holding) finishListening();
  });

  els.form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = els.input.value;
    els.input.value = "";
    ask(q);
  });

  els.replay.addEventListener("click", () => { if (lastSpoken) speak(lastSpoken); });
  els.stop.addEventListener("click", () => {
    stopSpeaking();
    speakToken++;
    setState("idle");
    setStatus(IDLE_TEXT);
  });

  function showSuggestions(questions) {
    els.tryList.replaceChildren(
      ...questions.map((q) => {
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = q;
        b.addEventListener("click", () => ask(q));
        li.append(b);
        return li;
      })
    );
    trimSuggestions();
  }

  // On a laptop or projector, hide the suggestions there is no room for.
  function trimSuggestions() {
    const items = [...els.tryList.children];
    items.forEach((li) => { li.hidden = false; });
    const bottom = els.tryList.getBoundingClientRect().bottom + 2;
    const outside = items.filter((li) => li.getBoundingClientRect().bottom > bottom);
    outside.forEach((li) => { li.hidden = true; });
  }
  window.addEventListener("resize", trimSuggestions);
  document.fonts?.ready.then(trimSuggestions);

  els.startBtn.addEventListener("click", async () => {
    audioContext(); // unlock sound while we still have the click
    const intro = info ? info.intro_text : WORDS.greeting;
    const begin = () => {
      document.body.dataset.stage = "talk";
      showAnswer(intro, "intro");
      trimSuggestions();
      els.mic.focus({ focusVisible: false });
    };
    // The Start button turns into the microphone, where the browser can show that.
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (document.startViewTransition && !calm) {
      const done = () => document.body.classList.remove("is-starting");
      document.body.classList.add("is-starting");
      const move = document.startViewTransition(begin);
      move.ready.catch(() => {});   // skipped, because the portrait is still arriving: that's fine
      move.finished.then(done, done);
    } else begin();
    await speak({ url: info && info.intro_audio_url, text: intro });
  });

  // ---------- Start-up ----------
  els.mic.disabled = !Recognition;
  setMicUI(false);
  if ("speechSynthesis" in window) window.speechSynthesis.getVoices(); // preload voice list

  // Leaving for another person's page: stop talking and listening.
  window.addEventListener("pagehide", () => {
    stopSpeaking();
    speakToken++;
    if (rec) { listening = false; rec.abort(); }
  });

  fetch(`/api/${AGENT}/info`)
    .then((r) => r.json())
    .then((data) => {
      info = data;
      Avatar.setFace(data.face_style);   // "photo" or "drawing"
      showSuggestions(data.suggestions || []);
    })
    .catch((err) => {
      console.error("Could not load this voice agent's details", err);
      Avatar.setFace();
    });
})();
