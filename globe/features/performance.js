// performance.js - Lightweight non-blocking asset preloading for the globe
export function initPerformanceOptimizations() {
  function preloadCriticalAssets() {
    const assets = [
      {
        href: 'https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg',
        as: 'image',
        crossOrigin: 'anonymous',
      },
      {
        href: 'https://threejs.org/examples/textures/planets/moon_1024.jpg',
        as: 'image',
        crossOrigin: 'anonymous',
      },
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
