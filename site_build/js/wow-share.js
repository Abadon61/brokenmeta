(function () {
  'use strict';
  // Deletes data sent from the addon with its deletion code (DELETE /v1/submission on wow-worker).
  // Uploads were closed on 2026-12-19: the file reader and the send button are gone.
  var form = document.getElementById('shForm');
  if (!form) return;
  var T = JSON.parse(document.getElementById('shI18n').textContent);
  var input = document.getElementById('shDeleteCode'), btn = document.getElementById('shDelete'),
      out = document.getElementById('shDeleteStatus'), saved = document.getElementById('shSaved'),
      list = document.getElementById('shSavedList');
  var CODES_KEY = 'bm-share-codes';   // codes this browser kept when it sent data

  function codes() {
    try {
      var l = JSON.parse(localStorage.getItem(CODES_KEY) || '[]');
      return Array.isArray(l) ? l.filter(function (e) { return e && /^[0-9a-f]{32}$/.test(e.code); }) : [];
    } catch (e) { return []; }
  }
  function forget(code) {
    var left = codes().filter(function (e) { return e.code !== code; });
    try {
      if (left.length) localStorage.setItem(CODES_KEY, JSON.stringify(left));
      else localStorage.removeItem(CODES_KEY);
    } catch (e) {}
    draw();
  }
  function draw() {
    var l = codes();
    saved.hidden = !l.length;
    list.textContent = '';
    l.forEach(function (e) {
      var b = document.createElement('button'), d = new Date(e.at);
      b.type = 'button';
      b.className = 'ms-btn';
      b.textContent = (isNaN(d) ? '' : d.toLocaleDateString(document.documentElement.lang) + ' · ') + e.code.slice(0, 8) + '…';
      b.addEventListener('click', function () { input.value = e.code; out.textContent = ''; btn.focus(); });
      list.appendChild(b);
    });
  }

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var code = input.value.trim().toLowerCase();
    if (!/^[0-9a-f]{32}$/.test(code)) { out.textContent = T.del_bad; return; }
    btn.disabled = true;
    out.textContent = T.sending;
    fetch(window.BM_WOW_API + '/v1/submission', {
      method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: code })
    }).then(function (r) { return r.json(); })
      .then(function (j) {
        out.textContent = j.ok ? T.del_ok : (j.error === 'not_found' ? T.del_notfound : T.err_server);
        if (j.ok) input.value = '';
        if (j.ok || j.error === 'not_found') forget(code);
      })
      .catch(function () { out.textContent = T.err_network; })
      .then(function () { btn.disabled = false; });
  });
  draw();
})();
