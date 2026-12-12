/* Talent holo matrix (templates/wow_talent_macros.html, macro matrix): the build powers up tier by tier when it scrolls into view, then a reading head visits the
   talents of the build one by one; pointing, focusing or tapping a talent takes the head over. Without this script the panel is complete: lit nodes, first talent read. */
(function () {
  'use strict';
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, GL = '<>/\\|=+*#01';
  document.querySelectorAll('[data-matrix]').forEach(function (tm) {
    var read = tm.querySelector('.tm-read'), nodes = [].slice.call(tm.querySelectorAll('.tm-n')), on = nodes.filter(function (n) { return n.classList.contains('is-on'); });
    if (!read || !on.length) return;
    var el = { img: read.querySelector('img'), m: read.querySelector('.tm-rm'), n: read.querySelector('.tm-rn b'), k: read.querySelector('.tm-rn span'), s: read.querySelector('.tm-rn em'), d: read.querySelector('.tm-rd'), w: read.querySelector('.tm-rw') };
    var cur = null, scr = 0, held = 0, visible = false, timer = 0, i = -1;
    function name(txt) {
      if (reduce) { el.n.textContent = txt; return; }
      var id = ++scr, t0 = performance.now();
      (function tick(now) {
        if (id !== scr) return;
        var p = Math.min(1, (now - t0) / 320), k = Math.floor(p * txt.length), s = txt.slice(0, k);
        for (var j = k; j < txt.length; j++) s += txt[j] === ' ' ? ' ' : GL[(Math.random() * GL.length) | 0];
        el.n.textContent = s;
        if (p < 1) requestAnimationFrame(tick);
      })(t0);
    }
    function show(n) {
      if (n === cur) return;
      if (cur) cur.classList.remove('is-read');
      cur = n; n.classList.add('is-read');
      var a = function (k) { return n.getAttribute('data-' + k) || ''; }, ic = n.querySelector('img');
      if (el.img && ic) el.img.src = ic.src;
      name(a('n')); el.m.textContent = a('m'); el.k.textContent = a('k'); el.s.textContent = a('s');
      read.classList.toggle('is-off', !n.classList.contains('is-on'));
      el.d.textContent = '';
      if (a('d')) { var b = document.createElement('i'); b.textContent = a('a'); el.d.appendChild(b); el.d.appendChild(document.createTextNode(' ' + a('d'))); }
      if (a('sid')) { el.w.hidden = false; el.w.href = 'https://www.wowhead.com/forever/spell=' + a('sid'); } else el.w.hidden = true;
    }
    nodes.forEach(function (n) {
      n.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { held = performance.now() + 9000; show(n); } });
      ['focus', 'click'].forEach(function (ev) { n.addEventListener(ev, function () { held = performance.now() + 20000; show(n); }); });
    });
    read.addEventListener('pointerenter', function () { held = Infinity; });
    read.addEventListener('pointerleave', function () { held = performance.now() + 3000; });
    if (reduce || !('IntersectionObserver' in window)) return;
    tm.classList.add('is-wait');
    var step = function () {
      if (!visible || document.hidden || performance.now() < held) return;
      i = (i + 1) % on.length; show(on[i]);
    };
    new IntersectionObserver(function (es) {
      visible = es[es.length - 1].isIntersecting;
      tm.classList.toggle('is-live', visible);
      if (visible && tm.classList.contains('is-wait')) { tm.classList.remove('is-wait'); held = performance.now() + 4200; }
      clearInterval(timer);
      if (visible) timer = setInterval(step, 3200);
    }, { threshold: 0.15 }).observe(tm);
  });
})();
