/* Screen 2: camera, translation, confirmation, sending.
   The request can only be sent from the "confirm" state. */
(() => {
  const $ = (id) => document.getElementById(id);

  // state: [icon, status text, tone, progress step]
  const STATES = {
    idle:      ['○', 'Camera off', 'neutral', 1],
    ready:     ['●', 'Camera active: waiting for gesture', 'info', 1],
    starting:  ['…', 'Starting camera', 'info', 1],
    listening: ['✋', 'Reading your signs', 'info', 1],
    confirm:   ['?', 'Waiting for your confirmation', 'warn', 2],
    fix:       ['✎', 'Not sent: choose how to fix it', 'warn', 2],
    edit:      ['✎', 'Editing: not sent yet', 'warn', 2],
    sending:   ['…', 'Sending to representative', 'info', 2],
    sent:      ['✓', 'Sent to representative', 'ok', 3],
    error:     ['!', 'Something went wrong', 'error', 1],
  };
  const EMPTY = 'Your words will appear here.';

  let state = 'idle';
  let stream = null;
  let draft = null;        // request waiting for confirmation
  let recognition = null;  // AbortController
  let session = 0;         // changes on logout so late replies are ignored

  function setState(name, detail) {
    state = name;
    const [icon, text, tone, step] = STATES[name];
    $('status').dataset.tone = tone;
    $('status-icon').textContent = icon;
    $('status-text').textContent = detail || text;
    document.querySelectorAll('.steps li').forEach((li) => {
      if (Number(li.dataset.step) === step) li.setAttribute('aria-current', 'step');
      else li.removeAttribute('aria-current');
    });
    $('confirm-panel').hidden = !['confirm', 'sending'].includes(name);
    $('fix-panel').hidden = name !== 'fix';
    $('edit-form').hidden = name !== 'edit';
    $('yes-btn').disabled = $('no-btn').disabled = name === 'sending';
    // A pending request must be resolved before a new one starts
    const busy = ['starting', 'listening', 'confirm', 'fix', 'edit', 'sending'].includes(name);
    $('capture-btn').disabled = $('type-btn').disabled = busy;
    $('camera-btn').disabled = name === 'starting';
    // Optional event hook (analytics, staff screen, WebSocket...)
    document.dispatchEvent(new CustomEvent('signbank:state', { detail: { state: name } }));
  }

  const restingState = () => (stream ? 'ready' : 'idle');

  /* ---------- Camera ---------- */
  function showCamera(on) {
    $('video-placeholder').hidden = on;
    $('camera-btn').textContent = on ? 'Stop camera' : 'Start camera';
  }

  function stopCamera() {
    stream?.getTracks().forEach((t) => t.stop());
    stream = null;
    $('video').srcObject = null;
    showCamera(false);
  }

  async function toggleCamera() {
    // Turning the camera on or off never discards a pending request
    const pending = ['confirm', 'fix', 'edit', 'sending'].includes(state);
    if (stream) {
      recognition?.abort();
      stopCamera();
      if (!pending) setState('idle');
      return;
    }
    const mySession = session;
    const previous = state;
    if (!pending) setState('starting');
    $('camera-btn').disabled = true;
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported');
      const media = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      if (mySession !== session) return media.getTracks().forEach((t) => t.stop());
      stream = media;
      $('video').srcObject = media;
      showCamera(true);
      if (!pending) setState('ready');
    } catch {
      if (mySession !== session) return;
      const help = 'Camera unavailable. Allow camera access, or use "Type instead".';
      setState(pending ? previous : 'error', help);
    } finally {
      $('camera-btn').disabled = false;
    }
  }

  /* ---------- Translation ---------- */
  async function capture() {
    clearDraft();
    recognition = new AbortController();
    const { signal } = recognition;
    setState('listening');
    $('output').textContent = 'Reading…';
    try {
      const result = await Recognizer.recognize($('video'), signal);
      if (signal.aborted) return;
      if (!result.text?.trim()) throw new Error('empty');
      review(result.text, 'sign', result.confidence, false);
    } catch (err) {
      if (!draft) $('output').textContent = EMPTY;
      if (err.name === 'AbortError') {
        if (state === 'listening') setState(restingState());
      } else setState('error', 'Could not read the signs. Please try again.');
    }
  }

  function review(text, source, confidence, wasEdited) {
    draft = { clientRequestId: crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`,
              text: text.trim(), source, confidence, wasEdited };
    $('output').textContent = draft.text;
    let note = '';
    if (wasEdited) note = 'Edited by you.';
    else if (source === 'typed') note = 'Typed by you.';
    else if (confidence != null) {
      note = `AI confidence: ${Math.round(confidence * 100)}%.`;
      if (confidence < 0.8) note = '⚠ Low confidence, read carefully. ' + note;
    }
    $('confidence').textContent = note;
    setState('confirm');
    $('confirm-title').focus(); // focus the question, not "Yes", to avoid accidental send
  }

  function clearDraft() {
    draft = null;
    $('output').textContent = EMPTY;
    $('confidence').textContent = '';
  }

  /* ---------- Edit ---------- */
  function openEditor() {
    $('edit-text').value = draft?.text || '';
    setState('edit');
    $('edit-text').focus();
  }

  function submitEdit(e) {
    e.preventDefault();
    const text = $('edit-text').value.trim();
    if (!text) return $('edit-text').focus();
    const source = draft?.source || 'typed';
    const changed = Boolean(draft) && (draft.wasEdited || text !== draft.text);
    review(text, source, draft?.confidence ?? null, changed); // must confirm again
  }

  /* ---------- Send ---------- */
  async function send() {
    if (state !== 'confirm' || !draft) return; // blocks double clicks
    const mySession = session;
    draft.confirmedAt ||= new Date().toISOString();
    const payload = { ...draft };
    setState('sending');
    try {
      const reply = await Api.sendRequest(payload);
      if (mySession !== session) return;
      addToHistory(payload.text, reply);
      draft = null;
      setState('sent', `Sent to representative (${reply.requestId})`);
    } catch (err) {
      if (mySession !== session) return;
      // Same clientRequestId is reused if the user presses Yes again
      setState('confirm', `Not confirmed as sent: ${err.message} Press Yes to try again.`);
      $('status').dataset.tone = 'error';
    }
  }

  function addToHistory(text, reply) {
    const item = document.createElement('li');
    const meta = document.createElement('strong');
    const body = document.createElement('div');
    const time = new Date(reply.receivedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    meta.textContent = `✓ ${reply.requestId} at ${time}`;
    body.textContent = text; // textContent prevents HTML injection
    body.dir = 'auto';
    item.append(meta, body);
    $('sent-list').prepend(item);
    $('sent-empty').hidden = true;
  }

  window.Dashboard = {
    init() {
      $('camera-btn').addEventListener('click', toggleCamera);
      $('capture-btn').addEventListener('click', capture);
      $('type-btn').addEventListener('click', () => { clearDraft(); openEditor(); });
      $('yes-btn').addEventListener('click', send);
      $('no-btn').addEventListener('click', () => { setState('fix'); $('retry-btn').focus(); });
      $('retry-btn').addEventListener('click', capture);
      $('edit-btn').addEventListener('click', openEditor);
      $('edit-form').addEventListener('submit', submitEdit);
      $('cancel-btn').addEventListener('click', () => { clearDraft(); setState(restingState()); });
    },
    // Clears everything so the next customer sees nothing
    reset() {
      session++;
      recognition?.abort();
      stopCamera();
      clearDraft();
      $('edit-text').value = '';
      $('sent-list').replaceChildren();
      $('sent-empty').hidden = false;
      setState('idle');
    },
  };
})();
