/*
 * Keeps every open page tied to the account it was opened for.
 *
 * All tabs of a browser share one sign-in cookie. If someone signs in with a
 * different email in another tab, a page left open would otherwise keep the
 * first person's form values on screen and send them under the new account.
 * This script:
 *   - tags every same-origin fetch with the page's account, so the server
 *     refuses a request from a page opened for someone else (HTTP 409);
 *   - reloads the page for the account now signed in when that happens, when
 *     another tab signs in or out, or when the tab comes back into view.
 */
(function () {
  'use strict';
  const holder = document.querySelector('[data-jha-account]');
  const account = holder ? holder.getAttribute('data-jha-account') : '';
  if (!account) return;
  const KEY = 'jha-account';

  function stored() {
    try { return localStorage.getItem(KEY); } catch (_) { return null; }
  }
  function store(value) {
    try { localStorage.setItem(KEY, value); } catch (_) { /* storage blocked: the server check still applies */ }
  }
  function reopen() {
    // A fresh load for the account now signed in: replace() leaves no history
    // entry and, unlike reload(), lets the browser restore none of the old
    // form values. The query makes it a real load even when only #view differs.
    window.location.replace(`${window.location.pathname}?switched=${Date.now()}${window.location.hash}`);
  }
  if (/[?&]switched=/.test(window.location.search)) {
    try {
      const params = new URLSearchParams(window.location.search);
      params.delete('switched');
      const query = params.toString();
      history.replaceState(history.state, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`);
    } catch (_) { /* keep the address as it is */ }
  }

  // What a previous person left in this browser: unfinished mock-test answers,
  // per-session choices. Kept: the theme and layout preferences.
  const PERSONAL = /^(mock-test-|mock-interview-)/;
  function clearPersonal() {
    try { Object.keys(sessionStorage).forEach((key) => sessionStorage.removeItem(key)); } catch (_) { /* nothing to clear */ }
    try { Object.keys(localStorage).filter((key) => PERSONAL.test(key)).forEach((key) => localStorage.removeItem(key)); } catch (_) { /* nothing to clear */ }
  }

  const previous = stored();
  if (previous !== account) {
    if (previous !== null) clearPersonal();
    store(account);
  }

  window.addEventListener('storage', (event) => {
    if (event.key !== KEY || event.newValue === account) return;
    if (event.newValue) reopen();
    else window.location.replace('/login');
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    const now = stored();
    if (now && now !== account) reopen();
  });
  document.addEventListener('submit', (event) => {
    const form = event.target;
    if (form && form.getAttribute && (form.getAttribute('action') || '').endsWith('/api/auth/logout')) {
      clearPersonal();
      store('');
    }
  }, true);

  const nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (!nativeFetch) return;
  window.fetch = function (input, init) {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    let sameOrigin = true;
    try { sameOrigin = new URL(url, window.location.href).origin === window.location.origin; } catch (_) { sameOrigin = true; }
    if (!sameOrigin) return nativeFetch(input, init);
    const options = Object.assign({}, init || {});
    const headers = new Headers(options.headers || (input instanceof Request ? input.headers : undefined));
    headers.set('X-JHA-Account', account);
    options.headers = headers;
    return nativeFetch(input, options).then((response) => {
      if (response.status === 409 && response.headers.get('X-JHA-Account-Changed')) {
        reopen();
        // Keep callers waiting instead of showing an error while the page reloads.
        return new Promise(() => {});
      }
      return response;
    });
  };

  // New search: the logo (top left) and every [data-new-search] button empty the
  // Run & profile form and the workspace, then open Run & profile. Earlier runs stay
  // in Run history; the daily run keeps its own profile. Ctrl/Cmd-click still opens
  // the logo's link in a new tab without clearing anything.
  let starting = false;
  document.addEventListener('click', (event) => {
    const target = event.target.closest && event.target.closest('a.brand, a.ux-nav-brand, [data-new-search]');
    if (!target) return;
    if (target.tagName === 'A' && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0)) return;
    event.preventDefault();
    if (starting) return;
    starting = true;
    if (target.tagName === 'BUTTON') target.disabled = true;
    window.fetch('/api/workspace/new', { method: 'POST', credentials: 'same-origin' })
      .catch(() => null)
      .then(() => {
        if (window.location.pathname === '/') {
          window.location.hash = 'run';
          window.location.reload();
        } else {
          window.location.href = '/#run';
        }
      });
  });
}());
