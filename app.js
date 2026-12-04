/* App shell: switching between views */
(() => {
  const $ = (id) => document.getElementById(id);
  const App = (window.App = { user: null });

  function go(view) {
    A11y.stop();
    if (view !== 'deaf') Dashboard.leave();
    if (view !== 'blind') Signing.reset();
    document.querySelectorAll('.view').forEach((v) => { v.hidden = v.id !== 'view-' + view; });
    if ($('a11y').open) $('a11y').close();
    if (view === 'blind') A11y.enable('big', 'contrast');
    window.scrollTo(0, 0);
    document.querySelector(`#view-${view} h1`).focus({ preventScroll: true });
  }
  function setUser(user) {
    App.user = user;
    $('login-btn').hidden = !!user;
    $('logout-btn').hidden = !user;
  }
  document.querySelectorAll('[data-go]').forEach((b) => { b.onclick = () => go(b.dataset.go); });
  document.querySelectorAll('[data-section]').forEach((a) => {
    a.onclick = (e) => { e.preventDefault(); go('home'); $(a.dataset.section).scrollIntoView(); };
  });
  $('lang-btn').onclick = $('a11y-lang').onclick = I18n.toggle;
  $('logout-btn').onclick = async () => {
    setUser(null); Dashboard.reset(); go('home');
    try { await Api.signOut(); } catch { alert(I18n.t('error')); }
  };
  Dashboard.init();
  Signing.init();
  Auth.init((user) => { setUser(user); Dashboard.reset(); go('deaf'); });
  I18n.apply();
})();
