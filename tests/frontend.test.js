const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

function replySignDemo() {
  const context = { window: {} };
  const source = fs.readFileSync(path.join(__dirname, '..', 'reply_signs.js'), 'utf8');
  vm.runInNewContext(source, context, { filename: 'reply_signs.js' });
  return context.window.ReplySignDemo;
}

test('Arabic banking terms with alef/hamza and definite-article variants are found', () => {
  const result = replySignDemo().inspect('الرصيد وإيقاف الكارت');
  assert.deepEqual(Array.from(result.matches, (item) => item.concept), ['balance', 'block', 'card']);
  assert.ok(!Array.from(result.unmatched).includes('وإيقاف'));
});

test('English banking terms are found while other words remain unsupported', () => {
  const result = replySignDemo().inspect('Please review your balance and transfer request');
  assert.deepEqual(Array.from(result.matches, (item) => item.concept), ['balance', 'transfer']);
  assert.deepEqual(Array.from(result.unmatched), ['Please', 'review', 'your', 'and', 'request']);
});

test('coverage never returns invented sign clips, including for matching glossary terms', () => {
  const result = replySignDemo().inspect('رصيد balance');
  assert.equal(result.signedClips.length, 0);
  assert.equal(result.totalWords, 2);
});

test('auth password reset reads token from URL hash fragment only and ignores query string', () => {
  function runAuthWithLocation(search, hash) {
    const elements = new Map();
    const getElement = (id) => {
      if (!elements.has(id)) {
        elements.set(id, {
          id,
          hidden: true,
          dataset: {},
          textContent: '',
          value: '',
          disabled: false,
          setAttribute() {},
          removeAttribute() {},
          querySelectorAll() { return []; },
          focus() {},
        });
      }
      return elements.get(id);
    };
    let replacedUrl = null;
    const context = {
      URLSearchParams,
      FormData: class {},
      I18n: { t: (k) => k, has: () => true },
      Api: {},
      document: {
        title: 'SignBank',
        getElementById: getElement,
        addEventListener() {},
      },
      window: {
        location: { pathname: '/', search, hash },
        history: { replaceState(_state, _title, url) { replacedUrl = url; } },
      },
    };
    const source = fs.readFileSync(path.join(__dirname, '..', 'auth.js'), 'utf8');
    vm.runInNewContext(source, context, { filename: 'auth.js' });
    context.window.Auth.init(() => {});
    return {
      resetFormHidden: getElement('reset-password-form').hidden,
      loginFormHidden: getElement('auth-form').hidden,
      replacedUrl,
    };
  }

  const queryOnly = runAuthWithLocation('?reset=query-token-value', '');
  assert.equal(queryOnly.resetFormHidden, true);
  assert.equal(queryOnly.loginFormHidden, false);
  assert.equal(queryOnly.replacedUrl, null);

  const hashFragment = runAuthWithLocation('', '#reset=hash-token-value');
  assert.equal(hashFragment.resetFormHidden, false);
  assert.equal(hashFragment.loginFormHidden, true);
  assert.equal(hashFragment.replacedUrl, '/');
});
