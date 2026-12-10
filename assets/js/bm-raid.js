/* Raid pages (2026-12-10): the hero's encounter ring. Boots once (paths draw, nodes light up), then a node
   shows its boss in the centre readout and highlights the boss card below; a card does the same in return.
   Nothing here creates content: every figure is in the server-rendered page. */
(function () {
  var hero = document.getElementById('rrHero');
  var ring = document.getElementById('rrRing');
  if (!hero || !ring) return;
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var lang = document.documentElement.lang || 'fr';
  var nodes = JSON.parse(document.getElementById('rrNodes').textContent);
  var tx = JSON.parse(document.getElementById('rrTx').textContent);
  var read = ring.querySelector('.rr-read');
  var K = document.getElementById('rrReadK'), V = document.getElementById('rrReadV'), S = document.getElementById('rrReadS');
  var gs = Array.prototype.slice.call(ring.querySelectorAll('.rr-node'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.rr-boss'));
  var pct = function (p) { return (lang === 'fr' ? p.toFixed(1).replace('.', ',') : p.toFixed(1)) + ' %'; };

  var start = function () { hero.classList.add('is-in'); ring.classList.add('is-on'); };
  var img = hero.querySelector('.rr-hero-img');
  if (reduce) start();
  else if (img) {
    var m = /url\(['"]?([^'")]+)/.exec(img.style.backgroundImage);
    var pre = new Image(); var done = false;
    var go = function () { if (!done) { done = true; requestAnimationFrame(start); } };
    pre.onload = go; pre.onerror = go; setTimeout(go, 1200);
    if (m) pre.src = m[1]; else go();
  } else requestAnimationFrame(start);

  var cur = -1;
  var show = function (i) {
    if (i === cur) return;
    cur = i;
    gs.forEach(function (g, j) { g.classList.toggle('is-on', j === i); });
    cards.forEach(function (c, j) { c.classList.toggle('is-hl', j === i); });
    if (i < 0) { K.textContent = tx.k; V.textContent = tx.v; S.textContent = tx.s; }
    else {
      var n = nodes[i];
      K.textContent = tx.boss + ' ' + (n.i < 10 ? '0' : '') + n.i;
      V.textContent = n.locked && !n.n ? '—' : n.n;
      S.textContent = n.name + ' · ' + (n.locked ? tx.locked : n.n ? (n.n > 1 ? tx.items : tx.item) + (n.top ? ' · ' + tx.drop + ' ' + pct(n.top) : '') : tx.none);
    }
    if (!reduce) { read.classList.remove('is-swap'); void read.offsetWidth; read.classList.add('is-swap'); }
  };
  gs.forEach(function (g, i) {
    g.addEventListener('pointerenter', function () { show(i); });
    g.addEventListener('click', function () {
      var c = document.getElementById('boss-' + (i + 1));
      if (c) c.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
    });
  });
  ring.addEventListener('pointerleave', function () { show(-1); });
  cards.forEach(function (c, i) {
    c.addEventListener('pointerenter', function () { gs.forEach(function (g, j) { g.classList.toggle('is-on', j === i); }); });
    c.addEventListener('pointerleave', function () { gs.forEach(function (g) { g.classList.remove('is-on'); }); });
  });

  // hero figures count up once, when the page opens
  if (!reduce) Array.prototype.slice.call(hero.querySelectorAll('[data-to]')).forEach(function (el, k) {
    var end = +el.getAttribute('data-to'), t0 = null;
    if (!end) return;
    el.textContent = '0';
    var tick = function (t) {
      if (t0 === null) t0 = t + 250 + k * 90;
      var p = Math.max(0, Math.min(1, (t - t0) / 900));
      el.textContent = Math.round(end * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
})();
