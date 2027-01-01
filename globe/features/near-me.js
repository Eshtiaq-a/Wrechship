// near-me.js - "Near Me" shipwreck finder with geolocation, smart radius & timezone fallback
const TZ_COORDS = {
  'Asia/Dhaka': [22.3569, 91.7832, 'Bangladesh coast'],
  'Asia/Kolkata': [18.922, 72.8347, 'India coast'],
  'Asia/Calcutta': [22.5726, 88.3639, 'Bay of Bengal'],
  'Asia/Manila': [14.5995, 120.9842, 'Philippines'],
  'Asia/Jakarta': [-6.2088, 106.8456, 'Indonesia'],
  'Asia/Singapore': [1.3521, 103.8198, 'Singapore Strait'],
  'Asia/Tokyo': [35.6762, 139.6503, 'Japan'],
  'Asia/Ho_Chi_Minh': [10.8231, 106.6297, 'Vietnam'],
  'Asia/Colombo': [6.9271, 79.8612, 'Sri Lanka'],
  'Europe/London': [51.5072, -0.1276, 'United Kingdom'],
  'Europe/Paris': [48.8566, 2.3522, 'France'],
  'Europe/Berlin': [53.5511, 9.9937, 'North Sea / Germany'],
  'Europe/Amsterdam': [52.3676, 4.9041, 'Netherlands'],
  'Europe/Rome': [41.9028, 12.4964, 'Italy / Mediterranean'],
  'Europe/Madrid': [40.4168, -3.7038, 'Spain'],
  'Europe/Stockholm': [59.3293, 18.0686, 'Baltic Sea'],
  'Europe/Oslo': [59.9139, 10.7522, 'Norway'],
  'America/New_York': [40.7128, -74.006, 'US East Coast'],
  'America/Chicago': [41.8781, -87.6298, 'Great Lakes / Gulf'],
  'America/Los_Angeles': [34.0522, -118.2437, 'US West Coast'],
  'America/Toronto': [43.6532, -79.3832, 'Great Lakes / Canada'],
  'America/Vancouver': [49.2827, -123.1207, 'Pacific Northwest'],
  'America/Sao_Paulo': [-23.5505, -46.6333, 'Brazil'],
  'Australia/Sydney': [-33.8688, 151.2093, 'Australia'],
  'Pacific/Auckland': [-36.8485, 174.7633, 'New Zealand'],
  'Africa/Johannesburg': [-33.9249, 18.4241, 'South Africa'],
};

function fallbackRegionFromTimezone() {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
    if (TZ_COORDS[tz]) {
      const [lat, lon, label] = TZ_COORDS[tz];
      return { lat, lon, label, approx: true };
    }
    const prefix = tz.split('/')[0];
    if (prefix === 'America') return { lat: 38.0, lon: -75.0, label: 'North Atlantic / Americas', approx: true };
    if (prefix === 'Europe') return { lat: 51.0, lon: 2.0, label: 'European waters', approx: true };
    if (prefix === 'Asia') return { lat: 14.5, lon: 110.0, label: 'Asian waters', approx: true };
    if (prefix === 'Australia' || prefix === 'Pacific') return { lat: -33.8, lon: 151.2, label: 'Pacific / Australia', approx: true };
    if (prefix === 'Africa') return { lat: -33.9, lon: 18.4, label: 'African coast', approx: true };
  } catch {}
  return { lat: 41.7255, lon: -49.9469, label: 'North Atlantic', approx: true };
}

