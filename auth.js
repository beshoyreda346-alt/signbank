/* Screen 1: tabs, validation, submit */
(() => {
  const $ = (id) => document.getElementById(id);
  const tabs = [$('tab-signin'), $('tab-signup')];
  const message = $('auth-message');

  function selectTab(tab) {
    tabs.forEach((t) => {
      const active = t === tab;
      t.setAttribute('aria-selected', String(active));
      t.tabIndex = active ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !active;
    });
    message.textContent = '';
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      const other = tabs[1 - i];
      selectTab(other);
      other.focus();
    });
  });

  function validate(form) {
    const fields = [...form.querySelectorAll('input')];
    fields.forEach((f) => f.removeAttribute('aria-invalid'));
    let bad = fields.find((f) => !f.checkValidity() || !f.value.trim());
    let text = bad && `Please check "${bad.labels[0].textContent}".`;
    const { password, confirmPassword } = form.elements;
    if (!bad && confirmPassword && password.value !== confirmPassword.value) {
      bad = confirmPassword;
      text = 'The two passwords do not match.';
    }
    if (!bad) return true;
    bad.setAttribute('aria-invalid', 'true');
    bad.focus();
    message.textContent = '⚠ ' + text;
    return false;
  }

  function bind(formId, apiMethod, onSuccess) {
    const form = $(formId);
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!validate(form)) return;
      const button = form.querySelector('[type="submit"]');
      const label = button.textContent;
      button.disabled = true;
      button.textContent = 'Please wait…';
      message.textContent = '';
      try {
        const { user } = await Api[apiMethod](Object.fromEntries(new FormData(form)));
        form.reset();
        onSuccess(user);
      } catch (err) {
        message.textContent = '⚠ ' + err.message;
      } finally {
        button.disabled = false;
        button.textContent = label;
      }
    });
  }

  window.Auth = {
    init(onSuccess) {
      bind('signin-form', 'signIn', onSuccess);
      bind('signup-form', 'signUp', onSuccess);
    },
  };
})();
