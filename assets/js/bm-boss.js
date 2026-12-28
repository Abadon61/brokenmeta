/* Raid strategy page (2026-12-28): one top view per boss, replaying the mechanic picked in the list beside it.
   Scenes come from wow_hyjal_scenes.py and wow_barrow_scenes.py (data-s): {d: seconds, lay: 'stack'|'normal'|'spread'|'around', boss: [x, y], n: name of the enemy when it is not the boss, more: [[dx, dy]] other enemies, fx: [...]}. Units: yards, the boss starts at 0,0 and
   faces left. pos: {player: [x, y]} moves one starting point. Diagram only: 20 players (2 tanks, 8 melee, 6 ranged, 4 healers) or 10, distances taken from the measured medians.
   fx: ['cast', t0, len, name, label once interrupted]  ['cone', t0, t1, radius, half angle]  ['circ', t0, t1, who, radius]  ['pool', t0, t1, who, radius]  ['safe', t0, t1, who, radius]
       ['go', t0, who, [x, y], len]  ['off', t0, who, distance, len] (away from the boss)  ['boss', t0, [x, y], len, facing]  ['add', t0, n, from, to, t1] (n = 0: a second boss)
       ['mark', t0, t1, who]  ['line', t0, t1, who, who]  ['wave', t0, t1, radius]  ['face', t0, who]
       ['deb', t0, t1, who, icon, name, 'magic'|'curse'|'poison'|'disease'|''] (debuff icon above the player)  ['dispel', t, healer, who]
       circ, pool, safe and add take a label as last item. say: [[t, sentence]] = the steps written under the picture. z: zoom.
   who: 'boss', 'raid', 'tank', 'melee', 'ranged', 'heal', 'tank1', a player number, or [x, y]. */
