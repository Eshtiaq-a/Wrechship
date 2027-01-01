// animations.js - Animation enhancements using design-taste-frontend effects
export function initAnimationEnhancements() {
  // 1. Add dotted-globe effect to hero section
  function addDottedGlobeEffect() {
    const hero = document.querySelector('.hero--centred');
    if (!hero) return;
    
    const globeFrame = document.getElementById('globe-app-frame');
    if (!globeFrame) return;
    
    // Add data-fx attribute for dotted-globe effect
    globeFrame.setAttribute('data-fx', 'dotted-globe');
    globeFrame.setAttribute('data-fx-opts', JSON.stringify({
      speed: 2,
      size: 0.8,
      spacing: 8,
      map: 1,
      glow: 0.4,
      tilt: 15,
      calm: 0.3
    }));
  }
  
  // 2. Add gradient-mesh to proof section cards
  function addGradientMeshToProof() {
    const proofCards = document.querySelectorAll('#proof .card');
    proofCards.forEach((card, i) => {
      const panel = card.querySelector('.panel');
      if (panel) {
        panel.setAttribute('data-fx', 'gradient-mesh');
        panel.setAttribute('data-fx-opts', JSON.stringify({
          speed: 0.5 + i * 0.1,
          folds: 3,
          grid: false,
          grain: 0.02
        }));
      }
    });
  }
  
  const isMobileOrCoarse = () =>
    window.matchMedia && window.matchMedia('(max-width: 1023px), (pointer: coarse)').matches;

  // 3. Add caustics water effect to globe ocean (desktop fine-pointer only)
  function addCausticsToGlobe() {
    if (isMobileOrCoarse()) return;
    // This will be applied to the globe canvas container
    const app = document.getElementById('app');
    if (app) {
      // Add a canvas overlay for caustics
      const causticsCanvas = document.createElement('canvas');
      causticsCanvas.id = 'causticsCanvas';
      causticsCanvas.style.cssText = `
        position: absolute;
        inset: 0;
        pointer-events: none;
        z-index: 5;
        opacity: 0.15;
        mix-blend-mode: screen;
      `;
      app.insertBefore(causticsCanvas, app.firstChild);
      
      initCausticsAnimation(causticsCanvas);
    }
  }
  
  function initCausticsAnimation(canvas) {
    const ctx = canvas.getContext('2d');
    let width = 0, height = 0;
    let time = 0;
    let animationId = null;
    
    function resize() {
      if (!canvas.parentElement) return;
      const rect = canvas.parentElement.getBoundingClientRect();
      width = Math.max(1, Math.floor(rect.width));
      height = Math.max(1, Math.floor(rect.height));
      canvas.width = width;
      canvas.height = height;
    }

    resize();
    window.addEventListener('resize', resize);

    function draw() {
      time += 0.01;
      ctx.clearRect(0, 0, width, height);

      // Caustics pattern - overlapping sine waves (sampled at 80px grid for 60fps)
      const step = 80;
      const cols = Math.ceil(width / step);
      const rows = Math.ceil(height / step);

      for (let y = 0; y < rows; y++) {
        for (let x = 0; x < cols; x++) {
          const cx = x * step + Math.sin(time + y * 0.5) * 20;
          const cy = y * step + Math.cos(time * 0.7 + x * 0.3) * 15;
          const radius = 38 + Math.sin(time * 2 + x + y) * 10;

          const gradient = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius);
          gradient.addColorStop(0, 'rgba(90, 185, 252, 0)');
          gradient.addColorStop(0.5, 'rgba(90, 185, 252, 0.06)');
          gradient.addColorStop(1, 'rgba(90, 185, 252, 0)');

          ctx.fillStyle = gradient;
          ctx.beginPath();
          ctx.arc(cx, cy, radius, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      animationId = requestAnimationFrame(draw);
    }
    
    // Respect reduced motion
    const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduceMotion) {
      draw();
    }
    
    // Cleanup on page unload
    window.addEventListener('beforeunload', () => {
      if (animationId) cancelAnimationFrame(animationId);
    });
  }
  
  // 4. Add cursor-spotlight to globe sidebar panels (desktop fine-pointer only)
  function addCursorSpotlightToSidebar() {
    if (isMobileOrCoarse()) return;
    const sidebar = document.getElementById('sidebar');
    if (!sidebar) return;
    
    const sbInner = sidebar.querySelector('.sb-inner');
    if (sbInner) {
      sbInner.setAttribute('data-fx', 'cursor-spotlight');
      sbInner.setAttribute('data-fx-opts', JSON.stringify({
        radius: 300,
        grid: true,
        rest: [0.5, 0.1]
      }));
    }
  }
  
  // 5. Add stagger entrance for sidebar elements
  function addStaggerEntrance() {
    const sidebar = document.getElementById('sidebar');
    if (!sidebar) return;
    
    const elements = sidebar.querySelectorAll('.searchRow, .filters, .yearRow, .listHead, #incidentList');
    elements.forEach((el, i) => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(10px)';
      el.style.transition = 'opacity 0.4s cubic-bezier(.19, 1, .22, 1), transform 0.4s cubic-bezier(.19, 1, .22, 1)';
      el.style.transitionDelay = `${i * 80}ms`;
      
      // Trigger entrance
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          el.style.opacity = '1';
          el.style.transform = 'translateY(0)';
        });
      });
    });
  }
  
  // 6. Enhance counter-rolls with better easing
  function enhanceCounterRolls() {
    const counters = document.querySelectorAll('[data-m-count], .t-stat[data-count]');
    counters.forEach((counter, i) => {
      if (counter.dataset.enhanced) return;
      counter.dataset.enhanced = 'true';
      
      const target = parseInt(counter.textContent.replace(/[^\d]/g, ''), 10);
      if (isNaN(target)) return;
      
      counter.textContent = '0';
      
      const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            animateCounter(entry.target, target);
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.5 });
      
      observer.observe(counter);
    });
  }
  
  function animateCounter(el, target) {
    const duration = 1400;
    const start = performance.now();
    const suffix = el.textContent.replace(/[\d,]/g, '');
    
    function tick(now) {
      const progress = Math.min((now - start) / duration, 1);
      const eased = progress < 0.5 ? 4 * progress ** 3 : 1 - (-2 * progress + 2) ** 3 / 2;
      const current = Math.floor(target * eased);
      el.textContent = current.toLocaleString() + suffix;
      
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        el.textContent = target.toLocaleString() + suffix;
      }
    }
    
    requestAnimationFrame(tick);
  }
  
  // 7. Add smooth hover transitions for all interactive elements
  function addSmoothTransitions() {
    const style = document.createElement('style');
    style.textContent = `
      /* Enhanced micro-interactions */
      .chip, .btn, .card, .row, button, a {
        transition: all 0.15s cubic-bezier(0.2, 0.8, 0.2, 1) !important;
      }
      
      .chip:hover, .btn:hover, .card:hover, .row:hover {
        transform: translateY(-1px);
      }
      
      .chip:active, .btn:active, .card:active, .row:active {
        transform: translateY(0) scale(0.99);
      }
      
      /* Focus visible states */
      *:focus-visible {
        outline: 2px solid var(--p-accent) !important;
        outline-offset: 2px !important;
      }
      
      /* Smooth panel open/close */
      #detail, #sidebar, #overlay {
        transition: transform 0.4s cubic-bezier(0.19, 1, 0.22, 1) !important;
      }
      
      /* Globe marker hover */
      #globeCanvas:hover {
        cursor: grab;
      }
      
      /* Tooltip animation */
      #tooltip {
        transition: opacity 0.15s ease, transform 0.15s ease !important;
      }
      
      /* Cluster picker animation */
      #clusterPicker {
        animation: clusterIn 0.2s cubic-bezier(0.19, 1, 0.22, 1);
      }
      
      @keyframes clusterIn {
        from { opacity: 0; transform: scale(0.95) translateY(4px); }
        to { opacity: 1; transform: scale(1) translateY(0); }
      }
      
      /* Tour controls */
      #tourControls {
        transition: opacity 0.3s ease, transform 0.3s cubic-bezier(0.19, 1, 0.22, 1) !important;
      }
    `;
    document.head.appendChild(style);
  }
  
  // Initialize all enhancements
  function init() {
    // Wait for DOM
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', () => {
        setTimeout(() => {
          addDottedGlobeEffect();
          addGradientMeshToProof();
          addCausticsToGlobe();
          addCursorSpotlightToSidebar();
          addStaggerEntrance();
          enhanceCounterRolls();
          addSmoothTransitions();
        }, 100);
      });
    } else {
      setTimeout(() => {
        addDottedGlobeEffect();
        addGradientMeshToProof();
        addCausticsToGlobe();
        addCursorSpotlightToSidebar();
        addStaggerEntrance();
        enhanceCounterRolls();
        addSmoothTransitions();
      }, 100);
    }
  }
  
  init();
}

// Auto-initialize when DOM ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initAnimationEnhancements);
} else {
  initAnimationEnhancements();
}