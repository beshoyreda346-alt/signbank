/* Deaf mode. A request can only be sent from the "confirm" state. */
(() => {
  const $ = (id) => document.getElementById(id);
  let state = 'idle', stream = null, draft = null, abort = null, session = 0;

  function setState(name) {
    state = name;
    renderStatus();
    $('confirm-box').hidden = !['confirm', 'sending', 'fail'].includes(name);
    $('fix-box').hidden = name !== 'fix';
    $('review-btn').hidden = name !== 'edit';
    $('text').readOnly = name !== 'edit';
    $('yes-btn').disabled = $('no-btn').disabled = name === 'sending';
    const busy = ['listening', 'confirm', 'fix', 'edit', 'sending', 'fail'].includes(name);
    $('capture-btn').disabled = $('type-btn').disabled = busy;
  }
  function renderStatus() {
    const s = $('status');
    s.textContent = I18n.t('st_' + state);
    s.dataset.tone = { sent: 'ok', demo: 'ok', confirm: 'warn', fix: 'warn', edit: 'warn', fail: 'error' }[state] || '';
    const note = draft?.confidence != null && !draft.wasEdited
      ? (draft.confidence < 0.8 ? I18n.t('low') : '') + `${I18n.t('confidence')}: ${Math.round(draft.confidence * 100)}%` : '';
    $('confidence').textContent = note;
  }
  const rest = () => (stream ? 'camera' : 'idle');
  function clear() { draft = null; abort?.abort(); $('text').value = ''; }

  function stopCamera() {
    stream?.getTracks().forEach((t) => t.stop());
    stream = null; $('video').srcObject = null; $('cam-off').hidden = false;
  }
  async function toggleCamera() {
    if (stream) { stopCamera(); if (state === 'camera') setState('idle'); return; }
    const mine = session;
    $('cam-btn').disabled = true;
    try {
      const media = await navigator.mediaDevices.getUserMedia({ video: true });
      if (mine !== session) return media.getTracks().forEach((t) => t.stop());
      stream = media; $('video').srcObject = media; $('cam-off').hidden = true;
      if (state === 'idle') setState('camera');
    } catch { if (mine === session) $('status').textContent = I18n.t('camFail'); }
    finally { $('cam-btn').disabled = false; }
  }

  async function capture() {
    clear(); abort = new AbortController();
    const { signal } = abort;
    setState('listening');
    try {
      const r = await Recognizer.recognize($('video'), I18n.lang, signal);
      if (signal.aborted) return;
      review(r.text, 'sign', r.confidence, false);
    } catch (e) { if (e.name !== 'AbortError') { setState(rest()); $('status').textContent = I18n.t('error'); } }
  }
  function review(text, source, confidence, wasEdited) {
    draft = { clientRequestId: `${Date.now()}-${Math.random().toString(36).slice(2)}`, text, source, confidence, wasEdited };
    $('text').value = text;
    setState('confirm');
    $('confirm-q').focus();
  }
  function edit() { setState('edit'); $('text').focus(); }

  async function send() {
    if (!['confirm', 'fail'].includes(state) || !draft) return;
    // Guests can try the flow but nothing leaves the browser
    if (!App.user) { draft = null; return setState('demo'); }
    const mine = session;
    setState('sending');
    try {
      const reply = await Api.sendRequest(draft);
      if (mine !== session) return;
      const li = document.createElement('li');
      li.textContent = `${reply.requestId}: ${draft.text}`;
      $('sent').prepend(li);
      draft = null; setState('sent');
    } catch { if (mine === session) setState('fail'); }
  }

  window.Dashboard = {
    init() {
      $('cam-btn').onclick = toggleCamera;
      $('capture-btn').onclick = capture;
      $('retry-btn').onclick = capture;
      $('type-btn').onclick = () => { clear(); edit(); };
      $('edit-btn').onclick = edit;
      $('yes-btn').onclick = send;
      $('no-btn').onclick = () => { setState('fix'); $('retry-btn').focus(); };
      $('cancel-btn').onclick = () => { clear(); setState(rest()); };
      $('review-btn').onclick = () => {
        const text = $('text').value.trim();
        if (!text) return $('text').focus();
        review(text, draft?.source || 'typed', draft?.confidence ?? null, Boolean(draft)); // confirm again
      };
      document.addEventListener('langchange', renderStatus);
      setState('idle');
    },
    leave() { stopCamera(); if (state === 'listening') { abort.abort(); setState('idle'); } if (state === 'camera') setState('idle'); },
    reset() { session++; clear(); stopCamera(); $('sent').replaceChildren(); setState('idle'); },
  };
})();
