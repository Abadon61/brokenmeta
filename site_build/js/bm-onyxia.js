/* Onyxia guide (2026-12-28): the tactical table at the top of the page + the boss health bar that follows the reading.
   Table: the real lair rendered from above (salle.webp), Onyxia as sprites (16 headings x 10 frames in the air, 10 frames on the ground),
   made by social_content/reels/onyxia/hero.js with the camera below, so a game position (x north, y west, h height) lands on the right pixel.
   Player dots: start positions of a real kill, role only. The reader moves "you" by click or arrow keys at the game's running speed. */
(function () {
  'use strict';
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- health bar: 100 % at phase 1, 65 at phase 2, 40 at phase 3, 0 at the end ---------- */
  var hp = document.querySelector('.ox-hp');
  if (hp) {
    var fill = hp.querySelector('i'), num = hp.querySelector('b'), marks = [['phase-1', 100], ['phase-2', 65], ['phase-3', 40], ['ox-data', 0]].map(function (m) { return [document.getElementById(m[0]), m[1]]; }), tick = 0;
    var life = function () {
      tick = 0; var y = innerHeight * .4, v = 100;
      for (var i = 0; i < marks.length - 1; i++) {
        var a = marks[i][0].getBoundingClientRect().top, b = marks[i + 1][0].getBoundingClientRect().top;
        if (a <= y) v = marks[i][1] + (marks[i + 1][1] - marks[i][1]) * Math.min(1, (y - a) / (b - a));
      }
      fill.style.transform = 'scaleX(' + v / 100 + ')'; num.textContent = Math.round(v) + hp.dataset.u;
    };
    addEventListener('scroll', function () { if (!tick) tick = requestAnimationFrame(life); }, { passive: true }); life();
  }

  /* ---------- the table ---------- */
  var root = document.querySelector('.ox-table'); if (!root) return;
  var stage = root.querySelector('.ox-stage'), cv = stage.querySelector('canvas'), g = cv.getContext('2d'), say = root.querySelector('.ox-say'), T = JSON.parse(root.dataset.t);
  var W = 2000, H = 1400, F = H / 2 / Math.tan(19 * Math.PI / 360), E = 50 * Math.PI / 180, D = 300, CX = 213, CZ = 29, sE = Math.sin(E), cE = Math.cos(E);
  function P(x, y, h) {                                   // game position -> picture pixel (+ scale)
    var X = -y - CX, Y = (h || 0) - 1 - D * sE, Z = -x - CZ - D * cE, d = -(Y * sE + Z * cE), k = F / d;
    return [W / 2 + X * k, H / 2 - (Y * cE - Z * sE) * k, k];
  }
  function inv(px, py) {                                  // picture pixel -> floor position
    var a = (px - W / 2) / F, b = (H / 2 - py) / F, dy = -sE + b * cE, dz = -cE - b * sE, t = (2 - 1 - D * sE) / dy;
    return [-(CZ + D * cE + dz * t), -(CX + a * t)];
  }
  var PT = [[25, -216], [12, -180], [-16, -186], [-64, -188], [-75, -215], [-64, -235], [-15, -245], [12, -242]];
  var COL = ['#3f9bff', '#ff4d4d', '#b46bff', '#45e07a'], ROLES = ['tank', 'melee', 'ranged', 'heal'];
  var GROUND = [[2,-3,-175,4],[1,17,-205,3],[3,18,-190,4],[0,35,-223,6],[1,16,-204,4],[3,18,-192,4],[3,15,-186,3],[0,13,-201,3],[1,17,-208,3],[1,19,-206,4],[1,13,-204,3],[1,14,-202,3],[2,23,-192,4],[3,14,-192,3],[1,20,-205,4],[1,16,-206,3],[2,15,-189,3],[1,19,-207,4],[1,18,-206,4],[1,18,-208,3],[2,21,-189,4],[2,12,-192,3],[2,2,-187,2],[2,6,-182,3],[3,16,-190,4],[2,14,-180,3],[2,17,-187,3],[2,-2,-185,2],[3,21,-191,4],[1,18,-204,2],[2,12,-179,3],[2,10,-177,3],[3,15,-207,3],[1,18,-203,4],[0,18,-209,4],[1,15,-207,1],[1,20,-203,4],[1,17,-203,3],[2,4,-185,2]];
  var AIR = [[2,-10,-186,1],[1,-2,-177,3],[3,-30,-199,0],[0,-48,-209,3],[1,-43,-200,3],[1,-52,-200,3],[3,-20,-186,0],[3,-20,-214,0],[0,-53,-194,3],[1,-48,-204,3],[1,-51,-202,3],[1,-49,-202,3],[1,-46,-203,3],[2,5,-196,2],[3,-15,-217,0],[1,-49,-205,3],[1,-54,-200,2],[2,-3,-213,2],[1,-47,-210,3],[1,-50,-199,3],[1,-49,-195,3],[2,11,-184,3],[2,-6,-225,2],[2,4,-196,2],[2,-4,-196,2],[3,-25,-230,0],[2,-13,-208,1],[2,-16,-197,1],[2,-5,-240,2],[3,-31,-220,0],[1,-48,-216,3],[2,4,-237,2],[2,-22,-199,0],[3,-37,-231,2],[1,-45,-201,3],[0,-56,-220,4],[1,-50,-197,3],[1,-43,-209,2],[1,2,-204,3],[2,4,-190,2]];
  var BOSS = [16.5, -217.7], HALF = 9, RUN = 7;            // strip half width and running speed, in yards
  var mode = 'air', role = -1, now = 0, last = 0, raf = 0, seen = false, dpr = 1, S = 1, M = 1;        // M: marks grow on small screens
  var you = null, hits = 0, runs = 0;                     // you = {p, to}
  var raid = [], at = 0, to = 4, st = 'hover', t0 = 0, next = -1, pos = PT[0].slice(), head = Math.PI, boxed = 0;
  var embers = [], art = {}, glow = document.createElement('canvas'); glow.width = glow.height = 64;
  (function () { var c = glow.getContext('2d'), q = c.createRadialGradient(32, 32, 1, 32, 32, 32); q.addColorStop(0, 'rgba(255,236,170,1)'); q.addColorStop(.35, 'rgba(255,130,40,.75)'); q.addColorStop(1, 'rgba(255,60,0,0)'); c.fillStyle = q; c.fillRect(0, 0, 64, 64); })();

  function off(p, a, b) {                                 // signed distance to the line a-b, and how far along (0..1)
    var L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, dx = p[0] - a[0], dy = p[1] - a[1];
    return [dx * uy - dy * ux, (dx * ux + dy * uy) / L, uy, -ux];
  }
  function toast(html, k) { say.className = 'ox-say' + (k ? ' is-' + k : ''); say.textContent = html; }
  function fmt(s, v) { return s.replace(/\{(\w+)\}/g, function (_, k) { return v[k]; }); }
  function dec(v) { return v.toFixed(1).replace('.', T.dec); }

  function setMode(m) {
    mode = m; root.dataset.mode = m; you = null; hits = runs = 0; embers = []; t0 = now;
    raid = (m === 'air' ? AIR : GROUND).map(function (q) { return { r: q[0], h: [q[1], q[2]], p: [q[1], q[2]], z: q[3] }; });
    at = 1; to = 5; next = -1; pos = PT[at].slice(); head = dir(PT[at], PT[5]); st = 'cast';
    root.querySelectorAll('[data-mode-set]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.modeSet === m); });
    toast(T.start[m]); advice(); size(); wake();
  }
  function setRole(r) {
    role = role === r ? -1 : r;
    root.querySelectorAll('[data-role]').forEach(function (b) { b.setAttribute('aria-pressed', ROLES.indexOf(b.dataset.role) === role); });
    advice(); draw();
  }
  function advice() { root.querySelectorAll('.ox-adv').forEach(function (p) { p.hidden = p.dataset.k !== mode + '-' + (role < 0 ? 'all' : ROLES[role]); }); }
  function dir(a, b) { return Math.atan2(b[1] - a[1], b[0] - a[0]); }
  function turn(a, b, k) { var d = Math.atan2(Math.sin(b - a), Math.cos(b - a)); return a + d * k; }

  function zone(p) {                                      // ground phase: what hits this spot
    var d = Math.hypot(p[0] - BOSS[0], p[1] - BOSS[1]), a = Math.abs(dir(BOSS, p)) * 180 / Math.PI;
    return d > 34 ? 'far' : a < 32 ? 'front' : a > 146 && d < 28 ? 'tail' : 'side';
  }
  function step(dt) {
    var u = now - t0, i, q;
    if (you) { var dx = you.to[0] - you.p[0], dy = you.to[1] - you.p[1], L = Math.hypot(dx, dy), m = Math.min(L, RUN * dt); if (L > .05) { you.p[0] += dx / L * m; you.p[1] += dy / L * m; } }
    if (mode === 'ground') { if (you) { var z = zone(you.p); if (z !== you.z) { you.z = z; toast(T.zone[z], z === 'side' ? 'ok' : 'ko'); } } return; }
    if (st === 'hover' && u > 1.1) {
      var n = next >= 0 ? next : (at + 1) % 8; next = -1; to = n; st = n === at ? 'cast' : 'move'; t0 = now;
      if (st === 'cast') to = (at + 4) % 8;
    } else if (st === 'move') {
      var A = PT[at], B = PT[to], d = Math.max(1.2, Math.hypot(B[0] - A[0], B[1] - A[1]) / 34), k = Math.min(1, u / d), e = k * k * (3 - 2 * k);
      pos = [A[0] + (B[0] - A[0]) * e, A[1] + (B[1] - A[1]) * e]; head = turn(head, k < .75 ? dir(A, B) : dir(B, PT[(to + 4) % 8]), Math.min(1, dt * 5));
      if (k === 1) { at = to; to = (at + 4) % 8; st = 'cast'; t0 = now; boxed = 0; }
    } else if (st === 'cast') {
      head = turn(head, dir(PT[at], PT[to]), Math.min(1, dt * 5));
      if (you && !still) toast(fmt(T.cast, { s: dec(Math.max(0, 5 - u)) }), Math.abs(off(you.p, PT[at], PT[to])[0]) < HALF ? 'ko' : 'ok');
      if (u >= 5) { st = 'rush'; t0 = now; }
    } else if (st === 'rush') {
      var C = PT[at], G = PT[to], w = Math.min(1, u / 1.5); w = w < .5 ? 2 * w * w : 1 - 2 * (1 - w) * (1 - w); var from = boxed; boxed = w;
      pos = [C[0] + (G[0] - C[0]) * w, C[1] + (G[1] - C[1]) * w];
      for (i = 0; i < 150 * dt; i++) { var f = from + (w - from) * Math.random(), s = (Math.random() - .5) * 2 * HALF, o = off(C, C, G); embers.push([C[0] + (G[0] - C[0]) * f + o[2] * s, C[1] + (G[1] - C[1]) * f + o[3] * s, now + Math.random() * .12, .7 + Math.random() * .8, 5 + Math.random() * 7]); }
      if (u >= 1.6) {
        if (you) { var y = Math.abs(off(you.p, C, G)[0]), ok = y >= HALF; runs++; if (ok) hits++; toast(fmt(ok ? T.ok : T.ko, { d: Math.round(y), n: hits, t: runs }), ok ? 'ok' : 'ko'); }
        at = to; st = 'hover'; t0 = now; boxed = 0;
      }
    }
    // the raid steps out of the strip while she casts, then goes back
    var danger = st === 'cast' || st === 'rush';
    for (i = 0; i < raid.length; i++) {
      q = raid[i]; var g0 = q.h, tx = g0[0], ty = g0[1];
      if (danger && !(st === 'cast' && u < .5 + (i % 7) * .16)) { var l = off(g0, PT[at], PT[to]); if (Math.abs(l[0]) < HALF + 3.5) { var e2 = (l[0] >= 0 ? 1 : -1) * (HALF + 4 + i % 4) - l[0]; tx += l[2] * e2; ty += l[3] * e2; } }
      var ax = tx - q.p[0], ay = ty - q.p[1], al = Math.hypot(ax, ay), am = Math.min(al, RUN * dt); if (al > .05) { q.p[0] += ax / al * am; q.p[1] += ay / al * am; }
    }
    embers = embers.filter(function (b) { return now < b[2] + b[3]; });
  }

  function poly(a, col) { g.beginPath(); a.forEach(function (p, i) { var q = P(p[0], p[1], 2); i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1]); }); g.closePath(); g.fillStyle = col; g.fill(); }
  function cone(h, half, r, col) { var a = [], i, x; for (i = 0; i <= 16; i++) { x = (h - half + 2 * half * i / 16) * Math.PI / 180; a.push([BOSS[0] + Math.cos(x) * r, BOSS[1] + Math.sin(x) * r]); } a.push(BOSS); poly(a, col); }
  function ring(p, z, r, col, a, fillA) { var q = P(p[0], p[1], z), k = r * q[2] * (1 + (M - 1) * .5); g.globalAlpha = a; g.beginPath(); g.ellipse(q[0], q[1], k, k * .76, 0, 0, 7); if (fillA) { g.fillStyle = col; g.globalAlpha = a * fillA; g.fill(); g.globalAlpha = a; } g.lineWidth = 5; g.strokeStyle = col; g.stroke(); g.globalAlpha = 1; }
  function sprite(im, cell, col, row, size, p, z) { if (!im) return; var q = P(p[0], p[1], z), s = size * q[2] / (F / D); g.drawImage(im, col * cell, row * cell, cell, cell, q[0] - s / 2, q[1] - s / 2, s, s); }

  function draw() {
    if (!cv.width) return;
    g.setTransform(S, 0, 0, S, 0, 0); g.clearRect(0, 0, W, H); var i, u = now - t0;
    if (mode === 'air') {
      var a = PT[at], b = PT[to];
      if (st === 'cast' || st === 'rush') {
        var o = off(a, a, b), k = still ? 1 : st === 'cast' ? Math.min(1, u / .7) : 1, c = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k], n = o[2] * HALF, m = o[3] * HALF, pulse = .3 + (st === 'cast' ? .12 * Math.sin(now * (4 + u * 2)) : .1);
        poly([[a[0] + n, a[1] + m], [c[0] + n, c[1] + m], [c[0] - n, c[1] - m], [a[0] - n, a[1] - m]], 'rgba(255,72,32,' + pulse + ')');
        var p0 = P(a[0], a[1], 2), p1 = P(c[0], c[1], 2); g.strokeStyle = 'rgba(255,214,130,.9)'; g.lineWidth = 4; g.setLineDash([18, 16]); g.lineDashOffset = -now * 60; g.beginPath(); g.moveTo(p0[0], p0[1]); g.lineTo(p1[0], p1[1]); g.stroke(); g.setLineDash([]);
      }
      PT.forEach(function (p, j) {
        var q = P(p[0], p[1], 3), on = j === at || ((st === 'cast' || st === 'rush') && j === to); g.globalAlpha = on ? 1 : .72; g.beginPath(); g.arc(q[0], q[1], (on ? 33 : 28) * M, 0, 7); g.fillStyle = 'rgba(12,8,28,.88)'; g.fill(); g.lineWidth = on ? 5 : 3; g.strokeStyle = on ? '#ffc867' : 'rgba(239,234,255,.55)'; g.stroke();
        g.fillStyle = on ? '#ffc867' : '#efeaff'; g.font = '400 ' + 34 * M + 'px "Cal Sans",sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(j + 1, q[0], q[1] + 2); g.globalAlpha = 1;
      });
    } else {
      var f = still ? .34 : .28 + .1 * Math.sin(now * 2.4); cone(0, 32, 26, 'rgba(255,72,32,' + (f + .08) + ')'); cone(180, 34, 26, 'rgba(255,176,46,' + f + ')');
    }
    for (i = 0; i < raid.length; i++) ring(raid[i].p, raid[i].z, role === raid[i].r ? 2.1 : 1.5, COL[raid[i].r], role < 0 || role === raid[i].r ? 1 : .22, .35);
    if (you) {
      if (Math.hypot(you.to[0] - you.p[0], you.to[1] - you.p[1]) > .5) ring(you.to, 2, 1.6, '#5ef2ff', .5, 0);
      ring(you.p, 2, 2.3 + (still ? 0 : .35 * Math.sin(now * 5)), '#5ef2ff', 1, .5); var w = P(you.p[0], you.p[1], 2); g.font = '700 ' + 26 * M + 'px "Space Mono",monospace'; g.textAlign = 'center'; g.lineWidth = 7; g.strokeStyle = 'rgba(12,8,28,.9)'; g.strokeText(T.you, w[0], w[1] - 40 * M); g.fillStyle = '#5ef2ff'; g.fillText(T.you, w[0], w[1] - 40 * M);
    }
    if (embers.length) { g.globalCompositeOperation = 'lighter'; embers.forEach(function (e) { var x = (now - e[2]) / e[3]; if (x < 0 || x > 1) return; var q = P(e[0], e[1], 2 + x * 5), s = e[4] * q[2] * (.6 + x); g.globalAlpha = (1 - x) * .5; g.drawImage(glow, q[0] - s / 2, q[1] - s / 2, s, s); }); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; }
    if (mode === 'air') {
      var sh = P(pos[0], pos[1], 2); g.globalAlpha = .45; g.beginPath(); g.ellipse(sh[0], sh[1], 70, 46, 0, 0, 7); g.fillStyle = '#05020c'; g.fill(); g.globalAlpha = 1;
      sprite(art.vol, 232, still ? 1 : Math.floor(now * (st === 'rush' ? 16 : 11)) % 10, ((Math.round(head / Math.PI * 8) % 16) + 16) % 16, 604, pos, 11 + (still ? 0 : Math.sin(now * 2) * .8));
    } else sprite(art.sol, 256, still ? 0 : Math.floor(now * 1.9) % 10, 0, 232, BOSS, 3.5);
  }

  function loop(ts) { raf = 0; if (!seen || document.hidden) { last = 0; return; } var dt = last ? Math.min(.25, (ts - last) / 1000) : 0; last = ts; now += dt; step(dt); draw(); if (!still) raf = requestAnimationFrame(loop); }
  function wake() { if (!raf && seen && !document.hidden) { last = 0; raf = requestAnimationFrame(loop); } }
  function size() { var w = stage.clientWidth; dpr = Math.min(2, devicePixelRatio || 1) * (mode === 'ground' ? 1.4 : 1); cv.width = Math.round(w * dpr); cv.height = Math.round(w * dpr * H / W); S = cv.width / W; M = Math.max(1, Math.min(1.8, 640 / w)); draw(); }

  function walk(p) { p = [Math.max(-84, Math.min(38, p[0])), Math.max(-252, Math.min(-176, p[1]))]; if (!you) you = { p: p.slice(), to: p }; else you.to = p; if (still) { you.p = p.slice(); judge(); } }
  function judge() { if (mode === 'air') { var y = Math.abs(off(you.p, PT[at], PT[to])[0]); toast(fmt(y >= HALF ? T.okStill : T.koStill, { d: Math.round(y) }), y >= HALF ? 'ok' : 'ko'); } else { var z = zone(you.p); toast(T.zone[z], z === 'side' ? 'ok' : 'ko'); } draw(); }
  cv.addEventListener('click', function (e) {
    var px = e.offsetX / cv.clientWidth * W, py = e.offsetY / cv.clientHeight * H, i, q;
    if (mode === 'air') for (i = 0; i < 8; i++) { q = P(PT[i][0], PT[i][1], 3); if (Math.hypot(q[0] - px, q[1] - py) < Math.max(34, 22 * W / cv.clientWidth)) { if (still) { at = i; to = (i + 4) % 8; pos = PT[i].slice(); head = dir(pos, PT[to]); st = 'cast'; toast(fmt(T.line, { a: i + 1, b: to + 1 })); draw(); } else { next = i; toast(fmt(T.go, { a: i + 1, b: (i + 4) % 8 + 1 })); } return; } }
    walk(inv(px, py));
  });
  cv.addEventListener('keydown', function (e) { var k = { ArrowUp: [6, 0], ArrowDown: [-6, 0], ArrowLeft: [0, 6], ArrowRight: [0, -6] }[e.key]; if (!k) return; e.preventDefault(); var b = you ? you.to : [-29, -213]; walk([b[0] + k[0], b[1] + k[1]]); });
  root.addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; if (b.dataset.modeSet) setMode(b.dataset.modeSet); else if (b.dataset.role) setRole(ROLES.indexOf(b.dataset.role)); });
  if (!still && matchMedia('(pointer: fine)').matches) root.addEventListener('pointermove', function (e) { var r = stage.getBoundingClientRect(); stage.style.setProperty('--rx', ((.5 - (e.clientY - r.top) / r.height) * 5).toFixed(2) + 'deg'); stage.style.setProperty('--ry', (((e.clientX - r.left) / r.width - .5) * 6).toFixed(2) + 'deg'); });

  ['vol', 'sol'].forEach(function (k) { var im = new Image(); im.onload = function () { art[k] = im; draw(); }; im.src = root.dataset[k]; });
  new ResizeObserver(size).observe(stage); document.addEventListener('visibilitychange', wake);
  new IntersectionObserver(function (es) { seen = es[0].isIntersecting; wake(); }, { threshold: .05 }).observe(stage);
  root.classList.add('is-live'); size(); setMode('air'); if (document.fonts) document.fonts.ready.then(draw);
})();
