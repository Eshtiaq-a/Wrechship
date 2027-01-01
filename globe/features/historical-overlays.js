// historical-overlays.js - Historical Map Overlays (Time-Travel) feature
export function initHistoricalOverlays() {
  // Historical coastline data (simplified)
  const HISTORICAL_COASTLINES = {
    2024: { name: 'Present Day', color: '#5ab9fc', opacity: 0.8 },
    1914: { name: 'WWI Era (1914)', color: '#e8734a', opacity: 0.6 },
    1800: { name: 'Napoleonic Era (1800)', color: '#e3b23c', opacity: 0.5 },
    1700: { name: 'Early Modern (1700)', color: '#a78bfa', opacity: 0.4 }
  };
  
  let activeOverlay = '2024';
  let overlayMeshes = {};
  let coastlineData = null;
  
  // Create UI controls
  function createOverlayControls() {
    const controlsContainer = document.createElement('div');
    controlsContainer.id = 'historicalOverlayControls';
    controlsContainer.style.cssText = `
      margin-top: 14px;
      padding: 12px;
      background: var(--globe-bg);
      border: 1px solid var(--globe-line);
      border-radius: var(--r-md);
    `;
    
    controlsContainer.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
        <strong style="font-family: var(--font-mono); font-size: 11px; color: var(--p-accent); text-transform: uppercase; letter-spacing: 0.05em;">
          Historical Coastlines
        </strong>
      </div>
      <div id="overlayOptions" style="display: flex; flex-wrap: wrap; gap: 6px;"></div>
      <div id="overlayOpacity" style="margin-top: 12px; display: none;">
        <label style="display: flex; align-items: center; gap: 8px; font-family: var(--font-mono); font-size: 11px; color: var(--text-dim);">
          Opacity
          <input type="range" id="overlayOpacitySlider" min="0" max="100" value="60" style="flex: 1; accent-color: var(--p-accent);">
          <span id="overlayOpacityValue" style="width: 30px;">60%</span>
        </label>
      </div>
    `;
    
    // Insert after year row
    const yearRow = document.querySelector('.yearRow');
    if (yearRow && yearRow.parentNode) {
      yearRow.parentNode.insertBefore(controlsContainer, yearRow.nextSibling);
    }
    
    // Create era buttons
    const optionsEl = controlsContainer.querySelector('#overlayOptions');
    Object.entries(HISTORICAL_COASTLINES).forEach(([year, meta]) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.year = year;
      btn.textContent = meta.name;
      btn.style.cssText = `
        padding: 6px 12px;
        border-radius: var(--r-sm);
        border: 1px solid var(--globe-line);
        background: ${year === '2024' ? 'var(--globe-bg)' : 'transparent'};
        color: ${meta.color};
        font-family: var(--font-mono);
        font-size: 10.5px;
        cursor: pointer;
        transition: all .15s ease;
        text-transform: uppercase;
        letter-spacing: 0.04em;
      `;
      
      if (year === '2024') {
        btn.style.borderColor = meta.color;
        btn.style.background = `${meta.color}20`;
      }
      
      btn.addEventListener('click', () => selectOverlay(year));
      btn.addEventListener('mouseenter', () => {
        btn.style.borderColor = meta.color;
      });
      btn.addEventListener('mouseleave', () => {
        if (year !== activeOverlay) {
          btn.style.borderColor = 'var(--globe-line)';
        }
      });
      
      optionsEl.appendChild(btn);
    });
    
    // Opacity slider
    const opacitySlider = controlsContainer.querySelector('#overlayOpacitySlider');
    const opacityValue = controlsContainer.querySelector('#overlayOpacityValue');
    opacitySlider.addEventListener('input', (e) => {
      const val = parseInt(e.target.value, 10);
      opacityValue.textContent = `${val}%`;
      setOverlayOpacity(val / 100);
    });
    
    return controlsContainer;
  }
  
  function selectOverlay(year) {
    activeOverlay = year;
    
    // Update button styles
    document.querySelectorAll('#overlayOptions button').forEach(btn => {
      const y = btn.dataset.year;
      const meta = HISTORICAL_COASTLINES[y];
      if (y === year) {
        btn.style.background = `${meta.color}20`;
        btn.style.borderColor = meta.color;
      } else {
        btn.style.background = 'transparent';
        btn.style.borderColor = 'var(--globe-line)';
      }
    });
    
    // Show/hide opacity control & pause rotation for historical inspection
    const opacityControl = document.getElementById('overlayOpacity');
    if (year !== '2024') {
      opacityControl.style.display = 'block';
      if (typeof window.pauseGlobeRotation === 'function') {
        window.pauseGlobeRotation(`${HISTORICAL_COASTLINES[year].name}`);
      }
    } else {
      opacityControl.style.display = 'none';
    }
    
    // Update overlay visibility
    updateOverlayVisibility();
  }
  
  function setOverlayOpacity(opacity) {
    const group = overlayMeshes[activeOverlay];
    if (!group) return;
    if (group.material) {
      group.material.opacity = opacity;
      group.material.needsUpdate = true;
    } else if (group.children) {
      group.children.forEach((child) => {
        if (child.material) {
          child.material.opacity = opacity;
          child.material.needsUpdate = true;
        }
      });
    }
  }
  
  function updateOverlayVisibility() {
    Object.keys(overlayMeshes).forEach(year => {
      if (overlayMeshes[year]) {
        overlayMeshes[year].visible = (year === activeOverlay);
      }
    });
  }
  
  // Generate coastline geometry from simplified data
  async function loadCoastlines() {
    // Create simplified coastline geometry for each era
    // In production, this would load from GeoJSON files
    // For now, we'll generate a wireframe representation
    
    if (typeof THREE === 'undefined' || !globeGroup) return;
    
    const RADIUS = 5;
    
    // Load coastlines for each era
    for (const [year, meta] of Object.entries(HISTORICAL_COASTLINES)) {
      if (year === '2024') continue; // Present day is the base globe
      
      const coastlineGroup = new THREE.Group();
      coastlineGroup.name = `coastline-${year}`;
      coastlineGroup.visible = false;
      
      // Create wireframe coastline lines
      const lineMaterial = new THREE.LineBasicMaterial({
        color: parseInt(meta.color.replace('#', '0x')),
        transparent: true,
        opacity: meta.opacity,
        depthTest: true,
        depthWrite: false
      });
      
      // Generate simplified continental outlines (major landmasses only)
      // These are very rough approximations for visualization
      const continents = generateSimplifiedContinents(year);
      
      continents.forEach(continent => {
        if (continent.length < 2) return;
        
        const points = continent.map(([lon, lat]) => latLonToVector3(lat, lon, RADIUS * 1.012));
        const geometry = new THREE.BufferGeometry().setFromPoints(points);
        const line = new THREE.Line(geometry, lineMaterial.clone());
        coastlineGroup.add(line);
      });
      
      globeGroup.add(coastlineGroup);
      overlayMeshes[year] = coastlineGroup;
    }
    
    // Create controls after loading
    createOverlayControls();
  }
  
  // Generate simplified continental outlines for different eras
  function generateSimplifiedContinents(year) {
    const yearNum = parseInt(year, 10);
    
    // Base continents (very rough, just for visual effect)
    const baseContinents = {
      // North America
      na: [
        [-168, 65], [-140, 70], [-120, 70], [-100, 70], [-80, 65], [-70, 60],
        [-60, 55], [-65, 50], [-70, 45], [-80, 42], [-90, 30], [-95, 25],
        [-97, 19], [-100, 15], [-110, 20], [-120, 30], [-130, 40], [-140, 50],
        [-155, 55], [-168, 65]
      ],
      // South America
      sa: [
        [-80, 12], [-70, 10], [-60, 5], [-55, 0], [-50, -5], [-45, -10],
        [-40, -15], [-35, -20], [-40, -25], [-45, -30], [-50, -35],
        [-55, -40], [-60, -45], [-65, -50], [-70, -52], [-75, -50],
        [-80, -45], [-82, -35], [-81, -25], [-80, -15], [-81, -5],
        [-80, 2], [-79, 8], [-79, 12]
      ],
      // Europe
      eu: [
        [-10, 36], [-5, 40], [0, 42], [5, 45], [10, 50], [20, 55],
        [30, 60], [40, 65], [50, 70], [60, 70], [40, 60], [30, 50],
        [25, 45], [20, 40], [15, 38], [10, 36], [5, 35], [0, 36],
        [-5, 37], [-10, 38], [-10, 36]
      ],
      // Africa
      af: [
        [-17, 37], [-10, 35], [0, 35], [10, 32], [20, 30], [30, 25],
        [40, 20], [45, 15], [40, 10], [35, 5], [30, 0], [25, -5],
        [20, -10], [15, -15], [10, -20], [5, -25], [0, -30], [-5, -34],
        [-10, -35], [-15, -35], [-20, -35], [-20, -30], [-18, -20],
        [-15, -10], [-18, 5], [-17, 15], [-17, 25], [-17, 37]
      ],
      // Asia
      as: [
        [30, 35], [40, 40], [50, 45], [60, 50], [70, 55], [80, 60],
        [90, 65], [100, 60], [110, 55], [120, 50], [130, 45], [140, 40],
        [135, 35], [130, 30], [120, 25], [110, 20], [100, 15], [90, 10],
        [80, 5], [70, 0], [60, -5], [50, -10], [40, -5], [30, 0],
        [25, 10], [30, 20], [35, 30], [30, 35]
      ],
      // Australia
      au: [
        [110, -10], [120, -10], [130, -12], [140, -15], [145, -20],
        [150, -25], [150, -30], [145, -35], [140, -38], [135, -39],
        [130, -35], [120, -30], [115, -25], [110, -20], [110, -10]
      ]
    };
    
    // Apply historical modifications
    const continents = [];
    
    // For different eras, modify coastlines slightly
    let scale = 1.0;
    if (yearNum <= 1700) scale = 1.02; // Slightly different coastlines
    else if (yearNum <= 1800) scale = 1.01;
    else if (yearNum <= 1914) scale = 1.005;
    
    Object.values(baseContinents).forEach(cont => {
      const modified = cont.map(([lat, lon]) => [lat * scale, lon]);
      continents.push(modified);
    });
    
    return continents;
  }
  
  function latLonToVector3(lat, lon, radius) {
    const phi = (90 - lat) * Math.PI / 180;
    const theta = (lon + 180) * Math.PI / 180;
    return new THREE.Vector3(
      -radius * Math.sin(phi) * Math.cos(theta),
      radius * Math.cos(phi),
      radius * Math.sin(phi) * Math.sin(theta)
    );
  }
  
  // Initialize when Three.js, globe, and data are ready
  function waitForGlobe() {
    if (typeof THREE !== 'undefined' && typeof globeGroup !== 'undefined' && globeGroup && typeof INCIDENTS_CLEAN !== 'undefined') {
      loadCoastlines();
    } else {
      setTimeout(waitForGlobe, 100);
    }
  }
  
  waitForGlobe();
}

// Auto-initialize when DOM ready (will wait for globe inside)
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initHistoricalOverlays);
} else {
  initHistoricalOverlays();
}