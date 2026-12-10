/* Blind mode: read/listen -> confirm -> explicitly non-biometric approval simulation */
(() => {
  const $ = (id) => document.getElementById(id);
  let state = 'start', session = 0;
  function setState(name) {
    state = name;
    $('sign-status').textContent = I18n.t('sg_' + name);
    $('sign-status').dataset.tone = { ok: 'ok', demoOk: 'warn', fail: 'error', demoFail: 'error', staff: 'warn' }[name] || '';
    $('agree-btn').hidden = name !== 'start';
    $('finger-btn').hidden = !['finger', 'wait', 'fail', 'demoFail'].includes(name);
    $('finger-btn').disabled = name === 'wait';
  }
  const docText = () => document.querySelector('#view-blind article h2').textContent + '. ' + document.querySelector('.doc').textContent;

  async function approve() {
    const mine = session;
    setState('wait');
    try {
      const r = await Api.approveDocument(
        { documentId: 'DEMO-DOC-1', clientRequestId: `doc-${Date.now()}` },
        { simulateFailure: $('fail-demo').checked });
      if (mine === session) setState(r.simulated ? (r.demoSucceeded ? 'demoOk' : 'demoFail') : (r.verified ? 'ok' : 'fail'));
    } catch { if (mine === session) setState('demoFail'); }
  }
  window.Signing = {
    init() {
      $('read-btn').onclick = async () => {
        const ready = await A11y.speak(docText());
        if (!ready) $('sign-status').textContent = I18n.t(I18n.lang === 'ar' ? 'speechArabicUnavailable' : 'speechEnglishUnavailable');
      };
      $('read-pause').onclick = A11y.pause;
      $('read-resume').onclick = A11y.resume;
      $('stop-btn').onclick = A11y.stop;
      $('agree-btn').onclick = () => { setState('finger'); $('finger-btn').focus(); };
      $('finger-btn').onclick = approve;
      $('sign-cancel').onclick = () => this.reset();
      $('staff-btn').onclick = () => {
        session++;
        if (App.user?.role === 'customer') {
          App.go('deaf');
          Dashboard.startTyped(I18n.t('helpRequestDraft'));
        } else {
          App.openAuth('customer');
        }
      };
      document.addEventListener('langchange', () => { A11y.stop(); setState(state); });
      setState('start');
    },
    reset() { session++; A11y.stop(); $('fail-demo').checked = false; setState('start'); },
  };
})();
