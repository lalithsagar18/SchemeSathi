/* The browser's own speech features: listening (Chrome and Edge) and reading aloud. */
(function () {
  'use strict';
  const SS = (window.SS = window.SS || {});
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  if (synth) synth.getVoices(); // some browsers load the voice list only after the first call

  // Starts listening for one sentence. onStart fires once the microphone is open,
  // onText gets the words as they arrive and onEnd gets the finished sentence or
  // an error. stop() keeps what was said, cancel() throws it away.
  function listen({ lang, onStart, onText, onEnd }) {
    const recognition = new Recognition();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.continuous = false;

    let finalText = '';
    let failure = null;

    recognition.onaudiostart = () => onStart();
    recognition.onresult = event => {
      const results = Array.from(event.results);
      finalText = results.filter(r => r.isFinal).map(r => r[0].transcript).join('');
      onText(results.map(r => r[0].transcript).join('').trim());
    };
    recognition.onerror = event => { failure = event.error; };
    recognition.onend = () => onEnd({
      error: failure === 'aborted' ? null : failure,
      text: finalText.trim()
    });

    recognition.start();
    return { stop: () => recognition.stop(), cancel: () => recognition.abort() };
  }

  function findVoice(lang) {
    const wanted = lang.toLowerCase();
    const tag = voice => voice.lang.replace('_', '-').toLowerCase();
    const voices = synth.getVoices();
    return voices.find(v => tag(v) === wanted) || voices.find(v => tag(v).startsWith(wanted.slice(0, 3))) || null;
  }

  // Reads sentence by sentence (long single utterances cut out in Chrome).
  // Returns false when this device has no voice for the language.
  function speak(text, lang, onDone) {
    if (!synth) return false;
    synth.cancel();
    const voice = findVoice(lang);
    if (!voice && synth.getVoices().length > 0) return false;

    const sentences = text.split(/(?<=[.?!।])\s+/).filter(Boolean);
    sentences.forEach((sentence, index) => {
      const utterance = new SpeechSynthesisUtterance(sentence);
      utterance.lang = lang;
      if (voice) utterance.voice = voice;
      utterance.rate = 0.95;
      if (index === sentences.length - 1) utterance.onend = utterance.onerror = onDone;
      synth.speak(utterance);
    });
    return true;
  }

  // 'granted', 'prompt', 'denied', or 'unknown' where the browser will not say.
  async function permission() {
    try {
      return (await navigator.permissions.query({ name: 'microphone' })).state;
    } catch {
      return 'unknown';
    }
  }

  SS.voice = {
    canListen: Boolean(Recognition),
    // A window inside another app. It usually cannot be given the microphone at all.
    inApp: /\b(Claude|Electron|FBAN|FBAV|Line)\/|\bInstagram[ \/]|; wv\)/.test(navigator.userAgent),
    permission,
    listen,
    speak,
    stopSpeaking: () => { if (synth) synth.cancel(); }
  };
})();
