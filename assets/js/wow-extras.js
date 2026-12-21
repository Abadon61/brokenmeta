/* Consumables / trinkets pages: pick the spec, then the category (kept from one spec to the next when it exists there). Without this script everything stays visible. */
(function () {
  'use strict';
  var box = document.getElementById('xt'); if (!box) return;
  var all = function (q, el) { return [].slice.call((el || box).querySelectorAll(q)); };
  var specs = all('.xt-spec'), panels = all('.xt-panel'), cat = 'kit';
  box.classList.add('is-js');
  function showCat(panel, want) {
    var bs = all('.xt-catb', panel), groups = all('.xt-group', panel);
    if (!bs.length) return;
    var id = bs.some(function (b) { return b.dataset.cat === want; }) ? want : bs[0].dataset.cat;
    bs.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.cat === id ? 'true' : 'false'); });
    if (groups.length === 1) {                                  // trinkets: one list, filtered by source
      groups[0].classList.add('is-on'); groups[0].classList.toggle('is-filtered', id !== 'kit');
      all('.xt-row', groups[0]).forEach(function (r) { r.hidden = id !== 'kit' && r.dataset.cat !== id; });
    } else groups.forEach(function (g) { g.classList.toggle('is-on', g.dataset.group === id); });
  }
  function showSpec(slug) {
    if (!panels.some(function (p) { return p.dataset.panel === slug; })) return;
    specs.forEach(function (a) { if (a.dataset.spec === slug) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    panels.forEach(function (p) { var on = p.dataset.panel === slug; p.classList.toggle('is-on', on); if (on) showCat(p, cat); });
  }
  box.addEventListener('click', function (e) {
    var a = e.target.closest('.xt-spec'), b = e.target.closest('.xt-catb');
    if (a) { e.preventDefault(); showSpec(a.dataset.spec); history.replaceState(null, '', '#' + a.dataset.spec); }
    else if (b) {
      cat = b.dataset.cat; showCat(b.closest('.xt-panel'), cat);
      var bar = b.parentNode; bar.scrollTo({ left: b.offsetLeft - bar.clientWidth / 2 + b.offsetWidth / 2, behavior: 'smooth' });
    }
  });
  function fromHash() { showSpec(decodeURIComponent(location.hash.slice(1))); }
  fromHash(); window.addEventListener('hashchange', fromHash);
})();
