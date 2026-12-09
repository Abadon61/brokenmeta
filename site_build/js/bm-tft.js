/* bm-tft.js — animations du thème TFT "table de guerre". Tout est déjà rendu côté serveur ; ce script ne fait que
   déclencher les révélations (cadrans, bandes de tier, barres des lignes, plateau hex) et compter les chiffres. */
(function () {
  'use strict';
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  var root = document.documentElement;

  function observe(sel, cls, opts) {
    var els = document.querySelectorAll(sel);
    if (!els.length) return;
    if (!('IntersectionObserver' in window) || reduce) { els.forEach(function (e) { e.classList.add(cls); }); return; }
    var io = new IntersectionObserver(function (ents) {
      ents.forEach(function (en) {
        if (!en.isIntersecting) return;
        en.target.classList.add(cls);
        io.unobserve(en.target);
      });
    }, opts || { threshold: .25 });
    els.forEach(function (e) { io.observe(e); });
  }

  // index each hex-board unit so they pop in one after the other
  document.querySelectorAll('.tx-hexboard .unit-cell').forEach(function (c, i) { c.style.setProperty('--k', i); });

  observe('.tx-dial', 'tx-in', { threshold: .4 });
  observe('.tx-band', 'tx-in', { threshold: .6 });
  observe('.tx-hexboard', 'tx-in', { threshold: .15 });
  observe('.comp-row', 'tx-in', { threshold: .2, rootMargin: '0px 0px -4% 0px' });

  // count-up for the hero figures
  if (!reduce) {
    document.querySelectorAll('.th-stats b.nums').forEach(function (b) {
      var raw = b.textContent.trim(), n = parseInt(raw.replace(/\D/g, ''), 10);
      if (!n || n < 2) return;
      var sep = /\s| | /.test(raw) ? ' ' : (raw.indexOf(',') > -1 ? ',' : '');
      var t0 = null, dur = 1100;
      function fmt(v) { var s = String(v); return sep ? s.replace(/\B(?=(\d{3})+(?!\d))/g, sep) : s; }
      function step(ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / dur), e = 1 - Math.pow(1 - p, 3);
        b.textContent = fmt(Math.round(n * e));
        if (p < 1) requestAnimationFrame(step); else b.textContent = raw;
      }
      requestAnimationFrame(step);
    });
  }

  // war table: slight 3D tilt following the pointer (desktop only)
  var arena = document.querySelector('.tx-arena');
  if (arena && !reduce && window.matchMedia('(hover: hover)').matches) {
    var host = arena.closest('.tx-table'), raf = 0, tx = 0, ty = 0;
    host.addEventListener('pointermove', function (e) {
      var r = arena.getBoundingClientRect();
      tx = ((e.clientX - r.left) / r.width - .5) * 8; ty = ((e.clientY - r.top) / r.height - .5) * -6;
      if (!raf) raf = requestAnimationFrame(function () { raf = 0; arena.style.transform = 'rotateX(' + (14 + ty) + 'deg) rotateY(' + tx + 'deg)'; });
    });
    host.addEventListener('pointerleave', function () { arena.style.transform = ''; });
  }
})();
