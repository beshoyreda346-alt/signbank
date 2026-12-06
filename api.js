/* =========================================================
   API LAYER: the ONLY file that talks to the server.
   - If the Flask backend answers /api/health, every call is real.
   - Otherwise (GitHub Pages, opening index.html as a file) it falls
     back to a local simulation so the site still works.
   Errors thrown here have: err.code (e.g. 'invalid_credentials'), err.status.
   Endpoints are implemented in backend/app.py.
   Fingerprint approval is still simulated: a real one needs WebAuthn
   verified by the server. Never trust a "verified" flag made in the browser.
   ========================================================= */
(() => {
  const CONFIG = { BASE_URL: '/api', FORCE_MOCK: false };

  const live = CONFIG.FORCE_MOCK ? Promise.resolve(false)
    : fetch(CONFIG.BASE_URL + '/health', { signal: AbortSignal.timeout(3000) })
        .then(async (r) => r.ok && (await r.json()).ok === true)
        .catch(() => false);

  async function http(method, path, body, signal) {
    let res;
    try {
      res = await fetch(CONFIG.BASE_URL + path, {
        method, credentials: 'same-origin',
        headers: method === 'GET' ? {} : { 'Content-Type': 'application/json' },
        body: method === 'GET' ? undefined : JSON.stringify(body || {}),
        signal: signal || AbortSignal.timeout(10000),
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
    async signIn(d) {
      if (await live) return http('POST', '/auth/signin', { email: d.email, password: d.password });
      await wait(400); return mockUser(d.email.split('@')[0]);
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
        return http('POST', '/requests', {
          clientRequestId: d.clientRequestId, text: d.text, source: d.source,
          confidence: d.confidence, wasEdited: d.wasEdited,
        });
      }
      await wait(600);
      const id = mockList.length + 1;
      mockList.unshift({ id, ref: 'REQ-' + String(id).padStart(4, '0'), text: d.text, status: 'new', replyText: null });
      return { requestId: mockList[0].ref, receivedAt: new Date().toISOString(), status: 'new' };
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
      const limit = AbortSignal.timeout(30000);
      return http('POST', '/recognize', { frames, lang }, AbortSignal.any ? AbortSignal.any([signal, limit]) : signal);
    },
    async approveDocument(payload, { simulateFailure } = {}) {
      // TODO (WebAuthn): ask the server for a challenge, sign it with navigator.credentials.get(),
      // send the result to POST /documents/approve and let the SERVER decide.
      await wait(1200);
      return { verified: !simulateFailure, approvalId: 'APR-' + Math.floor(1000 + Math.random() * 9000) };
    },
  };
})();
