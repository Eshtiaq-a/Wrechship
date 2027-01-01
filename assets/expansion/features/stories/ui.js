(function () {
  'use strict';

  function reduced() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function updateProgress() {
    var bar = document.querySelector('.story-progress');
    var fill = document.querySelector('.story-progress__fill');
    if (!bar || !fill) return;
    var doc = document.documentElement;
    var max = Math.max(1, doc.scrollHeight - window.innerHeight);
    var value = Math.min(100, Math.max(0, (window.scrollY / max) * 100));
    fill.style.width = value + '%';
    bar.setAttribute('aria-valuenow', String(Math.round(value)));
  }

  function updateToc() {
    var links = document.querySelectorAll('.story-toc a');
    if (!links.length) return;
    var current = null;
    links.forEach(function (link) {
      var id = (link.getAttribute('href') || '').slice(1);
      var section = id && document.getElementById(id);
      if (!section) return;
      if (section.getBoundingClientRect().top <= 140) current = link;
    });
    links.forEach(function (link) {
      link.classList.toggle('is-active', link === current);
    });
  }

  function onScroll() {
    updateProgress();
    updateToc();
  }

  document.addEventListener('DOMContentLoaded', function () {
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    if (reduced()) {
      document.documentElement.setAttribute('data-reduced-motion', 'true');
    }
  });
})();
