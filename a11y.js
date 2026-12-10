/* Accessibility preferences and Arabic/English browser speech. */
(() => {
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const OPTIONS = ['big', 'contrast', 'calm', 'cursor', 'spacing', 'links', 'easy', 'still'];
  let enabled = new Set();
  let lastOpener = null;
  let utterance = null;
  let speechRequest = 0;
  try { enabled = new Set(JSON.parse(localStorage.getItem('sb-a11y')) || []); } catch {}

  function render() {
    for (const option of OPTIONS) {
      root.classList.toggle(option, enabled.has(option));
      document.querySelectorAll(`[data-opt="${option}"]`).forEach((button) => {
        button.setAttribute('aria-pressed', String(enabled.has(option)));
      });
    }
    try { localStorage.setItem('sb-a11y', JSON.stringify([...enabled])); } catch {}
  }

  function speechMessage(key) {
    const status = $('speech-status');
    if (status) status.textContent = key ? I18n.t(key) : '';
  }

  function waitForVoices(timeout = 1200) {
    const synth = window.speechSynthesis;
    const available = synth.getVoices();
    if (available.length) return Promise.resolve(available);
    return new Promise((resolve) => {
      let finished = false;
      const done = () => {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        synth.removeEventListener?.('voiceschanged', changed);
        resolve(synth.getVoices());
      };
      const changed = () => { if (synth.getVoices().length) done(); };
      const timer = setTimeout(done, timeout);
      synth.addEventListener?.('voiceschanged', changed);
    });
  }

  async function speak(text) {
    if (!('speechSynthesis' in window) || typeof window.SpeechSynthesisUtterance !== 'function') {
      speechMessage('speechNotSupported');
      return false;
    }
    const requestId = ++speechRequest;
    const language = I18n.lang === 'ar' ? 'ar' : 'en';
    speechSynthesis.cancel();
    utterance = null;
    const voices = await waitForVoices();
    if (requestId !== speechRequest) return false;
    const matches = voices.filter((voice) => voice.lang.toLowerCase().startsWith(language));
    const voice = language === 'ar'
      ? (matches.find((item) => item.lang.toLowerCase() === 'ar-eg') || matches[0])
      : (matches.find((item) => item.lang.toLowerCase() === 'en-us') || matches[0]);
    if (voices.length && !voice) {
      speechMessage(language === 'ar' ? 'speechArabicUnavailable' : 'speechEnglishUnavailable');
      return false;
    }
    if (language === 'ar' && !voice) {
      speechMessage('speechArabicUnavailable');
      return false;
    }
    const cleanText = String(text || '').trim();
    if (!cleanText) return false;
    const current = new SpeechSynthesisUtterance(cleanText);
    current.lang = language === 'ar' ? (voice?.lang || 'ar-EG') : (voice?.lang || 'en-US');
    if (voice) current.voice = voice;
    current.onstart = () => speechMessage('speechPlaying');
    current.onend = () => { if (utterance === current) { utterance = null; speechMessage('speechFinished'); } };
    current.onerror = () => { if (utterance === current) { utterance = null; speechMessage('speechError'); } };
    utterance = current;
    speechSynthesis.speak(current);
    return true;
  }

  function pause() {
    if (window.speechSynthesis?.speaking && !window.speechSynthesis.paused) {
      window.speechSynthesis.pause();
      speechMessage('speechPaused');
    }
  }
  function resume() {
    if (window.speechSynthesis?.paused) {
      window.speechSynthesis.resume();
      speechMessage('speechPlaying');
    }
  }
  function stop() {
    speechRequest++;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    utterance = null;
    speechMessage('');
  }

  $('a11y-btn').onclick = () => {
    lastOpener = document.activeElement;
    $('a11y').showModal();
    $('a11y-close').focus();
  };
  $('a11y-close').onclick = () => $('a11y').close();
  $('a11y').addEventListener('close', () => {
    stop();
    if (lastOpener?.isConnected) lastOpener.focus();
  });
  document.addEventListener('keydown', (event) => {
    if (event.altKey && event.code === 'KeyA' && !$('a11y').open) {
      event.preventDefault();
      lastOpener = document.activeElement;
      $('a11y').showModal();
      $('a11y-close').focus();
    }
  });
  document.querySelectorAll('[data-opt]').forEach((button) => {
    button.onclick = () => {
      const option = button.dataset.opt;
      if (enabled.has(option)) enabled.delete(option);
      else enabled.add(option);
      render();
    };
  });
  $('a11y-reset').onclick = () => { enabled.clear(); stop(); render(); };
  $('page-read').onclick = () => {
    const view = document.querySelector('.view:not([hidden])');
    const text = view
      ? [...view.querySelectorAll('h1,h2,h3,p')]
          .filter((element) => element.getClientRects().length)
          .map((element) => element.textContent.trim()).filter(Boolean).join('. ')
      : '';
    speak(text);
  };
  document.querySelectorAll('[data-speech-action="pause"], #read-pause').forEach((button) => { button.onclick = pause; });
  document.querySelectorAll('[data-speech-action="resume"], #read-resume').forEach((button) => { button.onclick = resume; });
  document.querySelectorAll('[data-speech-action="stop"], #stop-btn').forEach((button) => { button.onclick = stop; });
  render();
  window.A11y = { speak, pause, resume, stop, enable(...names) { names.forEach((name) => enabled.add(name)); render(); } };
})();
