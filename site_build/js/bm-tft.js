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

  // TFT home: the 3D board tilts slightly with the pointer (desktop only)
  var arena = document.querySelector('.ho-grid');
  if (arena && !reduce && window.matchMedia('(hover: hover)').matches) {
    var host = arena.closest('.ho'), raf = 0, tx = 0, ty = 0;
    host.addEventListener('pointermove', function (e) {
      var r = arena.getBoundingClientRect();
      tx = ((e.clientX - r.left) / r.width - .5) * 6; ty = ((e.clientY - r.top) / r.height - .5) * -4;
      if (!raf) raf = requestAnimationFrame(function () { raf = 0; arena.style.setProperty('--rx', ty.toFixed(1) + 'deg'); arena.style.setProperty('--ry', tx.toFixed(1) + 'deg'); });
    });
    host.addEventListener('pointerleave', function () { arena.style.removeProperty('--rx'); arena.style.removeProperty('--ry'); });
  }

  // comp sheet: each .tc-panel becomes a tab. A click swaps the content in place: the page does not scroll, the panel slides in
  // from the side of the clicked tab. When the bar is already stuck under the header, the new panel starts right below it.
  var box = document.querySelector('.tc-panels'), panels = box ? Array.prototype.slice.call(box.querySelectorAll('.tc-panel')) : [];
  if (panels.length > 1) {
    var bar = document.createElement('div'), tabs = [], cur = 0;
    bar.className = 'tc-tabs'; bar.setAttribute('role', 'tablist');
    var pick = function (i, focus) {
      if (i === cur) return;
      var stuck = box.getBoundingClientRect().top < bar.getBoundingClientRect().bottom - 2, old = cur;
      cur = i;
      tabs.forEach(function (b, k) { b.setAttribute('aria-selected', k === i); b.tabIndex = k === i ? 0 : -1; panels[k].hidden = k !== i; panels[k].classList.remove('is-in'); });
      panels[i].style.setProperty('--dir', i > old ? 1 : -1);
      panels[i].classList.add('is-in');
      bar.scrollLeft = tabs[i].offsetLeft - (bar.clientWidth - tabs[i].offsetWidth) / 2;
      if (stuck) window.scrollTo({ top: window.scrollY + box.getBoundingClientRect().top - bar.getBoundingClientRect().bottom, behavior: 'instant' });
      window.dispatchEvent(new Event('scroll'));      // the arena dims behind a text tab
      if (focus) tabs[i].focus({ preventScroll: true });
    };
    var fromHash = function () { panels.forEach(function (p, i) { if (p.id === 'p-' + location.hash.slice(1)) pick(i); }); };
    panels.forEach(function (p, i) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = p.getAttribute('data-tab'); b.id = 't-' + p.id.slice(2);
      b.setAttribute('role', 'tab'); b.setAttribute('aria-controls', p.id); b.setAttribute('aria-selected', i === 0); b.tabIndex = i ? -1 : 0;
      p.setAttribute('role', 'tabpanel'); p.setAttribute('aria-labelledby', b.id); p.hidden = i > 0;
      b.addEventListener('click', function () { pick(i); history.replaceState(null, '', '#' + p.id.slice(2)); });
      tabs.push(b); bar.appendChild(b);
    });
    bar.addEventListener('keydown', function (e) {
      var n = { ArrowRight: cur + 1, ArrowLeft: cur - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (n === undefined) return;
      e.preventDefault(); pick((n + tabs.length) % tabs.length, true);
    });
    box.parentNode.insertBefore(bar, box); box.classList.add('is-tabbed');
    fromHash(); window.addEventListener('hashchange', fromHash);
  }

  // every TFT page: the fixed arena darkens as the page header leaves the screen, so the texts stay readable
  var veil = document.querySelector('.tc-arena'), stage = document.querySelector('.tc-stage, .ho, .ph, .page-h1');
  if (veil && stage) {
    var base = stage.matches('.ph, .page-h1') ? .85 : 0;      // list pages: text from the top, so the arena stays dark
    var vraf = 0, dim = function () {
      vraf = 0;
      var start = stage.offsetHeight * .25, span = stage.offsetHeight * .6;
      veil.style.setProperty('--dim', Math.max(cur ? .7 : base, Math.min(1, (window.scrollY - start) / span)).toFixed(2));
    };
    window.addEventListener('scroll', function () { if (!vraf) vraf = requestAnimationFrame(dim); }, { passive: true });
    dim();
  }

  // comp sheet: the arena behind the board drifts a few pixels against the pointer (desktop only)
  var ground = document.querySelector('.tc-arena i');
  if (ground && !reduce && window.matchMedia('(hover: hover)').matches) {
    var gx = 0, graf = 0;
    window.addEventListener('pointermove', function (e) {
      gx = (e.clientX / window.innerWidth - .5) * -20;
      if (!graf) graf = requestAnimationFrame(function () { graf = 0; ground.style.setProperty('--ax', gx.toFixed(1) + 'px'); });
    }, { passive: true });
  }
})();
