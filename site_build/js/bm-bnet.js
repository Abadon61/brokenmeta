/* Battle.net login of the WoW pages (wow-worker/src/bnet.ts). The session token is ours, not Blizzard's; it lives in this browser's localStorage.
   login(): a random secret stays here (sessionStorage), only its hash leaves; the ticket that comes back in the URL fragment is useless without it. */
(function () {
  'use strict';
  var local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname), API = (local ? 'http://localhost:8787' : 'https://wow-worker.brokenmeta.workers.dev') + '/v1/bnet';
  var KEY = 'bm-bnet', get = function (s, k) { try { return s.getItem(k); } catch (e) { return null; } }, set = function (s, k, v) { try { v === null ? s.removeItem(k) : s.setItem(k, v); } catch (e) {} };
  var hex = function (b) { return Array.from(new Uint8Array(b), function (x) { return x.toString(16).padStart(2, '0'); }).join(''); };
  var B = window.bmBnet = { api: API, error: null, token: function () { return get(localStorage, KEY); } };
  B.call = function (path, opt) {
    opt = opt || {}; opt.headers = Object.assign({}, opt.headers, B.token() ? { Authorization: 'Bearer ' + B.token() } : {});
    return fetch(API + path, opt).then(function (r) { if (r.status === 401) { set(localStorage, KEY, null); paint(); } return r; });
  };
  B.login = async function (page) {
    var v = hex(crypto.getRandomValues(new Uint8Array(32)));
    set(sessionStorage, KEY + '-v', v);
    var c = hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(v)));
    location.href = API + '/login?challenge=' + c + '&ret=' + encodeURIComponent(page);
  };
  B.logout = function () { return B.call('/logout', { method: 'POST' }).catch(function () {}).then(function () { set(localStorage, KEY, null); paint(); }); };
  B.erase = function () { return B.call('/me', { method: 'DELETE' }).then(function (r) { if (!r.ok) throw new Error('erase'); set(localStorage, KEY, null); paint(); }); };
  function paint() {
    document.querySelectorAll('[data-bnet]').forEach(function (a) {
      var s = a.querySelector('span'); if (!a.dataset.out) a.dataset.out = s.textContent;
      s.textContent = B.token() ? a.dataset.in : a.dataset.out;
    });
  }
  document.querySelectorAll('[data-bnet]').forEach(function (a) {
    a.addEventListener('click', function (e) { if (!B.token() && !e.ctrlKey && !e.metaKey && window.crypto && crypto.subtle) { e.preventDefault(); B.login(a.dataset.page); } });
  });
  // back from Battle.net: #bnet=<ticket> or #bnet_error=<reason>
  B.ready = (async function () {
    var m = /^#(bnet|bnet_error)=([\w-]+)$/.exec(location.hash);
    if (m) {
      history.replaceState(null, '', location.pathname + location.search);
      if (m[1] === 'bnet_error') B.error = m[2];
      else {
        try {
          var r = await fetch(API + '/session', { method: 'POST', body: JSON.stringify({ ticket: m[2], verifier: get(sessionStorage, KEY + '-v') || '' }) });
          if (r.ok) set(localStorage, KEY, (await r.json()).token); else B.error = 'expired';
        } catch (e) { B.error = 'network'; }
        set(sessionStorage, KEY + '-v', null);
      }
    }
    paint();
  })();
})();
