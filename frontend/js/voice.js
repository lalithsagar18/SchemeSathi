/* Speech: listening (Chrome and Edge), and reading aloud with a device voice or a recording. */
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

  // Lines recorded ahead of time (tools/record_voice.py), for devices without a voice.
  const RECORDED = ['hi', 'te', 'ta', 'kn', 'ml'];
  const player = new Audio();
  const lists = new Map();
  let turn = 0; // changes on every speak and stop, so that late events are ignored
  let primed = false;

  // The file name of a line. record_voice.py works out the same name.
  function clipName(text) {
    let a = 0x811c9dc5;
    let b = 0x01000193;
    for (const byte of new TextEncoder().encode(text)) {
      a = Math.imul(a ^ byte, 0x01000193) >>> 0;
      b = Math.imul(b ^ byte, 0x01000197) >>> 0;
    }
    return a.toString(16).padStart(8, '0') + b.toString(16).padStart(8, '0');
  }

  function clipList(code) {
    if (!lists.has(code)) {
      lists.set(code, fetch(`/audio/${code}/index.json`)
        .then(response => (response.ok ? response.json() : []))
        .then(names => new Set(names))
        .catch(() => { lists.delete(code); return new Set(); }));
    }
    return lists.get(code);
  }

  async function recordings(lines, code) {
    const have = await clipList(code);
    return lines.map(clipName).filter(name => have.has(name)).map(name => `/audio/${code}/${name}.mp3`);
  }

  function playFiles(files, token, onDone) {
    let index = 0;
    const next = () => {
      if (token !== turn) return;
      if (index === files.length) { onDone(); return; }
      player.src = files[index++];
      player.play().catch(error => { if (token === turn && error.name === 'NotAllowedError') onDone(); });
    };
    player.onended = player.onerror = next;
    next();
  }

  const asSentence = line => (/[.?!।:]$/.test(line) ? line : line + '.');

  // The device's own voice, sentence by sentence (long single utterances cut out in Chrome).
  function useDevice(lines, lang, voice, token, onDone, onSilent) {
    let started = false;
    const sentences = lines.map(asSentence).join(' ').split(/(?<=[.?!।])\s+/).filter(Boolean);
    sentences.forEach((sentence, index) => {
      const utterance = new SpeechSynthesisUtterance(sentence);
      utterance.lang = lang;
      if (voice) utterance.voice = voice;
      utterance.rate = 0.95;
      utterance.onstart = () => { started = true; };
      if (index === sentences.length - 1) {
        utterance.onend = utterance.onerror = () => { if (token === turn && started) onDone(); };
      }
      synth.speak(utterance);
    });
    // A voice can be listed and still stay silent, a network voice that fails for one.
    setTimeout(() => { if (token === turn && !started) onSilent(); }, 2500);
  }

  const SILENCE = '/audio/silence.mp3';

  function stop() {
    turn++;
    if (synth) synth.cancel();
    if (!player.src.endsWith(SILENCE)) player.pause(); // cutting the unlocking short would undo it
  }

  // Reads the lines one after another: from the recordings when they have every line, as they
  // sound the same on every device, and otherwise with the device's voice. `whole` says not to
  // read just the recorded part. Resolves to false when neither has the language, and calls
  // onMute if a listed voice then stays silent with nothing recorded to play instead.
  async function speak(lines, lang, onDone, whole, onMute = onDone) {
    stop();
    const token = turn;
    const code = lang.slice(0, 2);
    const voice = synth ? findVoice(lang) : null;
    let files = [];
    // Without recordings, speak at once: some browsers only allow it straight from a tap.
    if (RECORDED.includes(code)) {
      files = await recordings(lines, code);
      if (token !== turn) return true;
      if (files.length === lines.length) {
        playFiles(files, token, onDone);
        return true;
      }
    }
    const partly = !whole && files.length > 0;
    if (voice) {
      useDevice(lines, lang, voice, token, onDone, () => {
        synth.cancel();
        if (partly) playFiles(files, token, onDone);
        else onMute();
      });
      return true;
    }
    if (partly) {
      playFiles(files, token, onDone);
      return true;
    }
    // Some browsers never list their voices but can still speak.
    if (!synth || synth.getVoices().length > 0) return false;
    useDevice(lines, lang, null, token, onDone, onMute);
    return true;
  }

  // Phones let a page play sound later only after it has played once on a tap.
  function prime() {
    if (primed || !player.paused) return;
    primed = true;
    player.src = SILENCE;
    // A real line taking over gives AbortError, which is fine; a refusal is tried again.
    player.play().catch(error => { if (error.name !== 'AbortError') primed = false; });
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
    prime,
    stopSpeaking: stop
  };
})();
