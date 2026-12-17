// collections.js - Shareable Collections + Embed Widget feature
export function initCollections() {
  // Add share button to sidebar header
  const sidebarHeader = document.querySelector('.listHead');
  if (!sidebarHeader) return;
  
  const shareBtn = document.createElement('button');
  shareBtn.id = 'shareCollectionBtn';
  shareBtn.type = 'button';
  shareBtn.title = 'Share current view as collection';
  shareBtn.setAttribute('aria-label', 'Share current view as collection');
  shareBtn.innerHTML = `
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:block;">
      <circle cx="18" cy="5" r="3"></circle>
      <circle cx="6" cy="19" r="3"></circle>
      <path d="M22 17a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v6"></path>
    </svg>
  `;
  shareBtn.style.cssText = `
    background: var(--panel);
    border: 1px solid var(--globe-line);
    border-radius: var(--r-sm);
    color: var(--text-dim);
    cursor: pointer;
    padding: 6px 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: all .15s ease;
  `;
  
  shareBtn.addEventListener('mouseenter', () => {
    shareBtn.style.borderColor = 'var(--line-bright)';
    shareBtn.style.color = 'var(--p-accent)';
  });
  shareBtn.addEventListener('mouseleave', () => {
    shareBtn.style.borderColor = 'var(--globe-line)';
    shareBtn.style.color = 'var(--text-dim)';
  });
  
  // Insert before sort select
  const sortSelect = document.getElementById('sortSelect');
  if (sortSelect && sortSelect.parentNode) {
    sortSelect.parentNode.insertBefore(shareBtn, sortSelect);
  }
  
  function getStateParams() {
    const params = new URLSearchParams();
    
    // Filters
    if (typeof activeFilters !== 'undefined') {
      const active = Array.from(activeFilters);
      if (active.length < Object.keys(CLASS_META).length) {
        params.set('filters', active.join(','));
      }
    }
    
    // Year range, search term, selected wreck
    const state = typeof getGlobeState === 'function' ? getGlobeState() : {};
    const curYearFrom = state.yearFrom ?? (typeof yearFrom !== 'undefined' ? yearFrom : 0);
    const curYearTo = state.yearTo ?? (typeof yearTo !== 'undefined' ? yearTo : 2026);
    const curSearch = state.searchTerm ?? (typeof searchTerm !== 'undefined' ? searchTerm : '');
    const curSelected = state.selectedIncident ?? (typeof selectedIncident !== 'undefined' ? selectedIncident : null);

    if (curYearFrom > 0) {
      params.set('yearFrom', curYearFrom);
    }
    if (curYearTo < 2026) {
      params.set('yearTo', curYearTo);
    }
    
    // Search term
    if (curSearch) {
      params.set('q', curSearch);
    }
    
    // Camera position
    if (typeof globeGroup !== 'undefined' && globeGroup) {
      params.set('lat', (-globeGroup.rotation.x * 180 / Math.PI).toFixed(2));
      params.set('lon', (-(globeGroup.rotation.y + Math.PI/2) * 180 / Math.PI).toFixed(2));
      params.set('zoom', camera?.position?.z?.toFixed(1) || '13');
    }
    
    // Selected wreck
    if (curSelected) {
      params.set('wreck', curSelected.name);
    }
    
    return params;
  }
  
  function buildShareUrl() {
    const params = getStateParams();
    return `${window.location.origin}/globe/?${params.toString()}`;
  }
  
  function buildEmbedUrl() {
    const params = getStateParams();
    params.set('embed', 'true');
    return `${window.location.origin}/embed/?${params.toString()}`;
  }
  
  async function shareCollection() {
    const url = buildShareUrl();
    
    // Update meta tags for social sharing
    updateSocialMeta(url);
    
    // Try Web Share API
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'Wreckship Globe Collection',
          text: 'Explore this curated collection of shipwrecks on the interactive 3D globe',
          url: url
        });
        return;
      } catch (err) {
        if (err.name !== 'AbortError') console.warn('Share failed:', err);
      }
    }
    
    // Fallback: copy to clipboard
    try {
      await navigator.clipboard.writeText(url);
      showToast('Collection link copied to clipboard!');
    } catch (err) {
      // Last resort: prompt with URL
      prompt('Copy this link:', url);
    }
  }
  
  function updateSocialMeta(url) {
    const title = 'Wreckship Globe Collection';
    const desc = 'Explore this curated collection of shipwrecks on the interactive 3D globe';
    const img = 'https://www.wreckship.me/assets/social/og-default.png';
    
    // Update Open Graph
    updateMeta('og:url', url);
    updateMeta('og:title', title);
    updateMeta('og:description', desc);
    updateMeta('og:image', img);
    
    // Update Twitter
    updateMeta('twitter:url', url);
    updateMeta('twitter:title', title);
    updateMeta('twitter:description', desc);
    updateMeta('twitter:image', img);
  }
  
  function updateMeta(name, content) {
    let meta = document.querySelector(`meta[property="${name}"], meta[name="${name}"]`);
    if (meta) {
      meta.setAttribute('content', content);
    }
  }
  
  function showEmbedDialog() {
    const embedUrl = buildEmbedUrl();
    
    const modal = document.createElement('div');
    modal.style.cssText = `
      position: fixed;
      inset: 0;
      background: rgba(0,0,0,0.8);
      z-index: 1000;
      display: flex;
      align-items: center;
      justify-content: center;
      backdrop-filter: blur(4px);
    `;
    
    modal.innerHTML = `
      <div style="
        background: var(--panel-solid);
        border: 1px solid var(--globe-line);
        border-radius: var(--r-lg);
        padding: 24px;
        max-width: 560px;
        width: 90%;
        max-height: 80vh;
        overflow-y: auto;
      ">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
          <h3 style="margin: 0; font-family: var(--font-display); font-size: 18px;">Embed This View</h3>
          <button id="closeEmbedModal" style="background: none; border: none; color: var(--text-dim); cursor: pointer; font-size: 24px; line-height: 1;">✕</button>
        </div>
        
        <p style="color: var(--text-dim); margin-bottom: 16px; font-size: 14px;">
          Copy this iframe code to embed the current globe view on your website:
        </p>
        
        <div style="background: var(--globe-bg); border: 1px solid var(--globe-line); border-radius: var(--r-md); padding: 12px; font-family: var(--font-mono); font-size: 12px; overflow-x: auto; margin-bottom: 16px;">
          <code>&lt;iframe 
  src="${embedUrl}"
  width="100%" 
  height="500" 
  frameborder="0"
  style="border-radius: var(--r-lg);"
  allowfullscreen&gt;&lt;/iframe&gt;</code>
        </div>
        
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          <button id="copyEmbedCode" class="btn btn--secondary" style="font-size: 12px; padding: 8px 16px;">Copy Embed Code</button>
          <button id="copyEmbedUrl" class="btn btn--secondary" style="font-size: 12px; padding: 8px 16px;">Copy URL Only</button>
          <button id="previewEmbed" class="btn btn--primary" style="font-size: 12px; padding: 8px 16px;">Preview</button>
        </div>
        
        <details style="margin-top: 16px; color: var(--text-dim); font-size: 13px;">
          <summary style="cursor: pointer; font-family: var(--font-mono); text-transform: uppercase; letter-spacing: 0.05em;">Embed Options</summary>
          <div style="margin-top: 12px; display: grid; gap: 8px; font-size: 12px;">
            <label style="display: flex; align-items: center; gap: 8px;">
              <input type="checkbox" id="embedAutoRotate" checked> Auto-rotate
            </label>
            <label style="display: flex; align-items: center; gap: 8px;">
              <input type="checkbox" id="embedShowSidebar" checked> Show sidebar
            </label>
            <label style="display: flex; align-items: center; gap: 8px;">
              <input type="checkbox" id="embedShowLegend" checked> Show legend
            </label>
            <label style="display: flex; align-items: center; gap: 8px;">
              <input type="checkbox" id="embedShowControls" checked> Show controls
            </label>
          </div>
        </details>
      </div>
    `;
    
    document.body.appendChild(modal);
    
    modal.querySelector('#closeEmbedModal').onclick = () => modal.remove();
    modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
    
    modal.querySelector('#copyEmbedCode').onclick = async () => {
      const code = `<iframe src="${embedUrl}" width="100%" height="500" frameborder="0" style="border-radius: var(--r-lg);" allowfullscreen></iframe>`;
      await navigator.clipboard.writeText(code);
      showToast('Embed code copied!');
    };
    
    modal.querySelector('#copyEmbedUrl').onclick = async () => {
      await navigator.clipboard.writeText(embedUrl);
      showToast('Embed URL copied!');
    };
    
    modal.querySelector('#previewEmbed').onclick = () => {
      window.open(embedUrl, '_blank');
    };
  }
  
  function showToast(message) {
    const toast = document.createElement('div');
    toast.textContent = message;
    toast.style.cssText = `
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%) translateY(100px);
      background: var(--panel-solid);
      border: 1px solid var(--line-bright);
      color: var(--p-accent);
      padding: 12px 24px;
      border-radius: var(--r-md);
      font-family: var(--font-mono);
      font-size: 12px;
      z-index: 1001;
      animation: toastIn 0.3s cubic-bezier(.19, 1, .22, 1) forwards;
    `;
    
    const style = document.createElement('style');
    style.textContent = `
      @keyframes toastIn { to { transform: translateX(-50%) translateY(0); } }
      @keyframes toastOut { to { transform: translateX(-50%) translateY(100px); opacity: 0; } }
    `;
    document.head.appendChild(style);
    
    document.body.appendChild(toast);
    
    setTimeout(() => {
      toast.style.animation = 'toastOut 0.3s cubic-bezier(.19, 1, .22, 1) forwards';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  }
  
  shareBtn.addEventListener('click', () => {
    const menu = document.createElement('div');
    menu.style.cssText = `
      position: fixed;
      top: ${shareBtn.getBoundingClientRect().bottom + 8}px;
      right: 24px;
      background: var(--panel-solid);
      border: 1px solid var(--globe-line);
      border-radius: var(--r-md);
      box-shadow: 0 8px 32px rgba(0,0,0,0.4);
      z-index: 100;
      min-width: 200px;
      overflow: hidden;
    `;
    
    menu.innerHTML = `
      <button data-action="share" style="width: 100%; text-align: left; padding: 12px 16px; background: none; border: none; color: var(--globe-text); font-family: var(--font-text); font-size: 13px; cursor: pointer; display: flex; align-items: center; gap: 8px; border-bottom: 1px solid var(--globe-line);">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="19" r="3"/><path d="M22 17a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v6"/></svg>
        Share Collection Link
      </button>
      <button data-action="embed" style="width: 100%; text-align: left; padding: 12px 16px; background: none; border: none; color: var(--globe-text); font-family: var(--font-text); font-size: 13px; cursor: pointer; display: flex; align-items: center; gap: 8px;">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/></svg>
        Get Embed Code
      </button>
    `;
    
    document.body.appendChild(menu);
    
    const closeMenu = () => menu.remove();
    menu.querySelector('[data-action="share"]').onclick = () => { closeMenu(); shareCollection(); };
    menu.querySelector('[data-action="embed"]').onclick = () => { closeMenu(); showEmbedDialog(); };
    
    document.addEventListener('click', function closeOnClickOutside(e) {
      if (!menu.contains(e.target) && e.target !== shareBtn) {
        closeMenu();
        document.removeEventListener('click', closeOnClickOutside);
      }
    });
  });
  
  // Restore state from URL on load
  function restoreFromUrl() {
    const params = new URLSearchParams(window.location.search);
    
    // Restore filters (mutate Set in-place so globe IIFE sees updates)
    if (params.has('filters') && typeof activeFilters !== 'undefined' && typeof CLASS_META !== 'undefined') {
      const filters = params.get('filters').split(',').filter(f => CLASS_META[f]);
      if (filters.length > 0) {
        activeFilters.clear();
        filters.forEach(f => activeFilters.add(f));
        if (typeof syncChips === 'function') syncChips();
      }
    }
    
    // Restore year range
    const nextFrom = params.has('yearFrom') ? parseInt(params.get('yearFrom'), 10) : undefined;
    const nextTo = params.has('yearTo') ? parseInt(params.get('yearTo'), 10) : undefined;
    if ((nextFrom !== undefined || nextTo !== undefined) && typeof setGlobeYearRange === 'function') {
      setGlobeYearRange(nextFrom, nextTo);
    }
    
    // Restore search
    if (params.has('q') && typeof setGlobeSearch === 'function') {
      setGlobeSearch(params.get('q'));
    }
    
    // Restore camera position
    if (params.has('lat') && params.has('lon') && typeof globeGroup !== 'undefined' && typeof camera !== 'undefined') {
      const lat = parseFloat(params.get('lat'));
      const lon = parseFloat(params.get('lon'));
      const zoom = parseFloat(params.get('zoom') || '13');
      
      if (!isNaN(lat) && !isNaN(lon)) {
        globeGroup.rotation.x = -lat * Math.PI / 180;
        globeGroup.rotation.y = -(lon + 90) * Math.PI / 180;
        camera.position.z = zoom;
        if (typeof updateMarkerSizes === 'function') updateMarkerSizes();
      }
    }
    
    // Restore selected wreck
    if (params.has('wreck') && typeof findIncidentFromQuery === 'function' && typeof selectIncident === 'function') {
      const inc = findIncidentFromQuery(params.get('wreck'));
      if (inc) selectIncident(inc, true);
    }
    
    // Refresh UI after restoration
    if (typeof refreshUI === 'function') refreshUI();
  }
  
  // Initialize on load
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', restoreFromUrl);
  } else {
    restoreFromUrl();
  }
}

// Wait for globe data (INCIDENTS_CLEAN, CLASS_META, activeFilters, etc.) to be ready
function waitForGlobeData() {
  return new Promise((resolve) => {
    function check() {
      if (typeof INCIDENTS_CLEAN !== 'undefined' && typeof CLASS_META !== 'undefined' && typeof activeFilters !== 'undefined') {
        resolve();
      } else {
        setTimeout(check, 100);
      }
    }
    check();
  });
}

// Auto-initialize when globe data is ready
async function initWhenReady() {
  await waitForGlobeData();
  initCollections();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initWhenReady);
} else {
  initWhenReady();
}