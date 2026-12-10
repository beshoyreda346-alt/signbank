/* SPA shell, role-separated entry points, and keyboard-operable navigation. */
(() => {
  const $ = (id) => document.getElementById(id);
  const App = (window.App = { user: null });
  const menu = $('site-nav');
  const menuToggle = $('menu-toggle');

  function closeMenu(returnFocus = false) {
    menu.hidden = true;
    menuToggle.setAttribute('aria-expanded', 'false');
    menuToggle.setAttribute('aria-label', I18n.t('menuOpen'));
    $('site-header').classList.remove('menu-open');
    if (returnFocus) menuToggle.focus();
  }
  function toggleMenu() {
    const open = menu.hidden;
    menu.hidden = !open;
    menuToggle.setAttribute('aria-expanded', String(open));
    menuToggle.setAttribute('aria-label', I18n.t(open ? 'menuClose' : 'menuOpen'));
    $('site-header').classList.toggle('menu-open', open);
  }

  function go(view) {
    if (App.user?.role === 'staff' && ['deaf', 'blind'].includes(view)) view = 'staff';
    if (App.user?.role === 'customer' && view === 'staff') {
      openAuth('staff');
      return;
    }
    closeMenu();
    A11y.stop();
    if (view !== 'deaf') Dashboard.leave();
    if (view !== 'blind') Signing.reset();
    document.querySelectorAll('.view').forEach((section) => { section.hidden = section.id !== 'view-' + view; });
    if ($('a11y').open) $('a11y').close();
    if (view === 'blind') A11y.enable('big', 'contrast');
    if (view === 'deaf') Dashboard.enter();
    if (view === 'staff') Staff.load();
    window.scrollTo(0, 0);
    document.querySelector(`#view-${view} h1`)?.focus({ preventScroll: true });
  }

  function setUser(user) {
    App.user = user;
    $('login-btn').hidden = !!user;
    $('logout-btn').hidden = !user;
  }
  function openAuth(role, mode = 'login') {
    closeMenu();
    Auth.setPortal(role);
    if (mode === 'signup') Auth.setMode(true);
    go('auth');
  }

  App.go = go;
  App.openAuth = openAuth;
  menuToggle.onclick = toggleMenu;
  document.querySelectorAll('[data-go]').forEach((button) => { button.onclick = () => go(button.dataset.go); });
  document.querySelectorAll('[data-auth-role]').forEach((button) => {
    button.onclick = () => openAuth(button.dataset.authRole, button.dataset.authMode || 'login');
  });
  document.querySelectorAll('[data-section]').forEach((link) => {
    link.onclick = (event) => {
      event.preventDefault();
      const sectionId = link.dataset.section;
      closeMenu();
      go('home');
      document.getElementById(sectionId)?.scrollIntoView({ block: 'start' });
    };
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !menu.hidden && !$('a11y').open) closeMenu(true);
  });
  $('lang-btn').onclick = $('a11y-lang').onclick = I18n.toggle;
  $('logout-btn').onclick = async () => {
    setUser(null);
    Dashboard.reset(); Staff.reset(); Signing.reset();
    go('home');
    try { await Api.signOut(); } catch { alert(I18n.t('error')); }
  };

  Dashboard.init();
  Signing.init();
  Staff.init();
  Auth.init((user) => {
    setUser(user);
    Dashboard.reset();
    Staff.reset();
    go(user.role === 'staff' ? 'staff' : 'deaf');
  });
  I18n.apply();
  Api.me().then((user) => {
    if (!user) return;
    setUser(user);
    go(user.role === 'staff' ? 'staff' : 'deaf');
  });
})();
