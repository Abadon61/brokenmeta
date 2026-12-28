/* Boss guide clips (2026-12-28): a clip plays while it is on screen, the button pauses it for good.
   Reduced motion: nothing starts alone, the poster and the button stay. */
(function () {
  var still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  var see = 'IntersectionObserver' in window && !still ? new IntersectionObserver(function (es) {
    es.forEach(function (e) { var v = e.target; if (e.isIntersecting && !v.dataset.off) { var p = v.play(); if (p) p.catch(function () {}); } else v.pause(); });
  }, { threshold: 0.35 }) : null;
  document.querySelectorAll('.ox-v').forEach(function (box) {
    var v = box.querySelector('video'), b = box.querySelector('button');
    var label = function () { b.textContent = v.paused ? b.dataset.play : b.dataset.pause; };
    var flip = function () { if (v.paused) { delete v.dataset.off; v.play(); } else { v.dataset.off = 1; v.pause(); } };
    b.addEventListener('click', flip); v.addEventListener('click', flip);
    v.addEventListener('play', label); v.addEventListener('pause', label);
    if (see) see.observe(v);
  });
})();
