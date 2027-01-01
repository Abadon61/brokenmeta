/* Tier list (/wow-forever/tier-list/): the stage shows one spec at a time (3D outfit of its class, DPS, tier, gap to #1); the rail
   picks the spec, dragging turns the model. Also the style filter of the ranking. The page is complete without this script. */
(function () {
  'use strict';
  var stage = document.getElementById('tlStage');
  if (!stage) return;
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, en = document.documentElement.lang === 'en', loc = en ? 'en-US' : 'fr-FR';
  var fmt = function (n) { return Math.round(n).toLocaleString(loc).replace(/\u202f/g, ' '); };
  var root = stage.getAttribute('data-root'), ver = stage.getAttribute('data-v');
  var model = document.getElementById('tlModel'), fig = model.querySelector('.tlx-fig'), img = fig.querySelector('img'), vid = fig.querySelector('video');
  var btns = [].slice.call(stage.querySelectorAll('.tlx-rail button')), best = +btns[0].getAttribute('data-dps'), cur = '', count = 0, seen = true, blobs = {};
  var K = {}; [].forEach.call(stage.querySelectorAll('[data-k]'), function (e) { K[e.getAttribute('data-k')] = e; });
  var src = function (turn, ext) { return root + 'assets/video/tierlist/' + turn + '.' + ext + '?v=' + ver; };
  var play = function () { if (!reduce && seen && !document.hidden && vid.src) { vid.playbackRate = 0.6; var p = vid.play(); if (p) p.catch(function () {}); } };

  function dps(to) {
    var from = count, t0 = performance.now();
    if (reduce) { K.dps.textContent = fmt(to); count = to; return; }
    (function tick(t) {
      var p = Math.min(1, Math.max(0, (t - t0) / 700)); count = from + (to - from) * (1 - Math.pow(1 - p, 4));
      K.dps.textContent = fmt(count); if (p < 1 && target === to) requestAnimationFrame(tick);
    })(t0);
  }
  var target = best; count = best;

  function show(b, i) {
    var g = function (k) { return b.getAttribute('data-' + k); }, v = +g('dps');
    btns.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    stage.style.setProperty('--cc', g('c'));
    K.n.textContent = i + 1; K.spec.textContent = g('spec'); K.cls.textContent = g('cls');
    K.tier.textContent = g('tier'); K.tier.setAttribute('data-tier', g('tier'));
    K.gap.textContent = i ? '\u2212' + fmt(best - v) + ' DPS (\u2212' + ((1 - v / best) * 100).toLocaleString(loc, { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + (en ? '%)' : ' %)') : (en ? 'Reference' : 'R\u00e9f\u00e9rence');
    K.build.href = root + g('build'); K.guide.href = root + g('guide'); K.sim.href = root + 'wow-forever/simulateur-dps/?spec=' + g('id');
    target = v; dps(v); load(g('turn'), g('cls'));
  }
  function load(turn, cls) {
    if (turn === cur) return;
    var first = !cur; cur = turn;
    fig.classList.remove('is-live');
    if (!first) {
      img.src = src(turn, 'webp'); img.alt = (en ? 'Tier 1 outfit: ' : 'Tenue T1 de la classe ') + cls;
      model.classList.remove('is-in'); void model.offsetWidth; model.classList.add('is-in');
    }
    if (reduce) return;
    // whole loop in memory (about 0.5 MB): turning by hand jumps anywhere at once, whatever the server does with partial requests
    (blobs[turn] = blobs[turn] || fetch(src(turn, 'mp4')).then(function (r) { if (!r.ok) throw 0; return r.blob(); }).then(URL.createObjectURL))
      .then(function (u) { if (cur === turn) { vid.src = u; play(); } }, function () { delete blobs[turn]; });
    vid.pause(); vid.removeAttribute('src');
  }
  vid.addEventListener('playing', function () { fig.classList.add('is-live'); });
  btns.forEach(function (b, i) {
    b.addEventListener('click', function () { show(b, i); });
    b.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0, n = btns[i + d];
      if (d && n) { e.preventDefault(); n.focus(); n.click(); }
    });
  });

  /* drag to turn: one full turn of the loop for the width of the stage */
  var drag = null;
  model.addEventListener('pointerdown', function (e) {
    if (reduce || !vid.duration || e.button) return;
    drag = { x: e.clientX, t: vid.currentTime }; vid.pause(); model.setPointerCapture(e.pointerId); model.classList.add('is-drag');
  });
  model.addEventListener('pointermove', function (e) {
    if (!drag || vid.seeking) return;
    var d = vid.duration, t = (drag.t + (e.clientX - drag.x) / model.clientWidth * d) % d; vid.currentTime = t < 0 ? t + d : t;
  });
  var drop = function () { if (drag) { drag = null; model.classList.remove('is-drag'); play(); } };
  model.addEventListener('pointerup', drop); model.addEventListener('pointercancel', drop);

  /* motes rising from the pad, in the class colour; stops off screen */
  var cv = model.querySelector('canvas'), cx = cv.getContext('2d'), W, H, D = Math.min(devicePixelRatio || 1, 2), P = [];
  for (var i = 0; i < (innerWidth < 700 ? 22 : 46); i++) P.push([Math.random(), Math.random(), 0.25 + Math.random() * 0.75, Math.random() * 6.28]);
  var size = function () { W = cv.width = cv.clientWidth * D; H = cv.height = cv.clientHeight * D; };
  size(); addEventListener('resize', size);
  var raf = 0, last = 0;
  function frame(t) {
    raf = 0; if (!seen || document.hidden) return;
    var dt = Math.min(50, t - last) / 1000; last = t;
    cx.clearRect(0, 0, W, H); cx.fillStyle = getComputedStyle(stage).getPropertyValue('--cc') || '#8a6cff';
    P.forEach(function (p) {
      p[1] -= dt * 0.07 * p[2]; if (p[1] < 0) { p[1] = 1; p[0] = Math.random(); }
      cx.globalAlpha = Math.sin(Math.PI * p[1]) * 0.75 * p[2];
      var s = (1 + p[2] * 1.6) * D; cx.fillRect((0.12 + p[0] * 0.76 + Math.sin(t / 1700 + p[3]) * 0.012) * W, p[1] * H * 0.94, s, s);
    });
    raf = requestAnimationFrame(frame);
  }
  var wake = function () { if (!seen || document.hidden) { vid.pause(); return; } if (!drag) play(); if (!reduce && !raf) raf = requestAnimationFrame(frame); };
  new IntersectionObserver(function (es) { seen = es[0].isIntersecting; wake(); }).observe(model);
  document.addEventListener('visibilitychange', wake);
  cur = ''; load(btns[0].getAttribute('data-turn'), btns[0].getAttribute('data-cls'));

  /* style filter of the ranking; the ranks stay those of the full list */
  var box = document.getElementById('tlFilters'), tiers = [].slice.call(document.querySelectorAll('#dps .tlx-tier'));
  if (box) {
    box.hidden = false;
    box.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      var f = b.getAttribute('data-f');
      [].forEach.call(box.children, function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      tiers.forEach(function (t) {
        var n = 0; [].forEach.call(t.querySelectorAll('.tlx-row'), function (r) { var ok = !f || r.getAttribute('data-style') === f; r.hidden = !ok; n += ok; });
        t.hidden = !n;
      });
    });
  }
  /* bars charge when a tier arrives */
  if (!reduce) {
    document.documentElement.classList.add('tlx-js');
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }); }, { rootMargin: '0px 0px -8% 0px' });
    [].forEach.call(document.querySelectorAll('.tlx-rows'), function (r) { io.observe(r); });
  }
})();
