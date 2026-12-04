/* Accessibility menu + speech */
(() => {
  const $ = (id) => document.getElementById(id);
  const root = document.documentElement;
  const OPTIONS = ['big','contrast','calm','cursor','spacing','links','easy','still'];
  let on = new Set();
  try { on = new Set(JSON.parse(localStorage.getItem('sb-a11y')) || []); } catch {}

  function render() {
    OPTIONS.forEach((o) => {
      root.classList.toggle(o, on.has(o));
      document.querySelector(`[data-opt="${o}"]`).setAttribute('aria-pressed', on.has(o));
    });
    try { localStorage.setItem('sb-a11y', JSON.stringify([...on])); } catch {}
  }

  // Returns false when speech is not possible, so the page can say so
  function speak(text) {
    if (!('speechSynthesis' in window)) return false;
    speechSynthesis.cancel();
    const voices = speechSynthesis.getVoices();
    const voice = voices.find((v) => v.lang.startsWith(I18n.lang));
    if (voices.length && !voice) return false;
    const u = new SpeechSynthesisUtterance(text);
    u.lang = I18n.lang === 'ar' ? 'ar-EG' : 'en-US';
    if (voice) u.voice = voice;
    speechSynthesis.speak(u);
    return true;
  }
  const stop = () => window.speechSynthesis?.cancel();

  $('a11y-btn').onclick = () => $('a11y').showModal();
  $('a11y-close').onclick = () => $('a11y').close();
  $('a11y').addEventListener('close', stop);
  document.addEventListener('keydown', (e) => {
    if (e.altKey && e.code === 'KeyA' && !$('a11y').open) { e.preventDefault(); $('a11y').showModal(); }
  });
  document.querySelectorAll('[data-opt]').forEach((b) => {
    b.onclick = () => { const o = b.dataset.opt; on.has(o) ? on.delete(o) : on.add(o); render(); };
  });
  $('a11y-reset').onclick = () => { on.clear(); stop(); render(); };
  $('page-read').onclick = () => {
    // Reads headings and paragraphs only, never form fields
    const view = document.querySelector('.view:not([hidden])');
    const text = [...view.querySelectorAll('h1,h2,h3,p')].filter((e) => e.offsetParent).map((e) => e.textContent).join('. ');
    $('a11y-msg').textContent = speak(text) ? '' : I18n.t('noVoice');
  };
  render();
  window.A11y = { speak, stop, enable(...names) { names.forEach((n) => on.add(n)); render(); } };
})();