(function () {
  var COL = { tank: '#3f9bff', melee: '#ff4d4d', ranged: '#b46bff', heal: '#45e07a' };
  var TYPE = { magic: '#4aa8ff', curse: '#c07bff', poison: '#5fe07a', disease: '#d9a05a', '': '#ffd75e' }, IMG = {};
  var icon = function (n, cb) { if (!IMG[n]) { IMG[n] = new Image(); IMG[n].src = 'https://wow.zamimg.com/images/wow/icons/large/' + n + '.jpg'; IMG[n].addEventListener('load', cb); } return IMG[n]; };
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches, W = 64, H = 44;
  var ease = function (k) { k = Math.max(0, Math.min(1, k)); return k * k * (3 - 2 * k); };
  var party = function (n, one) { var k = n == 10 ? one ? [1, 4, 3, 2] : [2, 4, 2, 2] : [2, 8, 6, 4]; return ['tank', 'melee', 'ranged', 'heal'].reduce(function (l, r, i) { return l.concat(Array(k[i]).fill(r)); }, []); };   // 10 players, one tank: 0, melee 1-4, ranged 5-7, healers 8-9; two tanks: 0-1, 2-5, 6-7, 8-9
  var rnd = function (i) { var x = Math.sin(i * 127.1 + 3.7) * 43758.5453; return x - Math.floor(x) - 0.5; };

  function layout(kind, roles) {                              // start positions, boss at 0,0 facing left
    var n = { tank: 0, melee: 0, ranged: 0, heal: 0 }, num = function (r) { return roles.filter(function (x) { return x === r; }).length; }, nm = num('melee'), nr = num('ranged'), N = nr + num('heal');
    return roles.map(function (r, i) {
      var k = n[r]++, a, d;
      if (r === 'tank') return k ? [kind === 'stack' ? 5 : 3, kind === 'stack' ? 5 : 8] : [-5, 0];
      if (kind === 'stack' && nm < 8) { var o = r === 'melee' ? 0 : (r === 'ranged' ? 0 : nr) + k; a = r === 'melee' ? (k - (nm - 1) / 2) * 0.45 : (o - (N - 1) / 2) * 0.36; d = r === 'melee' ? 4.8 : 9 + o % 2 * 2.6; return [d * Math.cos(a), d * Math.sin(a)]; }
      if (kind === 'stack') { a = (rnd(i) * 1.5); d = r === 'melee' ? 4.5 + rnd(i + 9) : 8 + rnd(i + 5) * 4; return [d * Math.cos(a), d * Math.sin(a)]; }
      if (r === 'melee') { a = (k - (nm - 1) / 2) * (nm < 8 ? 0.45 : 0.3); return [4.8 * Math.cos(a), 4.8 * Math.sin(a)]; }
      var m = r === 'ranged' ? k : nr + k;            // N players at range
      if (kind === 'normal') { a = ((m * 7) % N - (N - 1) / 2) * (N > 5 ? 0.24 : 0.5); d = r === 'ranged' ? 22 + rnd(i) * 7 : 17 + rnd(i) * 5; }
      else { a = ((m * 3) % N) / N * Math.PI * 2 * (kind === 'around' ? 1 : 0.72) - (kind === 'around' ? 0 : Math.PI * 0.65); d = m % 2 ? 17 : 24; if (Math.abs(Math.sin(a)) > .7) d = 16; }
      return [d * Math.cos(a), d * Math.sin(a)];
    });
  }

  function Scene(box) {
    var cv = box.querySelector('canvas'), c = cv.getContext('2d'), list = JSON.parse(box.dataset.s), items = box.closest('.hy-play').querySelectorAll('.hy-m'), btn = box.querySelector('.hy-pause'), cap = box.parentNode.querySelector('.hy-cap'), said = -2;
    var cur = 0, t = 0, last = 0, on = false, stop = still, pos, bossAt, face, auto = !still, loops = 0, S, unit = box.dataset.u, name = box.dataset.n, roles = party(box.dataset.r, box.dataset.k == 1);

    function pick(i) {
      cur = i; S = list[i]; t = 0; loops = 0; pos = layout(S.lay || 'normal', roles); Object.keys(S.pos || {}).forEach(function (j) { pos[j] = S.pos[j]; }); said = -2;
      S.fx.forEach(function (e) { if (e[0] === 'deb') icon(e[4], function () { if (stop) draw(); }); });
      items.forEach(function (e) { var b = e.querySelector('button'); if (b) b.setAttribute('aria-pressed', String(+b.dataset.i === i)); e.classList.toggle('is-on', !!b && +b.dataset.i === i); });
      draw();
    }
    function idx(who) {
      if (typeof who === 'number') return [who];
      if (who === 'tank0' || who === 'tank') return [0];
      if (who === 'tank1') return [1];
      return roles.map(function (r, i) { return i; }).filter(function (i) { return who === 'raid' ? roles[i] !== 'tank' : roles[i] === who; });
    }
    function state(now) {                              // positions at that moment, always recomputed from the start: no drift
      var p = pos.map(function (q) { return q.slice(); }), b = (S.boss || [0, 0]).slice(), f = S.face == null ? Math.PI : S.face;
      S.fx.forEach(function (e) {
        var k;
        if (e[0] === 'boss' && now > e[1]) { k = ease((now - e[1]) / (e[3] || 1.5)); b[0] += (e[2][0] - b[0]) * k; b[1] += (e[2][1] - b[1]) * k; if (e[4] != null) f += (e[4] - f) * k; }
        if (e[0] === 'go' && now > e[1]) { var g = idx(e[2]); k = ease((now - e[1]) / (e[4] || 1.5)); g.forEach(function (i, j) {
          var s = g.length > 1 ? [rnd(i + 20) * Math.min(9, g.length), rnd(i + 40) * Math.min(9, g.length)] : [0, 0];
          p[i][0] += (e[3][0] + s[0] - p[i][0]) * k; p[i][1] += (e[3][1] + s[1] - p[i][1]) * k; }); }
        if (e[0] === 'off' && now > e[1]) { k = ease((now - e[1]) / (e[4] || 1.5)); idx(e[2]).forEach(function (i) {
          var dx = p[i][0] - b[0], dy = p[i][1] - b[1], d = Math.hypot(dx, dy) || 1, D = d + (Math.max(d, e[3]) - d) * k; p[i][0] = b[0] + dx / d * D; p[i][1] = b[1] + dy / d * D; }); }
        if (e[0] === 'lay' && now > e[1]) { k = ease((now - e[1]) / (e[3] || 1.5)); layout(e[2], roles).forEach(function (q, i) { if (roles[i] !== 'tank') { p[i][0] += (q[0] + b[0] - p[i][0]) * k; p[i][1] += (q[1] + b[1] - p[i][1]) * k; } }); }
      });
      return { p: p, b: b, f: f };
    }
    function draw() {
      var dpr = Math.min(2, devicePixelRatio || 1), w = cv.clientWidth, h = cv.clientHeight; if (!w) return;
      if (cv.width !== Math.round(w * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
      var k = Math.min(w / W, h / H) * (S.z || (S.lay === 'stack' ? 1.45 : 1)), st = state(t), at = function (who) { return who === 'boss' ? st.b : Array.isArray(who) ? who : st.p[who === 'tank' || who === 'tank0' ? 0 : who === 'tank1' ? 1 : who]; };
      var cx = S.lay === 'stack' ? -3 * k : 0; c.setTransform(dpr * k, 0, 0, dpr * k, dpr * (w / 2 + cx), dpr * h / 2);
      if (cap && S.say) { var q0 = -1; S.say.forEach(function (x, i) { if (t >= x[0]) q0 = i; }); if (q0 !== said) { said = q0; cap.innerHTML = S.say.map(function (x, i) { return '<li' + (i === q0 ? ' class="is-on"' : i < q0 ? ' class="is-past"' : '') + '></li>'; }).join(''); S.say.forEach(function (x, i) { cap.children[i].textContent = x[1]; }); } }
      var tag = function (txt, x, y, col) { c.font = '600 ' + (13 * px) + 'px system-ui'; c.textAlign = 'center'; var m = c.measureText(txt).width / 2 + 5 * px; x = Math.max(-w / k / 2 - cx / k + m, Math.min(w / k / 2 - cx / k - m, x)); c.fillStyle = 'rgba(10,7,25,.86)'; c.fillRect(x - m, y - 9 * px, 2 * m, 18 * px); c.fillStyle = col || '#fff'; c.fillText(txt, x, y + 4.5 * px); }, tags = []; c.clearRect(-W, -H, W * 2, H * 2);
      var disc = function (q, r) { c.beginPath(); c.arc(q[0], q[1], r, 0, 7); }; var px = 1 / k;
      // floor: rings every 10 yards around the boss start
      c.lineWidth = px; c.fillStyle = 'rgba(190,176,255,.5)'; c.font = (12 * px) + 'px system-ui'; c.textAlign = 'left';
      [10, 20, 30].forEach(function (r) { c.strokeStyle = 'rgba(150,130,255,' + (r === 30 ? .12 : .2) + ')'; disc([0, 0], r); c.stroke(); if (r < 30) c.fillText(r + ' ' + unit, 0.6, r - 0.7); });
      var now = t, cast = null;
      S.fx.forEach(function (e) {
        var a = e[1], z = e[2], v, q, g;
        if (e[0] === 'cast' && now >= a && now < a + z) cast = [(now - a) / z, e[3]];
        if (e[0] === 'cast' && e[4] && now >= a + z && now < a + z + 1.3) cast = [1, e[4], 1];
        if (e[0] === 'pool' && now >= a && now < z) { q = e[3] === 'boss' || Array.isArray(e[3]) ? at(e[3]) : (function () { var o = state(a); return e[3] === 'tank' ? o.p[0] : o.p[e[3]]; })();
          v = Math.min(1, (now - a) * 3, (z - now) * 2); c.fillStyle = 'rgba(255,140,50,' + .34 * v + ')'; c.strokeStyle = 'rgba(255,176,96,' + .8 * v + ')'; c.lineWidth = 1.5 * px; disc(q, e[4]); c.fill(); c.stroke(); if (e[5]) tags.push([e[5], q[0], q[1] + e[4] + 10 * px, '#ffc489']); }
        if (e[0] === 'safe' && now >= a && now < z) { v = .5 + .5 * Math.sin(now * 5); c.strokeStyle = 'rgba(111,229,143,' + (.5 + .4 * v) + ')'; c.fillStyle = 'rgba(111,229,143,.13)'; c.lineWidth = 2 * px; c.setLineDash([.9, .6]); disc(at(e[3]), e[4]); c.fill(); c.stroke(); c.setLineDash([]); if (e[5]) tags.push([e[5], at(e[3])[0], at(e[3])[1] + e[4] + 11 * px, '#8ff0a8']); }
        if (e[0] === 'cone' && now >= a && now < z + .45) { v = now < z ? (now - a) / (z - a) : 1; c.beginPath(); c.moveTo(st.b[0], st.b[1]); c.arc(st.b[0], st.b[1], e[3], st.f - e[4] * Math.PI / 180, st.f + e[4] * Math.PI / 180); c.closePath();
          c.fillStyle = now < z ? 'rgba(255,90,74,' + (.12 + .22 * v) + ')' : 'rgba(255,150,110,' + .75 * (1 - (now - z) / .45) + ')'; c.fill(); c.strokeStyle = 'rgba(255,120,100,.8)'; c.lineWidth = 1.5 * px; if (now < z) c.stroke(); }
        if (e[0] === 'circ' && now >= a && now < z + .45) { (Array.isArray(e[3]) || typeof e[3] === 'number' || e[3] === 'boss' || /^tank\d?$/.test(e[3]) ? [S.pin && typeof e[3] === 'number' ? state(a).p[e[3]] : at(e[3])] : idx(e[3]).map(function (i) { return st.p[i]; })).forEach(function (q, qi) {
          if (e[5] && now < z && !qi) tags.push([e[5], q[0], q[1] + e[4] + 11 * px, '#ff9d8e']);
          v = now < z ? (now - a) / (z - a) : 1; c.strokeStyle = 'rgba(255,120,100,.85)'; c.lineWidth = 1.5 * px; c.fillStyle = now < z ? 'rgba(255,90,74,.14)' : 'rgba(255,150,110,' + .7 * (1 - (now - z) / .45) + ')'; disc(q, e[4]); c.fill();
          if (now < z) { c.stroke(); c.fillStyle = 'rgba(255,90,74,.2)'; disc(q, e[4] * v); c.fill(); } }); }
        if (e[0] === 'wave' && now >= a && now < z) { v = (now - a) / (z - a); c.strokeStyle = 'rgba(255,140,110,' + .8 * (1 - v) + ')'; c.lineWidth = .7; disc(st.b, 1 + e[3] * v); c.stroke(); }
        if (e[0] === 'line' && now >= a && now < z) { q = at(e[3]); g = at(e[4]); c.strokeStyle = 'rgba(94,242,255,' + (.55 + .35 * Math.sin(now * 9)) + ')'; c.lineWidth = .35; c.beginPath(); c.moveTo(q[0], q[1]); c.lineTo(g[0], g[1]); c.stroke(); }
      });
      S.fx.forEach(function (e) {                        // adds: small orange squares
        if (e[0] !== 'add' || now < e[1] || (e[5] && now > e[5] + .4)) return;
        var g = at(e[4]), v = ease((now - e[1] - .4) / 2), out = e[5] ? Math.max(0, Math.min(1, (e[5] + .4 - now) / .4)) : 1;
        for (var i = 0; i < e[2]; i++) { var ox = rnd(i + 60) * Math.sqrt(e[2]) * 4, oy = rnd(i + 80) * Math.sqrt(e[2]) * 4, x = e[3][0] + ox + (g[0] + ox * .35 - e[3][0] - ox) * v, y = e[3][1] + oy + (g[1] + oy * .35 - e[3][1] - oy) * v;
          c.globalAlpha = out * Math.min(1, (now - e[1]) * 3); c.save(); c.translate(x, y); c.rotate(.785); c.fillStyle = '#ff9d4a'; c.fillRect(-.62, -.62, 1.24, 1.24); c.strokeStyle = '#2a1206'; c.lineWidth = px; c.strokeRect(-.62, -.62, 1.24, 1.24); c.restore(); }
        if (!e[2]) { c.globalAlpha = out; c.fillStyle = '#26101c'; c.strokeStyle = '#ff5a4a'; c.lineWidth = 2.5 * px; disc([e[3][0] + (g[0] - e[3][0]) * v, e[3][1] + (g[1] - e[3][1]) * v], 1.7); c.fill(); c.stroke(); }   // n = 0: a second boss
        c.globalAlpha = 1; if (e[6] && out > .9) tags.push([e[6], e[3][0] + (g[0] - e[3][0]) * v, e[3][1] + (g[1] - e[3][1]) * v + 2.6, '#ffb877']);
      });
      // boss: arrow towards its target
      c.save(); c.translate(st.b[0], st.b[1]); c.rotate(st.f); c.fillStyle = 'rgba(255,90,74,.95)'; c.beginPath(); c.moveTo(3.5, 0); c.lineTo(1.5, 1.25); c.lineTo(1.5, -1.25); c.fill(); c.restore();
      c.fillStyle = '#26101c'; c.strokeStyle = '#ff5a4a'; c.lineWidth = 2.5 * px; if (S.more) S.more.forEach(function (o) { disc([st.b[0] + o[0], st.b[1] + o[1]], 1.4); c.fill(); c.stroke(); }); disc(st.b, 1.9); c.fill(); c.stroke();
      var busy = {}, any = false; S.fx.forEach(function (e) { if ((e[0] === 'deb' || e[0] === 'mark') && now >= e[1] && now < e[2] + .8) idx(e[3]).forEach(function (i) { busy[i] = 1; any = true; }); if (e[0] === 'dispel' && now >= e[1] - .5 && now < e[1] + .8) { busy[e[2]] = busy[e[3]] = 1; any = true; } });
      st.p.forEach(function (q, i) { c.globalAlpha = any && !busy[i] ? .42 : 1; c.fillStyle = '#120d28'; c.strokeStyle = COL[roles[i]]; c.lineWidth = 2.6 * px; disc(q, (roles[i] === 'tank' ? .95 : .72) * (busy[i] ? 1.3 : 1)); c.fill(); c.stroke(); }); c.globalAlpha = 1;
      var late = []; tags.forEach(function (g) { tag.apply(null, g); });
      S.fx.forEach(function (e) {
        if (e[0] === 'dispel' && now >= e[1] - .5 && now < e[1] + .7) { var a = at(e[2]), b = at(e[3]), v = now < e[1] ? 1 : 1 - (now - e[1]) / .7; c.strokeStyle = 'rgba(160,255,190,' + v + ')'; c.lineWidth = 4 * px; c.setLineDash([]); c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke(); disc(b, 1.4 + 2 * (1 - v)); c.stroke(); }
        if (e[0] !== 'deb' || now < e[1] || now >= e[2]) return;
        idx(e[3]).forEach(function (i, j) { var q = st.p[i], r = 15 * px * (1 + .5 * Math.max(0, 1 - (now - e[1]) * 4)), up = q[1] - 1.2 - 2 * r - 24 * px > -h / k / 2, y = up ? q[1] - 1.2 - r - 3 * px : q[1] + 1.2 + r + 3 * px, col = TYPE[e[6] || ''], im = icon(e[4]);
          c.fillStyle = '#120d28'; c.fillRect(q[0] - r, y - r, 2 * r, 2 * r); if (im.complete && im.naturalWidth) c.drawImage(im, q[0] - r, y - r, 2 * r, 2 * r);
          c.strokeStyle = col; c.lineWidth = 3 * px; c.strokeRect(q[0] - r, y - r, 2 * r, 2 * r); c.fillStyle = col; c.fillRect(q[0] - r, y + r + 1.5 * px, 2 * r * (1 - (now - e[1]) / (e[2] - e[1])), 3 * px);
          if (!j && e[5]) late.push([e[5], q[0], up ? y - r - 11 * px : y + r + 15 * px, col]); });
      });
      S.fx.forEach(function (e) { if (e[0] === 'mark' && now >= e[1] && now < e[2]) idx(e[3]).forEach(function (i) { var q = st.p[i], y = q[1] - 2.4 - .3 * Math.sin(now * 6); c.fillStyle = '#ffd75e'; c.beginPath(); c.moveTo(q[0], y + 1.1); c.lineTo(q[0] - .8, y - .2); c.lineTo(q[0] + .8, y - .2); c.fill(); }); });
      c.fillStyle = '#f2eefc'; c.textAlign = Math.cos(st.f) < 0 ? 'right' : 'left'; c.font = '600 ' + (13.5 * px) + 'px system-ui'; c.shadowColor = '#0a0719'; c.shadowBlur = 6; c.fillText(S.n || name, st.b[0] + (Math.cos(st.f) < 0 ? 1.4 : -1.4), st.b[1] + (S.fx.some(function (e) { return e[0] === 'deb' && e[3] === 0; }) ? 4 : -3)); late.forEach(function (g) { tag.apply(null, g); }); c.shadowBlur = 0; c.textAlign = 'center';
      if (cast) { var bw = 26, bx = -bw / 2, by = -H / 2 + 1.2; c.fillStyle = 'rgba(10,7,25,.85)'; c.fillRect(bx, by, bw, 2.5); c.fillStyle = cast[2] ? '#1f7a4a' : '#d8743a'; c.fillRect(bx, by, bw * cast[0], 2.5); c.fillStyle = '#fff'; c.font = '600 ' + (13 * px) + 'px system-ui'; c.fillText(cast[1], 0, by + 1.25 + 4.6 * px); }
    }
    function frame(ts) {
      if (!on) return; var dt = Math.min(.05, (ts - (last || ts)) / 1000); last = ts;
      if (!stop) { t += dt; if (t > S.d) { t = 0; loops++; if (auto && loops > 0 && list.length > 1) pick((cur + 1) % list.length); } draw(); }
      requestAnimationFrame(frame);
    }
    items.forEach(function (e) { var b = e.querySelector('button'); if (b) b.addEventListener('click', function () { auto = false; pick(+b.dataset.i); var y = box.getBoundingClientRect(); if (y.top < 50 || y.top > innerHeight - 150) window.scrollTo({ top: scrollY + y.top - 130, behavior: still ? 'auto' : 'smooth' }); if (still) { t = S.d * .55; draw(); } else { stop = false; label(); } }); });
    function label() { btn.textContent = stop ? btn.dataset.play : btn.dataset.pause; }
    btn.addEventListener('click', function () { stop = !stop; label(); });
    pick(0); if (still) t = S.d * .55; draw(); label();
    new IntersectionObserver(function (es) { var v = es[es.length - 1].isIntersecting; if (v && !on) { on = true; last = 0; draw(); requestAnimationFrame(frame); } else if (!v) on = false; }, { threshold: .15 }).observe(box);
    new ResizeObserver(draw).observe(cv);
  }
  var wait = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { wait.unobserve(e.target); Scene(e.target); } }); }, { rootMargin: '400px' });
  document.querySelectorAll('.hy-map').forEach(function (b) { wait.observe(b); });
})();