export function initNearMe() {
  const btn = document.createElement('button');
  btn.id = 'nearMeBtn';
  btn.className = 'chip';
  btn.style.marginLeft = 'auto';
  btn.innerHTML = '<span class="sw" style="background:#2548f5"></span>Near Me';
  btn.title = 'Find shipwrecks near your location or country';
  btn.setAttribute('aria-label', 'Find shipwrecks near your location');

  const filterChips = document.getElementById('filterChips');
  if (filterChips) filterChips.appendChild(btn);

  let nearMeActive = false;
  let nearMePanel = null;

  function haversine(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dLat / 2) ** 2 +
              Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
              Math.sin(dLon / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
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
      unknown: '#999999',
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
      unknown: 'Unknown',
    };
    return labels[cls] || labels.unknown;
  }

  function closeNearMePanel() {
    if (nearMePanel) {
      nearMePanel.remove();
      nearMePanel = null;
    }
    nearMeActive = false;
    window._nearMeActive = false;
    btn.classList.remove('active');
    if (typeof window.highlightNearMeMarkers === 'function') {
      window.highlightNearMeMarkers(null);
    }
  }

  function showNearMePanel(wrecks, locInfo, radiusLabel) {
    if (nearMePanel) nearMePanel.remove();

    nearMePanel = document.createElement('div');
    nearMePanel.id = 'nearMePanel';
    nearMePanel.style.cssText = `
      margin-top: 12px;
      padding: 12px;
      background: rgba(13, 17, 28, 0.94);
      border: 1px solid rgba(37, 72, 245, 0.35);
      border-radius: 12px;
      max-height: 290px;
      overflow-y: auto;
      font-family: "Plus Jakarta Sans", "Inter", system-ui, sans-serif;
    `;

    const subtitle = locInfo.approx
      ? `Nearest wrecks to ${locInfo.label} (region estimate)`
      : `${wrecks.length} wrecks ${radiusLabel}`;

    nearMePanel.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 8px;">
        <strong style="font-size: 11.5px; font-weight: 600; color: #7da2ff; letter-spacing: 0.02em;">
          ${subtitle}
        </strong>
        <button id="closeNearMe" type="button" aria-label="Close Near Me results" style="background: none; border: none; color: var(--text-dim); cursor: pointer; font-size: 15px; line-height: 1;">✕</button>
      </div>
      <div id="nearMeList"></div>
    `;

    const listEl = nearMePanel.querySelector('#nearMeList');
    wrecks.forEach((wreck) => {
      const row = document.createElement('div');
      row.className = 'row';
      row.style.cssText = 'padding: 8px; cursor: pointer; border-radius: 8px; transition: background .14s; display: flex; align-items: center; gap: 8px;';
      const yr = wreck._year !== -Infinity && wreck._year ? wreck._year : 'Unknown';
      row.innerHTML = `
        <span class="sw" style="background: ${getClassColor(wreck.cls)}; flex: none;"></span>
        <div class="rt" style="flex: 1; min-width: 0;">
          <div class="nm" style="font-size: 13px; font-weight: 500; color: var(--globe-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${wreck.name}</div>
          <div class="yr" style="font-size: 11px; color: var(--text-dim); font-variant-numeric: tabular-nums;">
            ${yr} · ${getClassLabel(wreck.cls)} · ${Math.round(wreck.distance).toLocaleString()} km away
          </div>
        </div>
      `;
      row.addEventListener('click', () => {
        if (typeof selectIncident === 'function') selectIncident(wreck, true);
      });
      listEl.appendChild(row);
    });

    nearMePanel.querySelector('#closeNearMe').addEventListener('click', closeNearMePanel);

    const yearRow = document.querySelector('.yearRow');
    if (yearRow && yearRow.parentNode) {
      yearRow.parentNode.insertBefore(nearMePanel, yearRow.nextSibling);
    }
  }

  function renderNearbyFromLocation(locInfo) {
    if (typeof INCIDENTS_CLEAN === 'undefined' || typeof passesFilter === 'undefined') return;
    const filtered = INCIDENTS_CLEAN.filter(passesFilter);
    const withDist = filtered
      .filter((w) => Number.isFinite(w.lat) && Number.isFinite(w.lon))
      .map((w) => ({ ...w, distance: haversine(locInfo.lat, locInfo.lon, w.lat, w.lon) }))
      .sort((a, b) => a.distance - b.distance);

    let results = withDist.filter((w) => w.distance <= 500).slice(0, 50);
    let radiusLabel = 'within 500 km';
    if (results.length < 5) {
      results = withDist.filter((w) => w.distance <= 1500).slice(0, 50);
      radiusLabel = 'within 1,500 km';
    }
    if (results.length === 0) {
      results = withDist.slice(0, 25);
      radiusLabel = 'closest to you';
    }

    showNearMePanel(results, locInfo, radiusLabel);
    nearMeActive = true;
    window._nearMeActive = true;
    btn.innerHTML = '<span class="sw" style="background:#2548f5"></span>Near Me';

    // Stop auto-rotation immediately and fly to the user's region
    if (typeof window.pauseGlobeRotation === 'function') {
      window.pauseGlobeRotation('Near Me active');
    }

    // Highlight ALL nearby wrecks together on the 3D globe and fly to the user's region
    // WITHOUT opening the right-side detail drawer!
    if (results.length > 0) {
      if (typeof window.highlightNearMeMarkers === 'function') {
        window.highlightNearMeMarkers(new Set(results.map((w) => w.name)));
      }
      if (typeof window.flyToRegion === 'function') {
        window.flyToRegion(locInfo.lat, locInfo.lon, 10.0, 'Near Me active');
      }
    }
  }

  btn.addEventListener('click', () => {
    if (nearMeActive) {
      closeNearMePanel();
      return;
    }

    btn.classList.add('active');
    btn.innerHTML = '<span class="sw" style="background:#2548f5; animation: spin 1s linear infinite;"></span>Locating…';

    if (!navigator.geolocation) {
      renderNearbyFromLocation(fallbackRegionFromTimezone());
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        renderNearbyFromLocation({
          lat: position.coords.latitude,
          lon: position.coords.longitude,
          label: 'your location',
          approx: false,
        });
      },
      () => {
        // Graceful fallback to timezone/country region so Near Me always delivers value
        renderNearbyFromLocation(fallbackRegionFromTimezone());
      },
      { enableHighAccuracy: false, timeout: 7000, maximumAge: 300000 }
    );
  });

  const style = document.createElement('style');
  style.textContent = `@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`;
  document.head.appendChild(style);
}

function waitForGlobeData() {
  return new Promise((resolve) => {
    function check() {
      if (typeof INCIDENTS_CLEAN !== 'undefined' && typeof passesFilter !== 'undefined') resolve();
      else setTimeout(check, 100);
    }
    check();
  });
}

async function initWhenReady() {
  await waitForGlobeData();
  initNearMe();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initWhenReady);
} else {
  initWhenReady();
}
