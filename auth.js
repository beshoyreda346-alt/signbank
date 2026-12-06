/* Sign in / Sign up form */
(() => {
  const $ = (id) => document.getElementById(id);
  const form = $('auth-form');
  let signup = false;

  function setMode(isSignup) {
    signup = isSignup;
    form.querySelectorAll('.up').forEach((l) => { l.hidden = !signup; l.querySelector('input').disabled = !signup; });
    $('tab-in').setAttribute('aria-pressed', !signup);
    $('tab-up').setAttribute('aria-pressed', signup);
    $('auth-submit').dataset.i18n = signup ? 'signup' : 'signin';
    $('auth-submit').textContent = I18n.t($('auth-submit').dataset.i18n);
    $('auth-msg').textContent = '';
  }

  function validate() {
    const fields = [...form.querySelectorAll('input:not(:disabled)')];
    fields.forEach((f) => f.removeAttribute('aria-invalid'));
    let bad = fields.find((f) => !f.value.trim() || !f.checkValidity());
    let msg = bad && I18n.t('checkField') + bad.closest('label').textContent.trim();
    const { password, confirmPassword } = form.elements;
    if (!bad && signup && password.value !== confirmPassword.value) { bad = confirmPassword; msg = I18n.t('mismatch'); }
    if (!bad) return true;
    bad.setAttribute('aria-invalid', 'true'); bad.focus(); $('auth-msg').textContent = msg;
    return false;
  }

  window.Auth = {
    init(onSuccess) {
      $('tab-in').onclick = () => setMode(false);
      $('tab-up').onclick = () => setMode(true);
      form.onsubmit = async (e) => {
        e.preventDefault();
        if (!validate()) return;
        const data = Object.fromEntries(new FormData(form));
        $('auth-submit').disabled = true;
        try {
          const { user } = await Api[signup ? 'signUp' : 'signIn'](data);
          form.reset(); $('auth-msg').textContent = ''; onSuccess(user);
        } catch (e) { $('auth-msg').textContent = I18n.has('err_' + e.code) ? I18n.t('err_' + e.code) : I18n.t('error'); }
        finally { $('auth-submit').disabled = false; }
      };
    },
  };
})();
