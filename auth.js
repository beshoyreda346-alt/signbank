/* Customer and employee portals share one role-checked session/API implementation. */
(() => {
  const $ = (id) => document.getElementById(id);
  const form = $('auth-form');
  let signup = false;
  let portal = 'customer';
  let resetToken = null;
  let currentMessage = '';
  let currentValidation = null;

  function message(key, tone = '') {
    currentMessage = key || '';
    currentValidation = null;
    const node = $('auth-msg');
    node.textContent = currentMessage ? I18n.t(currentMessage) : '';
    node.hidden = !currentMessage;
    node.dataset.tone = tone;
  }

  function showScreen(screen) {
    form.hidden = screen !== 'login';
    $('auth-tabs').hidden = screen !== 'login';
    $('forgot-password').hidden = screen !== 'login' || signup;
    $('reset-request-form').hidden = screen !== 'request';
    $('reset-password-form').hidden = screen !== 'reset';
    $('portal-description').hidden = screen !== 'login';
    $('portal-switch').hidden = screen !== 'login';
    message('');
    if (screen === 'request') $('reset-email').focus();
    if (screen === 'reset') $('reset-new-password').focus();
  }

  function setMode(isSignup) {
    signup = Boolean(isSignup && portal === 'customer');
    form.querySelectorAll('.up').forEach((label) => {
      label.hidden = !signup;
      label.querySelector('input').disabled = !signup;
    });
    $('tab-in').setAttribute('aria-pressed', String(!signup));
    $('tab-up').setAttribute('aria-pressed', String(signup));
    $('auth-submit').dataset.i18n = signup ? 'signup' : (portal === 'staff' ? 'employeeLogin' : 'customerLogin');
    $('auth-submit').textContent = I18n.t($('auth-submit').dataset.i18n);
    $('forgot-password').hidden = signup;
    message('');
  }

  function setPortal(next) {
    portal = next === 'staff' ? 'staff' : 'customer';
    if (portal === 'staff') signup = false;
    $('portal-customer').setAttribute('aria-pressed', String(portal === 'customer'));
    $('portal-staff').setAttribute('aria-pressed', String(portal === 'staff'));
    $('auth-title').textContent = I18n.t(portal === 'staff' ? 'employeeLogin' : 'customerLogin');
    $('portal-description').textContent = I18n.t(portal === 'staff' ? 'employeePortalText' : 'customerPortalText');
    $('tab-up').hidden = portal !== 'customer';
    if (signup && portal !== 'customer') setMode(false);
    else setMode(signup);
    showScreen('login');
  }

  function validate(inputs, confirm = false) {
    const fields = [...inputs];
    fields.forEach((field) => field.removeAttribute('aria-invalid'));
    let bad = fields.find((field) => !field.value.trim() || !field.checkValidity());
    let validationKey = 'checkField';
    let text = bad && I18n.t(validationKey) + bad.closest('label').textContent.trim();
    if (!bad && confirm) {
      const first = inputs.find((field) => field.name === 'password');
      const second = inputs.find((field) => field.name === 'confirmPassword');
      if (first.value !== second.value) { bad = second; validationKey = 'mismatch'; text = I18n.t(validationKey); }
    }
    if (!bad) return true;
    currentMessage = '';
    currentValidation = { key: validationKey, field: validationKey === 'checkField' ? bad : null };
    bad.setAttribute('aria-invalid', 'true');
    bad.focus();
    $('auth-msg').textContent = text;
    $('auth-msg').hidden = false;
    return false;
  }

  function explainError(error) {
    const key = 'err_' + error.code;
    return I18n.has(key) ? key : 'error';
  }

  window.Auth = {
    init(onSuccess) {
      $('portal-customer').onclick = () => setPortal('customer');
      $('portal-staff').onclick = () => setPortal('staff');
      $('tab-in').onclick = () => { showScreen('login'); setMode(false); };
      $('tab-up').onclick = () => { if (portal === 'customer') { showScreen('login'); setMode(true); } };
      $('forgot-password').onclick = () => showScreen('request');
      $('reset-cancel').onclick = () => { showScreen('login'); setMode(false); };

      form.onsubmit = async (event) => {
        event.preventDefault();
        const fields = [...form.querySelectorAll('input:not(:disabled)')];
        if (!validate(fields, signup)) return;
        const data = Object.fromEntries(new FormData(form));
        $('auth-submit').disabled = true;
        try {
          const { user } = signup ? await Api.signUp(data) : await Api.signIn(data, portal);
          form.reset();
          message('');
          onSuccess(user);
        } catch (error) {
          message(explainError(error), 'error');
        } finally {
          $('auth-submit').disabled = false;
        }
      };

      $('reset-request-form').onsubmit = async (event) => {
        event.preventDefault();
        const email = $('reset-email');
        email.removeAttribute('aria-invalid');
        if (!validate([email])) return;
        const submit = $('reset-request-submit');
        submit.disabled = true;
        try {
          await Api.requestPasswordReset(email.value.trim());
          message('resetNeutral', 'info');
        } catch (error) {
          message(explainError(error), 'error');
        } finally {
          submit.disabled = false;
        }
      };

      $('reset-password-form').onsubmit = async (event) => {
        event.preventDefault();
        const password = $('reset-new-password');
        const confirm = $('reset-confirm-password');
        if (!validate([password, confirm], true)) return;
        const submit = $('reset-password-submit');
        submit.disabled = true;
        try {
          await Api.resetPassword(resetToken, password.value);
          resetToken = null;
          showScreen('login');
          setMode(false);
          message('resetDone', 'ok');
          $('email').focus();
        } catch (error) {
          message(explainError(error), 'error');
        } finally {
          submit.disabled = false;
        }
      };

      const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ''));
      resetToken = hashParams.get('reset');
      if (resetToken) {
        // Keep the bearer token out of the visible URL and request/referrer history.
        window.history.replaceState({}, document.title, window.location.pathname);
        setPortal('customer');
        showScreen('reset');
      } else {
        setPortal('customer');
      }
      document.addEventListener('langchange', () => {
        if (currentMessage) $('auth-msg').textContent = I18n.t(currentMessage);
        else if (currentValidation) {
          const { key, field } = currentValidation;
          $('auth-msg').textContent = key === 'checkField'
            ? I18n.t(key) + field.closest('label').textContent.trim()
            : I18n.t(key);
        }
        $('auth-title').textContent = I18n.t(portal === 'staff' ? 'employeeLogin' : 'customerLogin');
        $('portal-description').textContent = I18n.t(portal === 'staff' ? 'employeePortalText' : 'customerPortalText');
        $('auth-submit').textContent = I18n.t(signup ? 'signup' : (portal === 'staff' ? 'employeeLogin' : 'customerLogin'));
      });
    },
    setPortal,
    setMode(isSignup) { showScreen('login'); setMode(isSignup); },
  };
})();
