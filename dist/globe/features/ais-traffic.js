// ais-traffic.js - Real-Time AIS Traffic Layer feature
export function initAISTraffic() {
  let aisActive = false;
  let aisLayer = null;
  let aisSocket = null;
  let shipMarkers = new Map(); // mmsi -> {mesh, lastUpdate, data}
  let reconnectAttempts = 0;
  const MAX_RECONNECT_ATTEMPTS = 5;
  const RECONNECT_DELAY = 5000;
  
  // AIS data sources (free/public)
  const AIS_SOURCES = [
    {
      name: 'AISHub',
      url: 'wss://data.aishub.net/ws',
      requiresKey: true
    },
    {
      name: 'MarineTraffic',
      url: 'wss://services.marinetraffic.com/ws',
      requiresKey: true
    },
    {
      name: 'OpenAIS (Demo)',
      url: 'wss://stream.aisstream.io/v0/stream',
      requiresKey: true
    }
  ];
  
  // For demo, we'll simulate AIS data
  const DEMO_MODE = true;
  const DEMO_SHIPS = generateDemoShips();
  let demoInterval = null;
  
  function generateDemoShips() {
    const ships = [];
    const routes = [
      // Major shipping lanes
      { from: [35, -75], to: [51, -5], name: 'Transatlantic' },      // US East Coast to Europe
      { from: [30, -120], to: [35, 139], name: 'Transpacific' },     // US West Coast to Japan
      { from: [25, -80], to: [10, -75], name: 'Panama Canal' },      // Gulf to Caribbean
      { from: [1, 103], to: [30, 120], name: 'Malacca Strait' },     // Singapore to China
      { from: [30, 32], to: [40, 29], name: 'Suez Canal' },          // Suez to Mediterranean
      { from: [55, -5], to: [60, 10], name: 'North Sea' },           // UK to Norway
      { from: [22, 114], to: [25, 120], name: 'South China Sea' },   // Hong Kong to Taiwan
    ];
    
    const vesselTypes = [
      { type: 'cargo', color: '#e3b23c', size: 0.08 },
      { type: 'tanker', color: '#e8734a', size: 0.1 },
      { type: 'container', color: '#5ab9fc', size: 0.09 },
      { type: 'passenger', color: '#2dd4bf', size: 0.07 },
      { type: 'fishing', color: '#a78bfa', size: 0.05 }
    ];
    
    routes.forEach((route, routeIdx) => {
      // 3-5 ships per route
      const numShips = 3 + Math.floor(Math.random() * 3);
      for (let i = 0; i < numShips; i++) {
        const vesselType = vesselTypes[Math.floor(Math.random() * vesselTypes.length)];
        const progress = Math.random();
        
        const lat = route.from[0] + (route.to[0] - route.from[0]) * progress;
        const lon = route.from[1] + (route.to[1] - route.from[1]) * progress;
        
        // Calculate heading
        const dLon = (route.to[1] - route.from[1]) * Math.PI / 180;
        const lat1 = route.from[0] * Math.PI / 180;
        const lat2 = route.to[0] * Math.PI / 180;
        const y = Math.sin(dLon) * Math.cos(lat2);
        const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
        const heading = (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
        
        ships.push({
          mmsi: `demo_${routeIdx}_${i}`,
          name: `${vesselType.type.charAt(0).toUpperCase() + vesselType.type.slice(1)} ${route.name} ${i + 1}`,
          type: vesselType.type,
          lat,
          lon,
          heading,
          speed: 10 + Math.random() * 15, // 10-25 knots
          color: vesselType.color,
          size: vesselType.size,
          route: routeIdx,
          progress,
          lastUpdate: Date.now()
        });
      }
    });
    
    return ships;
  }
  
  function createAISUI() {
    // Add AIS toggle to controls
    const controls = document.getElementById('controls');
    if (!controls) return;
    
    const aisBtn = document.createElement('button');
    aisBtn.id = 'aisToggleBtn';
    aisBtn.type = 'button';
    aisBtn.title = 'Toggle live ship traffic (AIS)';
    aisBtn.setAttribute('aria-label', 'Toggle live ship traffic (AIS)');
    aisBtn.innerHTML = `
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:block;">
        <path d="M20 21c-1.39 0-2.78-.47-4-1.32-2.44 1.71-5.56 1.71-8 0C6.78 20.53 5.39 21 4 21H2v2h2c1.38 0 2.74-.35 4-.99 2.52 1.29 5.48 1.29 8 0 1.26.65 2.62.99 4 .99h2v-2h-2zM3.95 19H4c1.6 0 3.02-.88 4-2 .98 1.12 2.4 2 4 2s3.02-.88 4-2c.98 1.12 2.4 2 4 2h.05l1.89-6.68c.08-.26.06-.54-.06-.78s-.34-.42-.6-.5L20 11v-1.5c0-.83-.67-1.5-1.5-1.5.05-.22.1-.47.1-.73 0-1.42-1.36-2.61-3.07-2.74l-2.03-3.05c-.15-.22-.4-.36-.68-.4-.27-.04-.55.04-.76.22L9 4.3V3H6v1.94L3.84 6.78c-.26.22-.38.56-.3.89l.86 3.44C4.16 11.23 4 11.36 4 11.53c0 .17.06.33.17.44l.8 1.07.03.04L3.95 19z"/>
      </svg>
    `;
    aisBtn.style.cssText = `
      width: 38px;
      height: 38px;
      background: var(--panel);
      backdrop-filter: blur(12px);
      border: 1px solid var(--globe-line);
      color: var(--globe-text);
      border-radius: var(--r-md);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all .15s ease;
    `;
    
    aisBtn.addEventListener('mouseenter', () => {
      aisBtn.style.borderColor = 'var(--line-bright)';
      aisBtn.style.color = 'var(--p-accent)';
    });
    aisBtn.addEventListener('mouseleave', () => {
      if (!aisActive) {
        aisBtn.style.borderColor = 'var(--globe-line)';
        aisBtn.style.color = 'var(--globe-text)';
      }
    });
    
    // Add to controls (before reset button)
    const resetBtn = document.getElementById('resetBtn');
    if (resetBtn && resetBtn.parentNode) {
      resetBtn.parentNode.insertBefore(aisBtn, resetBtn);
    }
    
    // Create legend entry for AIS
    const legend = document.getElementById('legend');
    if (legend) {
      const aisLegend = document.createElement('div');
      aisLegend.className = 'li';
      aisLegend.id = 'aisLegend';
      aisLegend.style.display = 'none';
      aisLegend.innerHTML = `
        <svg class="sw" viewBox="0 0 24 24">
          <path d="M20 21c-1.39 0-2.78-.47-4-1.32-2.44 1.71-5.56 1.71-8 0C6.78 20.53 5.39 21 4 21H2v2h2c1.38 0 2.74-.35 4-.99 2.52 1.29 5.48 1.29 8 0 1.26.65 2.62.99 4 .99h2v-2h-2zM3.95 19H4c1.6 0 3.02-.88 4-2 .98 1.12 2.4 2 4 2s3.02-.88 4-2c.98 1.12 2.4 2 4 2h.05l1.89-6.68c.08-.26.06-.54-.06-.78s-.34-.42-.6-.5L20 11v-1.5c0-.83-.67-1.5-1.5-1.5.05-.22.1-.47.1-.73 0-1.42-1.36-2.61-3.07-2.74l-2.03-3.05c-.15-.22-.4-.36-.68-.4-.27-.04-.55.04-.76.22L9 4.3V3H6v1.94L3.84 6.78c-.26.22-.38.56-.3.89l.86 3.44C4.16 11.23 4 11.36 4 11.53c0 .17.06.33.17.44l.8 1.07.03.04L3.95 19z" fill="var(--p-accent)" opacity=".9" />
        </svg>Live Traffic
      `;
      legend.appendChild(aisLegend);
    }
    
    aisBtn.addEventListener('click', () => {
      if (aisActive) {
        stopAIS();
      } else {
        startAIS();
      }
    });
  }
  
  function startAIS() {
    if (!globeGroup || !THREE) return;
    
    aisActive = true;
    const aisBtn = document.getElementById('aisToggleBtn');
    const aisLegend = document.getElementById('aisLegend');
    
    if (aisBtn) {
      aisBtn.classList.add('on');
      aisBtn.style.borderColor = 'var(--line-bright)';
      aisBtn.style.color = 'var(--p-accent)';
    }
    if (aisLegend) aisLegend.style.display = 'flex';
    
    // Create AIS layer group
    aisLayer = new THREE.Group();
    aisLayer.name = 'AIS-Traffic';
    globeGroup.add(aisLayer);
    
    if (DEMO_MODE) {
      startDemoAIS();
    } else {
      connectToAISStream();
    }
  }
  
  function stopAIS() {
    aisActive = false;
    const aisBtn = document.getElementById('aisToggleBtn');
    const aisLegend = document.getElementById('aisLegend');
    
    if (aisBtn) {
      aisBtn.classList.remove('on');
      aisBtn.style.borderColor = 'var(--globe-line)';
      aisBtn.style.color = 'var(--globe-text)';
    }
    if (aisLegend) aisLegend.style.display = 'none';
    
    if (demoInterval) {
      clearInterval(demoInterval);
      demoInterval = null;
    }
    
    if (aisSocket) {
      aisSocket.close();
      aisSocket = null;
    }
    
    if (aisLayer) {
      aisLayer.clear();
      globeGroup.remove(aisLayer);
      aisLayer = null;
    }
    
    shipMarkers.clear();
  }
  
  function startDemoAIS() {
    // Create ship markers for demo ships
    DEMO_SHIPS.forEach(ship => createShipMarker(ship));
    
    // Animate ships along routes
    demoInterval = setInterval(() => {
      updateDemoShips();
    }, 1000); // Update every second
  }
  
  function createShipMarker(ship) {
    const RADIUS = 5;
    const pos = latLonToVector3(ship.lat, ship.lon, RADIUS * 1.008);
    
    // Create ship geometry (simple triangle/arrow)
    const geometry = new THREE.BufferGeometry();
    const size = ship.size;
    const vertices = new Float32Array([
      0, size * 2, 0,        // nose
      -size, -size, 0,       // left
      size, -size, 0         // right
    ]);
    geometry.setAttribute('position', new THREE.BufferAttribute(vertices, 3));
    
    const material = new THREE.MeshBasicMaterial({
      color: parseInt(ship.color.replace('#', '0x')),
      transparent: true,
      opacity: 0.9,
      side: THREE.DoubleSide,
      depthTest: true
    });
    
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.copy(pos);
    mesh.rotation.z = -ship.heading * Math.PI / 180;
    mesh.userData = { ...ship, isAIS: true };
    
    // Add glow effect
    const glowGeometry = new THREE.RingGeometry(size * 1.5, size * 3, 16);
    const glowMaterial = new THREE.MeshBasicMaterial({
      color: parseInt(ship.color.replace('#', '0x')),
      transparent: true,
      opacity: 0.2,
      side: THREE.DoubleSide,
      depthWrite: false
    });
    const glow = new THREE.Mesh(glowGeometry, glowMaterial);
    glow.position.copy(pos);
    glow.rotation.x = -Math.PI / 2;
    glow.userData.isAISGlow = true;
    
    aisLayer.add(mesh);
    aisLayer.add(glow);
    
    shipMarkers.set(ship.mmsi, { mesh, glow, lastUpdate: Date.now(), data: ship });
  }
  
  function updateDemoShips() {
    if (!aisActive || !aisLayer) return;
    
    const RADIUS = 5;
    const routes = [
      { from: [35, -75], to: [51, -5] },
      { from: [30, -120], to: [35, 139] },
      { from: [25, -80], to: [10, -75] },
      { from: [1, 103], to: [30, 120] },
      { from: [30, 32], to: [40, 29] },
      { from: [55, -5], to: [60, 10] },
      { from: [22, 114], to: [25, 120] }
    ];
    
    DEMO_SHIPS.forEach(ship => {
      const route = routes[ship.route];
      if (!route) return;
      
      // Move ship along route
      const speedKnots = ship.speed; // knots
      const speedDegPerSec = speedKnots / 3600 * 1.852 / 111; // degrees per second (rough)
      ship.progress += speedDegPerSec * 1; // 1 second interval
      
      // Loop back to start
      if (ship.progress > 1) ship.progress = 0;
      
      // Calculate new position
      ship.lat = route.from[0] + (route.to[0] - route.from[0]) * ship.progress;
      ship.lon = route.from[1] + (route.to[1] - route.from[1]) * ship.progress;
      
      // Update heading
      const dLon = (route.to[1] - route.from[1]) * Math.PI / 180;
      const lat1 = route.from[0] * Math.PI / 180;
      const lat2 = route.to[0] * Math.PI / 180;
      const y = Math.sin(dLon) * Math.cos(lat2);
      const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
      ship.heading = (Math.atan2(y, x) * 180 / Math.PI + 360) % 360;
      
      // Update marker
      const marker = shipMarkers.get(ship.mmsi);
      if (marker) {
        const pos = latLonToVector3(ship.lat, ship.lon, RADIUS * 1.008);
        marker.mesh.position.copy(pos);
        marker.mesh.rotation.z = -ship.heading * Math.PI / 180;
        marker.glow.position.copy(pos);
        marker.data = { ...ship };
        marker.lastUpdate = Date.now();
      }
    });
  }
  
  function connectToAISStream() {
    // In production, connect to real AIS WebSocket
    // For now, show a message that it requires an API key
    console.log('AIS Stream connection would require API key');
    showToast('AIS live traffic requires API key. Using demo mode.');
    startDemoAIS();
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
  
  // Initialize when globe and data are ready
  function waitForGlobe() {
    if (typeof THREE !== 'undefined' && typeof globeGroup !== 'undefined' && globeGroup && typeof INCIDENTS_CLEAN !== 'undefined') {
      createAISUI();
    } else {
      setTimeout(waitForGlobe, 100);
    }
  }
  
  waitForGlobe();
}

// Auto-initialize when DOM ready (will wait for globe inside)
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initAISTraffic);
} else {
  initAISTraffic();
}