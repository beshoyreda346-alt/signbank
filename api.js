/* =============================================================
   BACKEND INTEGRATION LAYER  (the Backend teammate edits this file)
   The UI only calls the functions on window.Api. Keep their names
   and return shapes and the UI will not need changes.

   To go live: set USE_MOCK = false and BASE_URL.

   Errors (any non-2xx):  { "message": "Text shown to the user" }

   POST /auth/signup  { fullName, email, phone, password }
        -> { user: { id, fullName, email } }
   POST /auth/signin  { email, password }
        -> { user: { id, fullName, email } }
   POST /auth/signout -> 204
   POST /requests     { clientRequestId, text, source, confidence,
                        wasEdited, confirmedAt }
        -> { requestId, status: "received", receivedAt }

   Session: use an HttpOnly, Secure, SameSite cookie set by the server.
   Never keep passwords or tokens in localStorage.
   If frontend and API are on different origins, configure CORS with
   credentials. Add CSRF protection for POST requests.
   The server must treat clientRequestId as an idempotency key so a
   retry never creates a duplicate banking request.
   ============================================================= */
(() => {
  const CONFIG = { USE_MOCK: true, BASE_URL: '/api', TIMEOUT_MS: 10000 };

  async function http(path, body) {
    const res = await fetch(CONFIG.BASE_URL + path, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' }, // add CSRF header here
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(CONFIG.TIMEOUT_MS),
    });
    const data = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) throw new Error(data?.message || `Request failed (${res.status}).`);
    return data;
  }

  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const mockUser = (fullName, email) => ({ user: { id: 'demo-user', fullName, email } });

  window.Api = {
    async signIn({ email, password }) {
      if (!CONFIG.USE_MOCK) return http('/auth/signin', { email, password });
      await wait(600);
      return mockUser(email.split('@')[0], email);
    },
    async signUp({ fullName, email, phone, password }) {
      if (!CONFIG.USE_MOCK) return http('/auth/signup', { fullName, email, phone, password });
      await wait(800);
      return mockUser(fullName, email);
    },
    async signOut() {
      if (!CONFIG.USE_MOCK) return http('/auth/signout');
    },
    async sendRequest(payload) {
      if (!CONFIG.USE_MOCK) return http('/requests', payload);
      await wait(900);
      return {
        requestId: 'REQ-' + Math.floor(1000 + Math.random() * 9000),
        status: 'received',
        receivedAt: new Date().toISOString(),
      };
    },
  };
})();
