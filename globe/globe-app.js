// globe-app.js - Main globe application bundle
import * as THREE from 'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.module.js';

// Export Three.js for other modules
export { THREE };

// Main globe initialization
export async function initGlobe() {
  // This will be populated by the build process
  // The actual implementation is inlined in globe/index.html for now
  console.log('Globe app module loaded');
}

// Globe configuration
export const GLOBE_CONFIG = {
  radius: 1,
  atmosphereRadius: 1.055,
  moonDistance: 30,
  starCount: 2800,
};

// Utility functions
export function latLonToVector3(lat, lon, radius = 1) {
  const phi = (90 - lat) * Math.PI / 180;
  const theta = (lon + 180) * Math.PI / 180;
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta)
  );
}

export function vector3ToLatLon(vec) {
  const r = Math.sqrt(vec.x * vec.x + vec.y * vec.y + vec.z * vec.z);
  const lat = 90 - Math.acos(vec.y / r) * 180 / Math.PI;
  const lon = Math.atan2(-vec.x, vec.z) * 180 / Math.PI - 180;
  return { lat, lon };
}

// Color palette for vessel types
export const VESSEL_COLORS = {
  military: 0xe8734a,
  ferry: 0x2dd4bf,
  passenger_ferry: 0x2dd4bf,
  submarine: 0xa78bfa,
  submersible: 0x7c5cbf,
  cargo: 0xe3b23c,
  cargo_merchant: 0xe3b23c,
  enviro: 0xc98b4a,
  environmental: 0xc98b4a,
  other: 0x6b9080,
  unknown: 0x999999,
};

// Default export
export default {
  initGlobe,
  GLOBE_CONFIG,
  latLonToVector3,
  vector3ToLatLon,
  VESSEL_COLORS,
};