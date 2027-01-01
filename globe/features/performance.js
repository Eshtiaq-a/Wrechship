// performance.js - Lightweight non-blocking asset preloading for the globe
export function initPerformanceOptimizations() {
  function preloadCriticalAssets() {
    const isMobile = window.matchMedia && window.matchMedia('(max-width: 1023px)').matches;
    const tier = isMobile ? '2048' : '4096';
    const assets = [
      { href: `/assets/textures/globe/earth_day_${tier}.jpg`, as: 'image', crossOrigin: 'anonymous' },
      { href: `/assets/textures/globe/earth_night_${tier}.jpg`, as: 'image', crossOrigin: 'anonymous' },
      { href: `/assets/textures/globe/earth_brc_${tier}.jpg`, as: 'image', crossOrigin: 'anonymous' },
      { href: '/assets/textures/globe/moon_1024.jpg', as: 'image', crossOrigin: 'anonymous' },
    ];

    for (const asset of assets) {
      if (document.querySelector(`link[rel="preload"][href="${asset.href}"]`)) continue;
      const link = document.createElement('link');
      link.rel = 'preload';
      link.as = asset.as;
      link.href = asset.href;
      if (asset.crossOrigin) link.crossOrigin = asset.crossOrigin;
      document.head.appendChild(link);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', preloadCriticalAssets);
  } else {
    preloadCriticalAssets();
  }
}

initPerformanceOptimizations();
