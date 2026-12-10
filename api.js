/* =========================================================
   API LAYER: the ONLY file that talks to the server.
   - If Flask answers /api/health, API calls use it; recognition can still be mocked
     unless a model is configured.
   - Otherwise (GitHub Pages, opening index.html as a file) the site uses local demo behavior.
   Errors thrown here have: err.code (e.g. 'invalid_credentials'), err.status.
   Endpoints are implemented in backend/app.py.
   Document approval is a non-biometric UI simulation only. A real approval needs
   server-verified authentication and separate legal/bank review; never trust a browser flag.
   ========================================================= */
(() => {
  const CONFIG = { BASE_URL: '/api', FORCE_MOCK: false };
  const timeoutSignal = (ms) => {
    if (typeof AbortSignal.timeout === 'function') return AbortSignal.timeout(ms);
    const controller = new AbortController();
    setTimeout(() => controller.abort(), ms);
    return controller.signal;
  };
  const combineSignals = (...signals) => {
    const active = signals.filter(Boolean);
    if (typeof AbortSignal.any === 'function') return AbortSignal.any(active);
    const controller = new AbortController();
    const abort = () => controller.abort();
    active.forEach((signal) => {
      if (signal.aborted) abort();
      else signal.addEventListener('abort', abort, { once: true });
    });
    return controller.signal;
  };

  const live = CONFIG.FORCE_MOCK ? Promise.resolve(false)
    : fetch(CONFIG.BASE_URL + '/health', { signal: timeoutSignal(3000) })
        .then(async (r) => r.ok && (await r.json()).ok === true)
        .catch(() => false);

  async function http(method, path, body, signal) {
    let res;
    try {
      res = await fetch(CONFIG.BASE_URL + path, {
        method, credentials: 'same-origin',
        headers: method === 'GET' ? {} : { 'Content-Type': 'application/json' },
        body: method === 'GET' ? undefined : JSON.stringify(body || {}),
        signal: signal || timeoutSignal(10000),
      });
    } catch (e) {
      if (e.name === 'AbortError') throw e;
      const err = new Error('network'); err.code = 'network'; throw err;
    }
    const data = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) {
      const err = new Error(data?.message || String(res.status));
      err.code = data?.code || 'error'; err.status = res.status;
      throw err;
    }
    return data;
  }

  // ----- local simulation (used only when there is no backend) -----
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let mockList = [];
  const mockUser = (fullName) => ({ user: { fullName, role: 'customer' } });

  window.Api = {
    isLive: () => live,

    async me() {
      if (!(await live)) return null;
      try { return (await http('GET', '/auth/me')).user; } catch { return null; }
    },
    async signIn(d, portal = 'customer') {
      if (await live) return http('POST', '/auth/signin', { email: d.email, password: d.password, portal });
      if (portal === 'staff') { const err = new Error('staff_login_requires_backend'); err.code = 'staff_login_requires_backend'; throw err; }
      await wait(400); return mockUser(d.email.split('@')[0]);
    },
    async requestPasswordReset(email) {
      if (!(await live)) { const err = new Error('password_recovery_unavailable'); err.code = 'password_recovery_unavailable'; throw err; }
      return http('POST', '/auth/password-reset/request', { email });
    },
    async resetPassword(token, password) {
      if (!(await live)) { const err = new Error('password_recovery_unavailable'); err.code = 'password_recovery_unavailable'; throw err; }
      return http('POST', '/auth/password-reset/confirm', { token, password });
    },
    async signUp({ fullName, email, phone, password }) {
      if (await live) return http('POST', '/auth/signup', { fullName, email, phone, password });
      await wait(500); return mockUser(fullName);
    },
    async signOut() {
      if (await live) await http('POST', '/auth/signout');
      mockList = [];
    },
    async sendRequest(d) {
      if (await live) {
        const result = await http('POST', '/requests', {
          clientRequestId: d.clientRequestId, text: d.text, source: d.source,
          confidence: d.confidence, wasEdited: d.wasEdited,
          recognitionProvenance: d.source === 'sign' ? d.recognitionProvenance : undefined,
        });
        return { ...result, simulated: false };
      }
      await wait(600);
      const id = mockList.length + 1;
      mockList.unshift({ id, ref: 'REQ-' + String(id).padStart(4, '0'), text: d.text, status: 'new', replyText: null });
      return { requestId: mockList[0].ref, receivedAt: new Date().toISOString(), status: 'new', simulated: true };
    },
    async myRequests() {
      if (await live) return (await http('GET', '/requests/mine')).items;
      return mockList.slice();
    },
    async staffRequests(status) {
      if (!(await live)) return [];
      return (await http('GET', '/requests' + (status && status !== 'all' ? `?status=${status}` : ''))).items;
    },
    async reply(id, text) {
      return http('POST', `/requests/${id}/reply`, { text });
    },
    async recognizeFrames(frames, lang, signal) {
      const limit = timeoutSignal(30000);
      return http('POST', '/recognize', { frames, lang }, combineSignals(signal, limit));
    },
    async approveDocument(_payload, { simulateFailure } = {}) {
      // Demo only: no biometric API or server verification is used. Never report this as verified.
      await wait(1200);
      return { verified: false, simulated: true, demoSucceeded: !simulateFailure };
    },
  };
})();
