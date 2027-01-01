/**
 * Wreckship expansion UI helpers. No framework. CSP-safe.
 * Text always goes through text nodes. Inline handlers and eval are refused.
 */
(function (global) {
  'use strict';

  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  var panelState = { node: null, last: null, onKey: null, backdrop: null };

  function isNode(value) {
    return value && typeof value === 'object' && typeof value.nodeType === 'number';
  }

  function append(node, children) {
    if (children == null || children === false) return;
    if (Array.isArray(children)) {
      for (var i = 0; i < children.length; i += 1) append(node, children[i]);
      return;
    }
    if (typeof children === 'string' || typeof children === 'number') {
      node.appendChild(document.createTextNode(String(children)));
      return;
    }
    if (isNode(children)) node.appendChild(children);
  }

  function el(tag, attrs, children) {
    var node = document.createElement(String(tag));
    if (attrs && typeof attrs === 'object') {
      Object.keys(attrs).forEach(function (key) {
        var val = attrs[key];
        if (val == null || val === false) return;
        var lower = key.toLowerCase();
        if (lower === 'style' || lower.indexOf('on') === 0) return;
        if (lower === 'classname' || lower === 'class') {
          node.setAttribute('class', String(val));
          return;
        }
        if (lower === 'text') {
          node.textContent = String(val);
          return;
        }
        if (lower === 'dataset' && typeof val === 'object') {
          Object.keys(val).forEach(function (dk) {
            node.dataset[dk] = String(val[dk]);
          });
          return;
        }
        if (val === true) {
          node.setAttribute(key, '');
          return;
        }
        node.setAttribute(key, String(val));
      });
    }
    append(node, children);
    return node;
  }

  function focusable(root) {
    return Array.prototype.slice.call(root.querySelectorAll(FOCUSABLE)).filter(function (n) {
      return n.getClientRects().length > 0;
    });
  }

  function ensureBackdrop() {
    var node = document.querySelector('.wx-backdrop');
    if (node) return node;
    node = el('div', { class: 'wx-backdrop', hidden: true, 'aria-hidden': 'true' });
    node.addEventListener('click', function () {
      closePanel();
    });
    document.body.appendChild(node);
    return node;
  }

  function closePanel(panel) {
    var target = panel || panelState.node;
    if (!target) return;
    if (panelState.onKey) {
      target.removeEventListener('keydown', panelState.onKey);
      document.removeEventListener('keydown', panelState.onKey);
    }
    target.hidden = true;
    target.setAttribute('aria-hidden', 'true');
    if (panelState.backdrop) {
      panelState.backdrop.hidden = true;
      panelState.backdrop.setAttribute('aria-hidden', 'true');
    }
    var restore = panelState.last;
    panelState = { node: null, last: null, onKey: null, backdrop: null };
    if (restore && typeof restore.focus === 'function') restore.focus();
  }

  function openPanel(panel, options) {
    if (!panel) return;
    var opts = options || {};
    if (panelState.node && panelState.node !== panel) closePanel(panelState.node);
    panelState.last = opts.returnFocus || document.activeElement;
    panelState.node = panel;
    panel.hidden = false;
    panel.removeAttribute('hidden');
    panel.setAttribute('aria-hidden', 'false');
    panelState.backdrop = ensureBackdrop();
    panelState.backdrop.hidden = false;
    panelState.backdrop.removeAttribute('hidden');
    panelState.backdrop.setAttribute('aria-hidden', 'false');
    if (!panel.hasAttribute('tabindex')) panel.setAttribute('tabindex', '-1');
    var items = focusable(panel);
    (items[0] || panel).focus();
    panelState.onKey = function (event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        closePanel(panel);
        return;
      }
      if (event.key !== 'Tab') return;
      var list = focusable(panel);
      if (!list.length) {
        event.preventDefault();
        panel.focus();
        return;
      }
      var first = list[0];
      var last = list[list.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', panelState.onKey);
    if (opts.labelledBy) panel.setAttribute('aria-labelledby', opts.labelledBy);
  }

  function ensureToastRegion() {
    var region = document.querySelector('.wx-toast-region');
    if (region) return region;
    region = el('div', {
      class: 'wx-toast-region',
      'aria-live': 'polite',
      'aria-relevant': 'additions',
      'aria-atomic': 'true'
    });
    document.body.appendChild(region);
    return region;
  }

  function toast(message, options) {
    var opts = options || {};
    var region = ensureToastRegion();
    var node = el('div', {
      class: 'wx-toast',
      role: 'status',
      'data-tone': opts.tone || 'info'
    }, String(message == null ? '' : message));
    region.appendChild(node);
    var ms = typeof opts.duration === 'number' ? opts.duration : 4200;
    global.setTimeout(function () {
      if (node.parentNode) node.parentNode.removeChild(node);
    }, ms);
    return node;
  }

  function setProgress(bar, value, max) {
    if (!bar) return;
    var ceiling = max == null ? Number(bar.getAttribute('max') || bar.getAttribute('aria-valuemax') || 100) : Number(max);
    var current = Number(value);
    if (!isFinite(ceiling) || ceiling <= 0) ceiling = 100;
    if (!isFinite(current)) current = 0;
    if (current < 0) current = 0;
    if (current > ceiling) current = ceiling;
    if (bar.tagName === 'PROGRESS') {
      bar.setAttribute('max', String(ceiling));
      bar.setAttribute('value', String(current));
    }
    bar.setAttribute('aria-valuemin', '0');
    bar.setAttribute('aria-valuemax', String(ceiling));
    bar.setAttribute('aria-valuenow', String(current));
    var fill = bar.querySelector && bar.querySelector('.wx-progress-fill');
    if (fill) fill.style.width = ((current / ceiling) * 100) + '%';
  }

  function prefersReducedMotion() {
    return global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function bindChip(chip) {
    chip.addEventListener('click', function () {
      var pressed = chip.getAttribute('aria-pressed') === 'true';
      chip.setAttribute('aria-pressed', pressed ? 'false' : 'true');
    });
  }

  function init(root) {
    var scope = root || document;
    Array.prototype.forEach.call(scope.querySelectorAll('.wx-chip[aria-pressed]'), bindChip);
    Array.prototype.forEach.call(scope.querySelectorAll('[data-wx-action="toast"]'), function (btn) {
      btn.addEventListener('click', function () {
        toast(btn.getAttribute('data-wx-message') || 'Updated', {
          tone: btn.getAttribute('data-wx-tone') || 'info'
        });
      });
    });
    Array.prototype.forEach.call(scope.querySelectorAll('[data-wx-open]'), function (btn) {
      btn.addEventListener('click', function () {
        var panel = document.getElementById(btn.getAttribute('data-wx-open'));
        openPanel(panel, { returnFocus: btn });
      });
    });
    Array.prototype.forEach.call(scope.querySelectorAll('[data-wx-close]'), function (btn) {
      btn.addEventListener('click', function () {
        var panel = btn.closest('[data-wx-panel]') || document.getElementById(btn.getAttribute('data-wx-close'));
        closePanel(panel);
      });
    });
    Array.prototype.forEach.call(scope.querySelectorAll('.wx-progress-track[aria-valuenow]'), function (track) {
      setProgress(track, track.getAttribute('aria-valuenow'), track.getAttribute('aria-valuemax'));
    });
    Array.prototype.forEach.call(scope.querySelectorAll('header.nav .nav__toggle'), function (btn) {
      btn.addEventListener('click', function () {
        var header = btn.closest('header.nav');
        if (!header) return;
        var open = header.classList.toggle('is-open');
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      if (document.body && document.body.hasAttribute('data-wx-kit')) init(document);
    });
  } else if (document.body && document.body.hasAttribute('data-wx-kit')) {
    init(document);
  }

  global.WreckshipUI = {
    el: el,
    openPanel: openPanel,
    closePanel: closePanel,
    toast: toast,
    setProgress: setProgress,
    prefersReducedMotion: prefersReducedMotion,
    init: init
  };
})(window);
