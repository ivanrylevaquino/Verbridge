/*
 * Read text aloud with the browser's built-in speech voices (Web Speech API).
 * Free and offline-capable; which voices exist depends on the browser and system.
 * Chrome and Edge include good voices for most languages; Firefox on Linux uses
 * the system's speech engine, which may sound robotic or lack some languages.
 */
window.VerbridgeSpeech = (function () {
  const synth = window.speechSynthesis;
  let current = null;   // the button that is currently speaking

  function pickVoice(lang) {
    const voices = synth.getVoices();
    const base = lang.split("-")[0].toLowerCase();
    const exact = voices.filter(function (v) { return v.lang.toLowerCase() === lang.toLowerCase(); });
    const family = voices.filter(function (v) { return v.lang.toLowerCase().split(/[-_]/)[0] === base; });
    const pool = exact.length ? exact : family;
    // Prefer higher-quality voices when several exist.
    const better = pool.filter(function (v) { return /Google|Natural|Neural|Premium|Enhanced/i.test(v.name); });
    return (better[0] || pool[0]) || null;
  }

  function reset(button) {
    if (button) { button.dataset.speaking = "0"; button.textContent = button.dataset.label || "🔊 Listen"; }
  }

  function toggle(text, lang, button, onMessage) {
    onMessage = onMessage || function () {};
    if (!synth) { onMessage("This browser cannot read text aloud."); return; }
    if (!button.dataset.label) button.dataset.label = button.textContent;
    const wasThis = current === button;
    synth.cancel();
    reset(current);
    current = null;
    if (wasThis) return;                       // second click stops
    if (!text || !text.trim()) { onMessage("Nothing to read yet."); return; }

    const speak = function () {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = lang;
      const voice = pickVoice(lang);
      if (voice) utterance.voice = voice;
      else if (synth.getVoices().length) onMessage("No " + lang + " voice installed; using the default voice.");
      utterance.rate = 0.95;
      utterance.onend = utterance.onerror = function () { if (current === button) { reset(button); current = null; } };
      current = button;
      button.dataset.speaking = "1";
      button.textContent = "⏹ Stop";
      synth.speak(utterance);
    };
    // Voices load asynchronously the first time.
    let started = false;
    const go = function () { if (!started) { started = true; speak(); } };
    if (synth.getVoices().length) go();
    else { synth.onvoiceschanged = function () { synth.onvoiceschanged = null; go(); }; setTimeout(go, 600); }
  }

  return { toggle: toggle };
})();
