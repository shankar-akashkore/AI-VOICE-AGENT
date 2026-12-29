// Home page: point at a portrait and the line under it starts to move, as if that person
// were about to speak.
(() => {
  "use strict";

  // Soft, uneven syllables, a little like a voice in the next room.
  const murmur = (t) => 0.42 * (0.55 + 0.45 * Math.sin(t * 9.1)) * (0.7 + 0.3 * Math.sin(t * 2.3));

  for (const person of document.querySelectorAll("a.person")) {
    const start = () => VoiceLine.play({ from: person, level: murmur });
    person.addEventListener("pointerenter", start);
    person.addEventListener("focus", start);
    person.addEventListener("pointerleave", VoiceLine.rest);
    person.addEventListener("blur", VoiceLine.rest);
  }
})();
