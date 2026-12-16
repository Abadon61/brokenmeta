/* Class sets page: "view in 3D" swaps the picture for our transmog viewer (loaded on the first click only). One live viewer at a time. */
(function () {
  'use strict';
  const box = document.querySelector('.cst'); if (!box) return;
  const B = box.dataset.base;
  const load = (u) => new Promise((ok, ko) => { const s = document.createElement('script'); s.src = B + 'js/' + u; s.onload = ok; s.onerror = ko; document.head.appendChild(s); });
  let engine = null, live = null;
  function close() {
    if (!live) return;
    live.el.remove(); live.fig.classList.remove('is-live'); live.b.hidden = false;
    live.v.frame = () => {}; live.v.r.dispose(); live.v.r.forceContextLoss(); live = null;
  }
  async function start() {
    if (!window.THREE) await load('three.min.js');
    if (!window.TM) { await load('wow-transmog-m2.js?v=' + box.dataset.m2); await load('wow-transmog-viewer.js?v=' + box.dataset.viewer); }
  }
  box.addEventListener('click', async (e) => {
    const b = e.target.closest('.cst-3d'); if (!b) return;
    const fig = b.closest('[data-cst]'), txt = b.textContent, el = document.createElement('div');
    b.disabled = true; b.textContent = box.dataset.load; el.className = 'cst-live'; el.title = box.dataset.drag;
    try {
      await (engine = engine || start());
      close(); fig.appendChild(el);
      const v = new TM.Viewer(el, B + 'transmog/'), ch = await v.setCharacter(+fig.dataset.model);
      await ch.setEquips(JSON.parse(fig.dataset.look));
      v.yaw = 0.42; v.dist *= 1.45; v.target.y *= 1.1;
      fig.classList.add('is-live'); b.hidden = true; live = { el, fig, v, b };
      let turn = !matchMedia('(prefers-reduced-motion: reduce)').matches;
      el.addEventListener('pointerdown', () => { turn = false; });
      (function spin() { if (!live || live.v !== v) return; if (turn) v.yaw += 0.006; requestAnimationFrame(spin); })();
    } catch (x) {
      console.warn('[class sets 3D]', x); el.remove(); engine = null; b.hidden = true;
      const p = document.createElement('p'); p.className = 'cst-err'; p.textContent = box.dataset.err; fig.appendChild(p);
    }
    b.disabled = false; b.textContent = txt;
  });
})();
