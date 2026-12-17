// near-me.js - "Wrecks Near Me" feature with geolocation
export function initNearMe() {
  const btn = document.createElement('button');
  btn.id = 'nearMeBtn';
  btn.className = 'chip';
  btn.style.marginLeft = 'auto';
  btn.innerHTML = '<span class="sw" style="background:var(--p-accent)"></span>Near Me';
  btn.title = 'Find wrecks near your location';
  btn.setAttribute('aria-label', 'Find wrecks near your location');
  
  // Insert after filter chips
  const filterChips = document.getElementById('filterChips');
  if (filterChips) {
    filterChips.appendChild(btn);
  }
  
  let nearMeActive = false;
  let userLocation = null;
  let nearMeResults = [];
  let nearMePanel = null;
  
  function haversine(lat1, lon1, lat2, lon2) {
    const R = 6371; // Earth radius in km
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
              Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
              Math.sin(dLon/2) * Math.sin(dLon/2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
  }
  
  function showNearMePanel(wrecks) {
    // Remove existing panel
    if (nearMePanel) nearMePanel.remove();
    
    nearMePanel = document.createElement('div');
    nearMePanel.id = 'nearMePanel';
    nearMePanel.style.cssText = `
      margin-top: 14px;
      padding: 12px;
      background: var(--globe-bg);
      border: 1px solid var(--globe-line);
      border-radius: var(--r-md);
      max-height: 300px;
      overflow-y: auto;
    `;
    
    if (wrecks.length === 0) {
      nearMePanel.innerHTML = `
        <div style="color: var(--text-dim); font-family: var(--font-mono); font-size: 12px; text-align: center; padding: 20px;">
          No wrecks found within 500 km
        </div>
      `;
    } else {
      nearMePanel.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
          <strong style="font-family: var(--font-mono); font-size: 11px; color: var(--p-accent); text-transform: uppercase; letter-spacing: 0.05em;">
            ${wrecks.length} wrecks near you
          </strong>
          <button id="closeNearMe" style="background: none; border: none; color: var(--text-dim); cursor: pointer; font-size: 16px; line-height: 1;">✕</button>
        </div>
        <div id="nearMeList"></div>
      `;
      
      const listEl = nearMePanel.querySelector('#nearMeList');
      wrecks.forEach(wreck => {
        const row = document.createElement('div');
        row.className = 'row';
        row.style.cssText = 'padding: 8px; cursor: pointer; border-radius: var(--r-sm); transition: background .12s;';
        row.innerHTML = `
          <span class="sw" style="background: ${getClassColor(wreck.cls)}"></span>
          <div class="rt" style="flex: 1; min-width: 0;">
            <div class="nm" style="font-size: 13px; color: var(--globe-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${wreck.name}</div>
            <div class="yr" style="font-family: var(--font-mono); font-size: 10.5px; color: var(--text-dim);">
              ${wreck._year !== -Infinity ? wreck._year : 'Unknown'} · ${getClassLabel(wreck.cls)} · ${wreck.distance.toFixed(1)} km
            </div>
          </div>
        `;
        row.addEventListener('click', () => {
          if (typeof selectIncident === 'function') selectIncident(wreck, true);
          closeNearMePanel();
        });
        listEl.appendChild(row);
      });
      
      nearMePanel.querySelector('#closeNearMe').addEventListener('click', closeNearMePanel);
    }
    
    // Insert after year row
    const yearRow = document.querySelector('.yearRow');
    if (yearRow && yearRow.parentNode) {
      yearRow.parentNode.insertBefore(nearMePanel, yearRow.nextSibling);
    }
  }
  
  function closeNearMePanel() {
    if (nearMePanel) {
      nearMePanel.remove();
      nearMePanel = null;
    }
    nearMeActive = false;
    btn.classList.remove('active');
  }
  
  function getClassColor(cls) {
    const colors = {
      military: '#e8734a',
      ferry: '#2dd4bf',
      passenger_ferry: '#2dd4bf',
      submarine: '#a78bfa',
      submersible: '#7c5cbf',
      cargo: '#e3b23c',
      cargo_merchant: '#e3b23c',
      enviro: '#c98b4a',
      environmental: '#c98b4a',
      other: '#6b9080',
      unknown: '#999999'
    };
    return colors[cls] || colors.unknown;
  }
  
  function getClassLabel(cls) {
    const labels = {
      military: 'Military',
      ferry: 'Passenger/Ferry',
      passenger_ferry: 'Passenger/Ferry',
      submarine: 'Submarine',
      submersible: 'Submersible',
      cargo: 'Cargo/Merchant',
      cargo_merchant: 'Cargo/Merchant',
      enviro: 'Environmental',
      environmental: 'Environmental',
      other: 'Other',
      unknown: 'Unknown'
    };
    return labels[cls] || labels.unknown;
  }
  
  btn.addEventListener('click', async () => {
    if (nearMeActive) {
      closeNearMePanel();
      return;
    }
    
    btn.classList.add('active');
    btn.innerHTML = '<span class="sw" style="background:var(--p-accent); animation: spin 1s linear infinite;"></span>Locating...';
    
    if (!navigator.geolocation) {
      btn.innerHTML = '<span class="sw" style="background:#e8734a"></span>Not Supported';
      btn.title = 'Geolocation not supported';
      setTimeout(() => {
        btn.innerHTML = '<span class="sw" style="background:var(--p-accent)"></span>Near Me';
        btn.classList.remove('active');
      }, 2000);
      return;
    }
    
    navigator.geolocation.getCurrentPosition(
      (position) => {
        userLocation = {
          lat: position.coords.latitude,
          lon: position.coords.longitude
        };
        
        // Calculate distances for all filtered wrecks
        if (typeof INCIDENTS_CLEAN !== 'undefined' && typeof passesFilter !== 'undefined') {
          const filtered = INCIDENTS_CLEAN.filter(passesFilter);
          nearMeResults = filtered.map(wreck => {
            const distance = haversine(userLocation.lat, userLocation.lon, wreck.lat, wreck.lon);
            return { ...wreck, distance };
          })
          .filter(w => w.distance <= 500) // Within 500 km
          .sort((a, b) => a.distance - b.distance)
          .slice(0, 50); // Top 50 nearest
          
          showNearMePanel(nearMeResults);
          nearMeActive = true;
          btn.innerHTML = '<span class="sw" style="background:var(--p-accent)"></span>Near Me';
        }
      },
      (error) => {
        let msg = 'Location denied';
        if (error.code === error.PERMISSION_DENIED) msg = 'Permission denied';
        else if (error.code === error.POSITION_UNAVAILABLE) msg = 'Position unavailable';
        else if (error.code === error.TIMEOUT) msg = 'Timeout';
        
        btn.innerHTML = `<span class="sw" style="background:#e8734a"></span>${msg}`;
        btn.title = msg;
        setTimeout(() => {
          btn.innerHTML = '<span class="sw" style="background:var(--p-accent)"></span>Near Me';
          btn.classList.remove('active');
        }, 3000);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  });
  
  // Add spin animation
  const style = document.createElement('style');
  style.textContent = `
    @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
  `;
  document.head.appendChild(style);
}

// Wait for globe data (INCIDENTS_CLEAN, passesFilter) to be ready
function waitForGlobeData() {
  return new Promise((resolve) => {
    function check() {
      if (typeof INCIDENTS_CLEAN !== 'undefined' && typeof passesFilter !== 'undefined') {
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
  initNearMe();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initWhenReady);
} else {
  initWhenReady();
}