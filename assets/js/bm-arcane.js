/* BrokenMeta "arcane" theme: the background grid, reveals, the home page's simulation core and leaderboard,
   the spec guide's storm dial. Every block is optional (it runs only when its element is on the page) and the
   pages are complete without it: numbers, rankings and links are all server-rendered. */
(function () {
  'use strict';
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, fine = matchMedia('(pointer: fine)').matches;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var lang = document.documentElement.lang === 'en' ? 'en-US' : 'fr-FR';
  var fmt = function (n) { return Math.round(n).toLocaleString(lang).replace(/ /g, ' '); };   // the display font has no narrow no-break space
  var data = function (id) { var el = document.getElementById(id); return el ? JSON.parse(el.textContent) : null; };
  var DPR = Math.min(window.devicePixelRatio || 1, 2);
  var hexRgb = function (h) { var n = parseInt(String(h).replace('#', ''), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  var lighten = function (c, t) { return c.map(function (x) { return Math.round(x + (255 - x) * t); }); };

  /* ---------- grid that lights up around the pointer ---------- */
  if (fine && !reduce) addEventListener('pointermove', function (e) {
    document.documentElement.style.setProperty('--mx', e.clientX + 'px');
    document.documentElement.style.setProperty('--my', e.clientY + 'px');
  }, { passive: true });

  /* ---------- class menu: hover (mouse) or tap opens a class's specs; Escape / outside click closes ---------- */
  var menu = $('#axc');
  if (menu) {
    var items = $$('.axc-cls', menu), openT = 0, closeT = 0, hoverAt = 0;
    var show = function (li) {
      items.forEach(function (x) { var on = x === li; x.classList.toggle('open', on); $('.axc-btn', x).setAttribute('aria-expanded', on ? 'true' : 'false'); });
    };
    menu.classList.add('is-js');
    items.forEach(function (li) {
      var btn = $('.axc-btn', li);
      btn.addEventListener('pointerenter', function (e) {
        if (e.pointerType !== 'mouse') return;
        clearTimeout(openT); openT = setTimeout(function () { show(li); hoverAt = Date.now(); }, 90);
      });
      btn.addEventListener('click', function () {
        clearTimeout(openT);
        show(li.classList.contains('open') && Date.now() - hoverAt > 500 ? null : li);
      });
    });
    menu.addEventListener('pointerenter', function () { clearTimeout(closeT); });
    menu.addEventListener('pointerleave', function (e) {
      if (e.pointerType !== 'mouse') return;
      clearTimeout(openT); closeT = setTimeout(function () { show(null); }, 280);
    });
    menu.addEventListener('focusout', function (e) { if (e.relatedTarget && !menu.contains(e.relatedTarget)) show(null); });
    document.addEventListener('click', function (e) { if (!menu.contains(e.target)) show(null); });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var cur = $('.axc-cls.open', menu);
      if (cur) { show(null); $('.axc-btn', cur).focus(); }
    });
  }

  /* ---------- reveals: hidden only once this script runs (html.ax-js), so no-JS keeps everything visible ---------- */
  if (!reduce && 'IntersectionObserver' in window) {
    document.documentElement.classList.add('ax-js');
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0.08 });
    $$('[data-reveal]').forEach(function (el, i) { el.style.setProperty('--d', (i % 4) * 70 + 'ms'); io.observe(el); });
  }

  function countUp(el, delay) {
    var end = +el.getAttribute('data-to');
    if (reduce) { el.textContent = fmt(end); return; }
    var t0 = performance.now() + (delay || 0);
    (function tick(n) {
      var p = Math.max(0, Math.min(1, (n - t0) / 1400)), e = 1 - Math.pow(1 - p, 4);
      el.textContent = fmt(end * e);
      if (p < 1) requestAnimationFrame(tick);
    })(performance.now());
  }

  /* one animation loop per canvas, paused when off screen or the tab is hidden */
  function loop(canvas, draw) {
    if (reduce) { draw(0); return; }
    var visible = true;
    new IntersectionObserver(function (es) { visible = es[0].isIntersecting; }).observe(canvas);
    (function frame(t) { if (visible && !document.hidden) draw(t || performance.now()); requestAnimationFrame(frame); })();
  }

  function pointerOn(canvas) {
    var m = { x: -1e4, y: -1e4 };
    addEventListener('pointermove', function (e) {
      var r = canvas.getBoundingClientRect(); m.x = (e.clientX - r.left) * DPR; m.y = (e.clientY - r.top) * DPR;
    }, { passive: true });
    return m;
  }

  /* ---------- home: the simulation core (particle orb + live readout of the ranking) ---------- */
  var orb = $('#axOrb'), specs = data('axSpecs');
  if (orb && specs && specs.length) {
    var ctx = orb.getContext('2d'), W, H, R, pts = [], mouse = pointerOn(orb), rot = 0, pulse = 0;
    // the core takes the class colour of the spec being read: A (front) and V (back) fade towards the target a little every frame
    var core = orb.parentNode, A, V, toA, toV, G = [255, 200, 103];
    var tint = function (s) {
      var c = hexRgb(s[2] || '#5ef2ff');
      toA = lighten(c, 0.2); toV = c.map(function (x) { return x * 0.62; });
      core.style.setProperty('--orb', 'rgb(' + lighten(c, 0.2).join(',') + ')');
    };
    var fade = function (cur, to) { for (var i = 0; i < 3; i++) cur[i] += (to[i] - cur[i]) * 0.045; };
    tint(specs[0]); A = toA.slice(); V = toV.slice();
    var build = function () {
      W = orb.width = orb.clientWidth * DPR; H = orb.height = orb.clientHeight * DPR; R = Math.min(W, H) * 0.28;
      var N = innerWidth < 700 ? 700 : 1600; pts = [];
      for (var i = 0; i < N; i++) {
        var y = 1 - (i / (N - 1)) * 2, r = Math.sqrt(1 - y * y), th = i * 2.39996323;
        pts.push([Math.cos(th) * r, y, Math.sin(th) * r, Math.random()]);
      }
    };
    build();
    addEventListener('resize', function () { build(); if (reduce) draw(0); });

    var dpsEl = $('#axLiveDps'), specEl = $('#axLiveSpec'), tEl = $('#axSimT'), bar = $('#axTimeBar'), iter = $('#axIter');
    var idx = 0, start = performance.now(), SIM = 2600;
    var sim = function (now) {
      var p = Math.min(1, (now - start) / SIM), s = specs[idx % specs.length], e = 1 - Math.pow(1 - p, 3);
      dpsEl.textContent = fmt(s[1] * e + (p < 1 ? (Math.random() - 0.5) * 60 * (1 - p) : 0));
      specEl.textContent = s[0]; tEl.textContent = (180 * p).toFixed(0); bar.style.transform = 'scaleX(' + p + ')';
      iter.textContent = (idx % specs.length) + 1;
      if (p >= 1 && now - start > SIM + 1200) { idx++; start = now; pulse = 0.18; tint(specs[idx % specs.length]); }
    };
    var draw = function (t) {
      ctx.clearRect(0, 0, W, H); rot += 0.0022; pulse *= 0.94; fade(A, toA); fade(V, toV);
      var cy = Math.cos(rot), sy = Math.sin(rot), cx = Math.cos(-0.35), sx = Math.sin(-0.35), f = 2.6, T = t / 1000, rad = 120 * DPR;
      for (var i = 0; i < pts.length; i++) {
        var p = pts[i], b = 1 + 0.05 * Math.sin(T * 1.5 + p[1] * 5 + p[3] * 3) + pulse * (0.5 + p[3] * 0.5);
        var x = p[0] * b, y = p[1] * b, z = p[2] * b;
        var x1 = x * cy - z * sy, z1 = x * sy + z * cy, y1 = y * cx - z1 * sx, z2 = y * sx + z1 * cx;
        var s = f / (f + z2), X = W / 2 + x1 * R * s, Y = H / 2 + y1 * R * s;
        var dx = X - mouse.x, dy = Y - mouse.y, d = Math.hypot(dx, dy);
        if (d < rad && d > 0) { var k = Math.pow(1 - d / rad, 2) * 30 * DPR; X += dx / d * k; Y += dy / d * k; }
        var depth = (z2 + 1) / 2, gold = pulse > 0.05 && p[3] > 0.85 && idx % specs.length === 0;   // gold = rank 1 only
        var col = gold ? G : [A[0] + (V[0] - A[0]) * depth, A[1] + (V[1] - A[1]) * depth, A[2] + (V[2] - A[2]) * depth];
        var sz = (2 - depth * 1.1) * DPR * s;
        ctx.fillStyle = 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' + (col[2] | 0) + ',' + ((1 - depth) * 0.85 + 0.06).toFixed(3) + ')';
        ctx.fillRect(X, Y, sz, sz);
      }
      if (!reduce) sim(performance.now());
    };
    loop(orb, draw);
  }

  /* ---------- home: leaderboard (all / melee / ranged / tanks), podium = the first three visible ---------- */
  var lb = $('#axRank');
  if (lb) {
    var lists = $$('.ax-lb', lb), buttons = $$('.ax-filters button', lb);
    var apply = function (f) {
      var tank = f === 'tank';
      lists.forEach(function (l) { l.hidden = (l.getAttribute('data-panel') === 'tank') !== tank; });
      var list = lists.filter(function (l) { return !l.hidden; })[0];
      if (!list) return;
      var n = 0, top = 0;
      $$('.ax-it', list).forEach(function (it) {
        var show = f === 'all' || tank || it.getAttribute('data-range') === f;
        it.hidden = !show; it.classList.remove('p1', 'p2', 'p3', 'is-row');
        if (!show) return;
        var v = +it.getAttribute('data-v');
        if (!n) top = v;
        n++;
        it.classList.add(n <= 3 ? 'p' + n : 'is-row');
        $('.ax-gap', it).textContent = n === 1 ? (lang === 'fr-FR' ? 'Référence' : 'Reference') : '−' + fmt(top - v) + ' · −' + ((top - v) / top * 100).toLocaleString(lang, { maximumFractionDigits: 1 }) + (lang === 'fr-FR' ? ' %' : '%');
      });
    };
    var play = function () {
      lb.classList.add('in');
      $$('.ax-lb:not([hidden]) .ax-it:not([hidden]) [data-to]', lb).forEach(function (el, i) { countUp(el, 150 + i * 40); });
    };
    buttons.forEach(function (b) {
      b.addEventListener('click', function () {
        buttons.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
        lb.classList.remove('in'); apply(b.getAttribute('data-f')); void lb.offsetWidth; play();
      });
    });
    if (!reduce) {
      new IntersectionObserver(function (es, o) { if (es[0].isIntersecting) { play(); o.disconnect(); } }, { threshold: 0.05 }).observe(lb);
    }
  }

  /* ---------- spec guide: ranking dial + arcs in the class colour ---------- */
  var dial = $('#axDial'), info = data('axDialData');
  if (dial && info) {
    var cc = lighten(hexRgb(info.color), 0.3), rgb = cc.join(',');
    var segs = $('#axSegs'), N = info.values ? info.values.length : 0, rankEl = $('#axRk', dial), valEl = $('#axVal', dial);
    if (segs && N) {
      var C = 300, R0 = 258, gap = (N > 12 ? 2.2 : 3.4) * Math.PI / 180, hi = info.values[0], lo = info.values[N - 1], html = '';
      for (var i = 0; i < N; i++) {
        var a0 = -Math.PI / 2 + (i / N) * Math.PI * 2 + gap, a1 = -Math.PI / 2 + ((i + 1) / N) * Math.PI * 2 - gap;
        var r = R0 - (hi > lo ? (hi - info.values[i]) / (hi - lo) : 0) * 26;      // weaker specs sit slightly inward
        html += '<path class="ax-seg" d="M' + (C + r * Math.cos(a0)).toFixed(1) + ' ' + (C + r * Math.sin(a0)).toFixed(1) + ' A' + r + ' ' + r + ' 0 0 1 ' + (C + r * Math.cos(a1)).toFixed(1) + ' ' + (C + r * Math.sin(a1)).toFixed(1) + '"/>';
      }
      segs.innerHTML = html;
      var els = $$('.ax-seg', segs), t0 = performance.now(), D = reduce ? 0 : 1600;
      (function tick(n) {
        var p = D ? Math.min(1, (n - t0) / D) : 1, e = 1 - Math.pow(1 - p, 3), k = Math.round(e * N);
        els.forEach(function (s, j) {
          s.classList.toggle('on', j < k); s.classList.toggle('top', j === 0 && k > 0); s.classList.toggle('me', j === info.pos - 1 && p >= 1);
        });
        rankEl.textContent = Math.max(1, Math.round(1 + e * (info.pos - 1)));
        valEl.textContent = fmt(info.values[info.pos - 1] * e);
        if (p < 1) requestAnimationFrame(tick);
      })(t0);
    }
    var cv = $('#axSparks', dial), c2 = cv.getContext('2d'), w, h, bolts = [], next = 0, flash = 0, m = pointerOn(cv);
    var size = function () { w = cv.width = cv.clientWidth * DPR; h = cv.height = cv.clientHeight * DPR; };
    size(); addEventListener('resize', size);
    var bolt = function (x0, y0, x1, y1) {
      var p = [[x0, y0], [x1, y1]];
      for (var d = 0; d < 6; d++) {
        var np = [];
        for (var i = 0; i < p.length - 1; i++) {
          var ax = p[i][0], ay = p[i][1], bx = p[i + 1][0], by = p[i + 1][1], len = Math.hypot(bx - ax, by - ay) || 1, off = (Math.random() - 0.5) * len * 0.35;
          np.push(p[i], [(ax + bx) / 2 - (by - ay) / len * off, (ay + by) / 2 + (bx - ax) / len * off]);
        }
        np.push(p[p.length - 1]); p = np;
      }
      return p;
    };
    loop(cv, function (t) {
      c2.clearRect(0, 0, w, h);
      var g = c2.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w * 0.36);
      g.addColorStop(0, 'rgba(' + rgb + ',' + (0.10 + 0.05 * Math.sin(t / 900) + flash * 0.12) + ')'); g.addColorStop(1, 'rgba(0,0,0,0)');
      c2.fillStyle = g; c2.fillRect(0, 0, w, h); flash *= 0.9;
      if (reduce) return;
      if (t > next) {
        var s = w / 600, target = N ? -Math.PI / 2 + ((info.pos - 0.5) / N) * Math.PI * 2 : Math.random() * Math.PI * 2;
        var inside = m.x > 0 && m.x < w && m.y > 0 && m.y < h && Math.random() < 0.6, a = Math.random() * Math.PI * 2;
        bolts.push({ p: bolt(w / 2 + Math.cos(a) * 120 * s, h / 2 + Math.sin(a) * 120 * s, inside ? m.x : w / 2 + Math.cos(target) * 240 * s, inside ? m.y : h / 2 + Math.sin(target) * 240 * s), life: 1 });
        flash = 1; next = t + 900 + Math.random() * 1800;
      }
      bolts = bolts.filter(function (b) { return (b.life -= 0.045) > 0; });
      bolts.forEach(function (b) {
        [[6 * DPR, 0.12], [2 * DPR, 0.5], [0.9 * DPR, 1]].forEach(function (l) {
          c2.strokeStyle = l[1] === 1 ? 'rgba(235,245,255,' + b.life + ')' : 'rgba(' + rgb + ',' + l[1] * b.life + ')';
          c2.lineWidth = l[0]; c2.lineJoin = 'round'; c2.beginPath();
          b.p.forEach(function (q, i) { if (i) c2.lineTo(q[0], q[1]); else c2.moveTo(q[0], q[1]); });
          c2.stroke();
        });
      });
    });
  }

  /* ---------- spec guide: graphs load when they scroll into view ---------- */
  if (!reduce && 'IntersectionObserver' in window) {
    var gio = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('gx-in'); gio.unobserve(e.target); } });
    }, { threshold: 0.2 });
    $$('.axg .rx, .axg .bn, .axg .duo-bars, .axg .duo-t, .axg .wsr-proof').forEach(function (el) { el.classList.add('gx'); gio.observe(el); });
  }
  /* reactor: pointing a ring or its name reads it in the centre */
  $$('.axg .rx').forEach(function (rx) {
    var arcs = $$('.rx-arc', rx), btns = $$('.rx-list button', rx), big = $('.rx-read b', rx), name = $('.rx-read span', rx);
    var pick = function (i) {
      var b = btns[i === null ? 0 : i];
      big.textContent = b.getAttribute('data-v'); name.textContent = b.getAttribute('data-n');
      arcs.forEach(function (a) { a.classList.toggle('is-dim', i !== null && +a.getAttribute('data-i') !== i); });
      btns.forEach(function (x, j) { x.classList.toggle('is-on', j === i); });
    };
    btns.forEach(function (b, i) {
      ['pointerenter', 'focus', 'click'].forEach(function (ev) { b.addEventListener(ev, function () { pick(i); }); });
    });
    arcs.forEach(function (a) { a.addEventListener('pointerenter', function () { pick(+a.getAttribute('data-i')); }); });
    rx.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') pick(null); });
  });

  /* injection bench: the slider adds points of every stat; a column reads the character sheet total, the DPS between its two nearest measures and what is left
     before the cap; it sweeps up once when first seen */
  $$('.axg .bn').forEach(function (bn) {
    var input = $('input', bn), out = $('output', bn), touched = false, fr = document.documentElement.lang === 'fr';
    var pct = function (v) { var s = (Math.round(v * 10) / 10).toString(); return fr ? s.replace('.', ',') + ' %' : s + '%'; };
    var cols = $$('.bn-col', bn).map(function (li) {
      var n = function (k) { return +li.getAttribute('data-' + k); };
      return { li: li, pts: JSON.parse(li.getAttribute('data-points')), t0: n('t0'), per: n('per'), max: n('tmax'), pct: li.hasAttribute('data-pct'), cap: li.hasAttribute('data-capat') ? n('capat') : null, t: $('.bn-tot', li), b: $('.bn-dps b', li), f: $('.bn-flag b', li) };
    });
    var set = function (x) {
      out.textContent = '+' + Math.round(x);
      cols.forEach(function (c) {
        var p = c.pts, v = p[p.length - 1][1], tot = c.t0 + c.per * x;
        for (var i = 0; i < p.length; i++) if (p[i][0] >= x) { v = i ? p[i - 1][1] + (p[i][1] - p[i - 1][1]) * (x - p[i - 1][0]) / (p[i][0] - p[i - 1][0]) : p[i][1]; break; }
        c.li.style.setProperty('--v', (tot / c.max).toFixed(4));
        c.t.textContent = c.pct ? pct(tot) : fmt(tot);
        c.b.textContent = '+' + fmt(Math.max(0, v));
        if (c.cap !== null) {
          var done = tot >= c.cap - 0.05;
          c.li.classList.toggle('is-cap', done);
          c.f.textContent = done ? bn.getAttribute('data-full') : bn.getAttribute('data-left').replace('{v}', pct(c.cap - tot));
        }
      });
    };
    input.addEventListener('input', function () { touched = true; set(+input.value); });
    set(+input.value);
    if (reduce || !('IntersectionObserver' in window)) return;
    var end = +input.value;
    set(0); input.value = 0;
    new IntersectionObserver(function (es, o) {
      if (!es[0].isIntersecting) return;
      o.disconnect();
      var t0 = performance.now();
      (function tick(n) {
        if (touched) return;
        var p = Math.max(0, Math.min(1, (n - t0) / 1500)), v = end * (1 - Math.pow(1 - p, 3));
        input.value = v; set(v);
        if (p < 1) requestAnimationFrame(tick);
      })(t0);
    }, { threshold: 0.35 }).observe(bn);
  });

  /* ---------- whole site: HUD corners on page headers, blocks arriving on scroll, bars charging, reading progress ---------- */
  $$('.page .gh-hero, .page .th-hero, .page .lh-hero, .page .fiche-header, .page .champ-fiche-header').forEach(function (h) {
    h.classList.add('ax-hud');
    ['tl', 'br'].forEach(function (k) { var c = document.createElement('i'); c.className = 'ax-c ' + k; c.setAttribute('aria-hidden', 'true'); h.appendChild(c); });
  });
  if (!reduce && 'IntersectionObserver' in window) {
    var watch = function (els, cls) {
      var o = new IntersectionObserver(function (es) {
        es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add(cls); o.unobserve(e.target); } });
      }, { threshold: 0, rootMargin: '0px 0px -6% 0px' });
      els.forEach(function (el) { o.observe(el); });
    };
    // only what starts below the first screen: nothing visible on load ever blinks
    var below = $$('.page .gs-tile, .page .lh-card, .page .dh-card, .page .pv-card, .page .lt-card, .page .fiche-section-title').filter(function (el) {
      return !el.closest('.axg') && el.getBoundingClientRect().top > innerHeight;
    });
    below.forEach(function (el) { el.classList.add('ax-in'); });
    watch(below, 'in');
    var bars = $$('.page .p-bar, .page .rs-bar-wrap, .page .matchup-bar-wrap, .page .wsr-meter').filter(function (el) { return !el.closest('.axg'); });
    bars.forEach(function (el) { el.classList.add('gx'); });
    watch(bars, 'gx-in');
  }
  if (!$('#axProgress') && $('.page') && document.documentElement.scrollHeight > innerHeight * 2.5) {
    var line = document.createElement('div'); line.className = 'ax-progress'; line.id = 'axProgress'; line.setAttribute('aria-hidden', 'true'); document.body.appendChild(line);
  }

  /* ---------- spec guide: reading progress bar + 3D armory ---------- */
  var prog = $('#axProgress');
  if (prog) {
    var onScroll = function () { prog.style.transform = 'scaleX(' + (scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight)).toFixed(4) + ')'; };
    addEventListener('scroll', onScroll, { passive: true }); onScroll();
  }
  var arm = $('#axArmory'), armCfg = data('axArmoryData');
  if (arm && armCfg && window.BMArmory) window.BMArmory.mount(arm, armCfg);
})();
