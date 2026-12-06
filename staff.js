/* Staff desk: list incoming requests and reply. Refreshes every 5 seconds. */
(() => {
  const $ = (id) => document.getElementById(id);
  const drafts = new Map();     // typed-but-unsent replies survive a refresh
  let signature = '', session = 0, loading = false, seen = null;

  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;   // textContent only: customer text can never run as HTML
    return e;
  };
  const when = (iso) => new Date(iso).toLocaleString(I18n.lang === 'ar' ? 'ar-EG' : 'en-GB');
  const errText = (e) => (I18n.has('err_' + e.code) ? I18n.t('err_' + e.code) : I18n.t('error'));

  function card(it) {
    const li = el('li', 'card');
    const head = el('div', 'req-head');
    head.append(el('strong', '', it.ref), el('span', '', it.customerName),
      el('span', 'hint', when(it.createdAt)),
      el('span', 'badge ' + (it.status === 'new' ? 'new' : 'done'), I18n.t(it.status === 'new' ? 'rqNew' : 'rqAnswered')),
      el('span', 'badge', I18n.t(it.source === 'sign' ? 'bSign' : 'bTyped')));
    if (it.wasEdited) head.append(el('span', 'badge', I18n.t('bEdited')));
    if (it.confidence != null && !it.wasEdited) {
      head.append(el('span', 'badge', `${I18n.t('bConf')} ${Math.round(it.confidence * 100)}%`));
    }
    const text = el('div', 'req-text', it.text);
    text.dir = 'auto';
    li.append(head, text);

    if (it.replyText) {
      const r = el('div', 'reply', it.replyText);
      r.dir = 'auto';
      li.append(r);
      return li;
    }
    const form = el('form');
    const label = el('label', '', I18n.t('replyLabel'));
    const ta = el('textarea');
    ta.rows = 3; ta.maxLength = 1000; ta.dir = 'auto'; ta.dataset.reply = it.id;
    ta.value = drafts.get(it.id) || '';
    ta.addEventListener('input', () => drafts.set(it.id, ta.value));
    label.append(ta);
    const btn = el('button', 'btn', I18n.t('sendReply'));
    const msg = el('p', 'hint');
    msg.setAttribute('role', 'alert');
    form.append(label, btn, msg);
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const value = ta.value.trim();
      if (!value) return ta.focus();
      btn.disabled = true; msg.textContent = '';
      try {
        await Api.reply(it.id, value);
        drafts.delete(it.id); signature = '';
        await load();
      } catch (err) {
        msg.textContent = errText(err);
        btn.disabled = false;
      }
    });
    li.append(form);
    return li;
  }

  function render(items) {
    const sig = JSON.stringify(items.map((i) => [i.id, i.status, i.replyText]));
    if (sig === signature) return;                 // nothing changed: do not disturb the person typing
    signature = sig;
    const active = document.activeElement?.dataset?.reply;
    $('staff-list').replaceChildren(...items.map(card));
    $('staff-empty').hidden = items.length > 0;
    if (active) $('staff-list').querySelector(`[data-reply="${CSS.escape(active)}"]`)?.focus();
    // Tell screen readers and the eye when something new arrives
    const ids = new Set(items.filter((i) => i.status === 'new').map((i) => i.id));
    if (seen && [...ids].some((id) => !seen.has(id))) {
      $('staff-msg').textContent = I18n.t('newReq');
      $('staff-msg').hidden = false;
    }
    seen = ids;
  }

  async function load() {
    if (loading || !App.user) return;
    loading = true;
    const mine = session;
    try {
      const items = await Api.staffRequests($('staff-filter').value);
      if (mine === session) render(items);
    } catch (e) {
      if (mine === session) { $('staff-msg').textContent = errText(e); $('staff-msg').hidden = false; }
    } finally { loading = false; }
  }

  window.Staff = {
    init() {
      $('staff-refresh').onclick = () => { signature = ''; $('staff-msg').hidden = true; load(); };
      $('staff-filter').onchange = () => { signature = ''; seen = null; load(); };
      document.addEventListener('langchange', () => { signature = ''; load(); });
      setInterval(() => { if (!document.hidden && !$('view-staff').hidden) load(); }, 5000);
    },
    load,
    reset() {
      session++; signature = ''; seen = null; drafts.clear();
      $('staff-list').replaceChildren(); $('staff-msg').hidden = true;
    },
  };
})();
