/* =========================================================
   BACKEND INTEGRATION (Backend teammate edits this file)
   Set USE_MOCK=false and BASE_URL to go live.
   Errors: non-2xx with { message }
   POST /auth/signup  {fullName,email,phone,password} -> {user}
   POST /auth/signin  {email,password}                -> {user}
   POST /auth/signout                                 -> 204
   POST /requests     {clientRequestId,text,source,confidence,wasEdited}
                      -> {requestId, receivedAt}
   POST /documents/approve {documentId, clientRequestId}
                      -> {verified, approvalId}
     The real version needs a server-verified challenge
     (e.g. WebAuthn) or the bank's fingerprint reader.
     Never trust a "verified" flag created by the browser,
     and never send or store fingerprint images here.
   Use HttpOnly cookies for sessions + CSRF protection.
   clientRequestId = idempotency key (no duplicate requests).
   ========================================================= */
(() => {
  const CONFIG = { USE_MOCK: true, BASE_URL: '/api' };
  async function post(path, body) {
    const res = await fetch(CONFIG.BASE_URL + path, {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}), signal: AbortSignal.timeout(10000),
    });
    const data = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) throw new Error(data?.message || String(res.status));
    return data;
  }
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const id = (p) => p + '-' + Math.floor(1000 + Math.random() * 9000);

  window.Api = {
    async signIn(d) {
      if (!CONFIG.USE_MOCK) return post('/auth/signin', { email: d.email, password: d.password });
      await wait(500); return { user: { fullName: d.email.split('@')[0] } };
    },
    async signUp({ fullName, email, phone, password }) {
      if (!CONFIG.USE_MOCK) return post('/auth/signup', { fullName, email, phone, password });
      await wait(600); return { user: { fullName } };
    },
    async signOut() { if (!CONFIG.USE_MOCK) await post('/auth/signout'); },
    async sendRequest(payload) {
      if (!CONFIG.USE_MOCK) return post('/requests', payload);
      await wait(700); return { requestId: id('REQ'), receivedAt: new Date().toISOString() };
    },
    async approveDocument(payload, { simulateFailure } = {}) {
      if (!CONFIG.USE_MOCK) return post('/documents/approve', payload);
      await wait(1200); return { verified: !simulateFailure, approvalId: id('APR') };
    },
  };
})();
