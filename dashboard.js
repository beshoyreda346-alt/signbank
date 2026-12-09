/* Deaf mode. A request can only be sent from the "confirm" state. */
(() => {
  const $ = (id) => document.getElementById(id);
  let state = 'idle', stream = null, draft = null, abort = null, session = 0;
  let lastItems = [], knownReplies = null;

  function setState(name) {
    state = name;
    renderStatus();
    $('confirm-box').hidden = !['confirm', 'sending', 'fail'].includes(name);
    $('fix-box').hidden = !['fix', 'demoOnly'].includes(name);
    $('review-btn').hidden = name !== 'edit';
    $('text').readOnly = name !== 'edit';
    $('yes-btn').disabled = $('no-btn').disabled = name === 'sending';
    const busy = ['listening', 'confirm', 'fix', 'edit', 'sending', 'fail', 'demoOnly'].includes(name);
    $('capture-btn').disabled = $('type-btn').disabled = busy;
  }
  function renderStatus() {
    const s = $('status');
    s.textContent = I18n.t('st_' + state);
    s.dataset.tone = { sent: 'ok', demo: 'ok', demoSent: 'warn', demoOnly: 'warn', confirm: 'warn', fix: 'warn', edit: 'warn', fail: 'error' }[state] || '';
    const notes = [];
    if (draft?.simulated === true) notes.push(I18n.t('recognitionSimulated'));
    else if (draft?.simulated === false) notes.push(I18n.t('recognitionModel'));
    if (draft && draft.simulated === false && !draft.wasEdited && draft.confidence != null) {
      if (draft.confidence < 0.8) notes.push(I18n.t('low'));
      notes.push(`${I18n.t('confidence')}: ${Math.round(draft.confidence * 100)}%`);
    }
    $('confidence').textContent = notes.join(' · ');
  }

  async function renderFrameNotice() {
    const live = await Api.isLive();
    const sendingFrames = Boolean(App.user && live);
    $('frame-notice').textContent = I18n.t(sendingFrames ? 'frameNoticeLive' : 'frameNoticeLocal');
  }
  const rest = () => (stream ? 'camera' : 'idle');
  function clear() { draft = null; abort?.abort(); $('text').value = ''; }

  /* ----- camera ----- */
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

  /* ----- sign -> text -> confirm ----- */
  async function capture() {
    clear(); abort = new AbortController();
    $('reply-alert').hidden = true;
    const { signal } = abort;
    setState('listening');
    renderFrameNotice();
    try {
      const r = await Recognizer.recognize($('video'), I18n.lang, signal);
      if (signal.aborted) return;
      if (!r.text?.trim()) { setState(rest()); $('status').textContent = I18n.t('notRecognized'); return; }
      review(r.text, 'sign', r.confidence, false, r.simulated);
    } catch (e) {
      if (e.name === 'AbortError') return;
      setState(rest());
      $('status').textContent = I18n.t(e.message === 'nocamera' ? 'needCamera' : (I18n.has('err_' + e.code) ? 'err_' + e.code : 'error'));
    }
  }
  function review(text, source, confidence, wasEdited, simulated = false) {
    draft = { clientRequestId: `${Date.now()}-${Math.random().toString(36).slice(2)}`, text, source, confidence, wasEdited, simulated };
    $('text').value = text;
    setState('confirm');
    $('confirm-q').focus();          // focus the question, not "Yes", so nothing is sent by accident
  }
  function edit() { setState('edit'); $('text').focus(); }

  /* ----- send ----- */
  async function send() {
    if (!['confirm', 'fail'].includes(state) || !draft) return;   // blocks double clicks
    if (!App.user) { draft = null; return setState('demo'); }     // guests can try, nothing is sent
    if (draft.simulated && !draft.wasEdited && await Api.isLive()) {
      setState('demoOnly');   // never send a canned recognition phrase to a live staff queue
      return;
    }
    const mine = session;
    setState('sending');
    try {
      const result = await Api.sendRequest(draft);
      if (mine !== session) return;
      draft = null; setState(result?.simulated ? 'demoSent' : 'sent');
      refreshMine();
    } catch (e) {
      if (mine !== session) return;
      setState('fail');              // the same clientRequestId is reused on retry: no duplicates
      if (e.code === 'unauthorized') $('status').textContent = I18n.t('err_unauthorized');
    }
  }

  /* ----- my requests + replies from staff ----- */
  function renderMine(items) {
    lastItems = items;
    $('sent').replaceChildren(...items.map((it) => {
      const li = document.createElement('li');
      const head = document.createElement('strong');
      head.textContent = `${it.ref} · ${I18n.t(it.status === 'answered' ? 'rqAnswered' : 'rqNew')}`;
      const body = document.createElement('div');
      body.textContent = it.text; body.dir = 'auto';
      li.append(head, body);
      if (it.replyText) {
        const r = document.createElement('div');
        r.className = 'reply'; r.dir = 'auto';
        const b = document.createElement('b');
        b.textContent = I18n.t('myReply') + ' ';
        r.append(b, document.createTextNode(it.replyText));
        li.append(r);
      }
      return li;
    }));
    const answered = new Set(items.filter((i) => i.replyText).map((i) => i.ref));
    if (knownReplies && [...answered].some((id) => !knownReplies.has(id))) {
      $('reply-alert').textContent = I18n.t('newReply');
      $('reply-alert').hidden = false;
    }
    knownReplies = answered;
  }
  async function refreshMine() {
    if (!App.user) return;
    const mine = session;
    try {
      const items = await Api.myRequests();
      if (mine === session && App.user) renderMine(items);
    } catch { /* keep the old list; the next poll will try again */ }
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
        review(text, 'typed', null, Boolean(draft), draft?.simulated); // manual edits are typed input and need confirmation again
      };
      document.addEventListener('langchange', () => { renderStatus(); renderMine(lastItems); renderFrameNotice(); });
      renderFrameNotice();
      setInterval(() => { if (!document.hidden && !$('view-deaf').hidden) refreshMine(); }, 5000);
      setState('idle');
    },
    enter() { renderFrameNotice(); refreshMine(); },
    leave() { stopCamera(); if (state === 'listening') { abort.abort(); setState('idle'); } if (state === 'camera') setState('idle'); },
    reset() {
      session++; knownReplies = null; lastItems = [];
      clear(); stopCamera();
      $('sent').replaceChildren(); $('reply-alert').hidden = true;
      setState('idle');
    },
  };
})();
