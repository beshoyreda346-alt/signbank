/* App shell: screen switching and accessibility toggles */
(() => {
  const $ = (id) => document.getElementById(id);

  function showDashboard(user) {
    $('auth-screen').hidden = true;
    $('dashboard-screen').hidden = false;
    $('user-name').textContent = user.fullName;
    $('user-name').hidden = $('logout-btn').hidden = false;
    $('dashboard-title').focus();
  }

  async function logout() {
    Dashboard.reset();
    $('dashboard-screen').hidden = true;
    $('auth-screen').hidden = false;
    $('user-name').textContent = '';
    $('user-name').hidden = $('logout-btn').hidden = true;
    try {
      await Api.signOut();
    } catch {
      $('auth-message').textContent = '⚠ The server did not confirm sign out. Please tell bank staff.';
    }
  }

  function toggle(buttonId, element, className) {
    $(buttonId).addEventListener('click', (e) => {
      const on = element.classList.toggle(className);
      e.currentTarget.setAttribute('aria-pressed', String(on));
    });
  }

  toggle('contrast-btn', document.body, 'high-contrast');
  toggle('text-size-btn', document.documentElement, 'large-text');
  $('logout-btn').addEventListener('click', logout);
  Dashboard.init();
  Auth.init(showDashboard);
  // BACKEND: to survive page refresh, call a "GET /auth/me" here and
  // run showDashboard(user) if the session cookie is still valid.
})();
