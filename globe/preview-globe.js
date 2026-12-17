// preview-globe.js - Lightweight globe preview for homepage
import * as THREE from 'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.module.js';

export function initPreviewGlobe(canvas) {
  if (!canvas) return null;
  
  const renderer = new THREE.WebGLRenderer({ 
    canvas, 
    antialias: true, 
    alpha: true,
    powerPreference: 'high-performance'
  });
  
  const initW = canvas.clientWidth || 960;
  const initH = canvas.clientHeight || 480;
  renderer.setSize(initW, initH, false);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, initW / initH, 0.1, 1000);
  camera.position.z = 2.45;
  
  const globeGroup = new THREE.Group();
  globeGroup.rotation.x = 0.28;
  scene.add(globeGroup);
  
  // Textured Earth sphere
  const geometry = new THREE.SphereGeometry(1, 64, 64);
  const earthMat = new THREE.MeshPhongMaterial({
    color: 0x10253a,
    emissive: 0x050d17,
    shininess: 10
  });
  const earth = new THREE.Mesh(geometry, earthMat);
  globeGroup.add(earth);
  
  const texLoader = new THREE.TextureLoader();
  texLoader.crossOrigin = 'anonymous';
  texLoader.load(
    'https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg',
    (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
      earth.material = new THREE.MeshPhongMaterial({ 
        map: tex, 
        shininess: 10 
      });
    }
  );
  
  // Subtle lat/lon wireframe & atmosphere rim
  const wireGeo = new THREE.SphereGeometry(1.003, 36, 24);
  const wireMat = new THREE.MeshBasicMaterial({
    color: 0x5ab9fc,
    wireframe: true,
    transparent: true,
    opacity: 0.08
  });
  globeGroup.add(new THREE.Mesh(wireGeo, wireMat));
  
  const atmoGeo = new THREE.SphereGeometry(1.055, 48, 48);
  const atmoMat = new THREE.MeshBasicMaterial({
    color: 0x5ab9fc,
    transparent: true,
    opacity: 0.075,
    side: THREE.BackSide
  });
  globeGroup.add(new THREE.Mesh(atmoGeo, atmoMat));
  
  // Vessel colors
  const CLS_COLORS = {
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
  };
  
  // Plot real shipwreck coordinates from INCIDENTS when loaded
  function plotPreviewPoints() {
    const list = window.INCIDENTS_CLEAN || window.INCIDENTS || window.ALL_INCIDENTS || [];
    if (!list.length) return false;
    
    const pos = [];
    const col = [];
    const tmpColor = new THREE.Color();
    let count = 0;
    
    for (let i = 0; i < list.length; i++) {
      const inc = list[i];
      const lat = Number(inc.lat), lon = Number(inc.lon);
      if (!Number.isFinite(lat) || !Number.isFinite(lon) || (lat === 0 && lon === 0)) continue;
      
      const phi = (90 - lat) * Math.PI / 180;
      const theta = (lon + 180) * Math.PI / 180;
      const r = 1.012;
      pos.push(
        -r * Math.sin(phi) * Math.cos(theta), 
        r * Math.cos(phi), 
        r * Math.sin(phi) * Math.sin(theta)
      );
      tmpColor.setHex(CLS_COLORS[inc.cls] || CLS_COLORS.other);
      col.push(tmpColor.r, tmpColor.g, tmpColor.b);
      count++;
    }
    
    if (count === 0) return false;
    
    const ptGeo = new THREE.BufferGeometry();
    ptGeo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    ptGeo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const ptMat = new THREE.PointsMaterial({
      size: 0.022,
      vertexColors: true,
      transparent: true,
      opacity: 0.92,
      sizeAttenuation: true
    });
    globeGroup.add(new THREE.Points(ptGeo, ptMat));
    return true;
  }
  
  // Try to plot immediately, or wait for data
  if (!plotPreviewPoints()) {
    window.addEventListener('load', () => {
      // Data loaded, replot
      plotPreviewPoints();
    }, { once: true });
  }
  
  scene.add(new THREE.AmbientLight(0x9ec4de, 0.95));
  const sun = new THREE.DirectionalLight(0xffffff, 0.75);
  sun.position.set(5, 3, 6);
  scene.add(sun);
  
  // Mouse interaction
  let targetRotationX = 0.28, targetRotationY = -0.6;
  let currentRotationX = 0.28, currentRotationY = -0.6;
  let isDragging = false, moved = false, lastX = 0, lastY = 0;
  
  canvas.addEventListener('mousedown', e => {
    isDragging = true; moved = false;
    lastX = e.clientX; lastY = e.clientY;
    canvas.style.cursor = 'grabbing';
  });
  
  window.addEventListener('mousemove', e => {
    if (!isDragging) return;
    const dx = e.clientX - lastX, dy = e.clientY - lastY;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
    targetRotationY += dx * 0.005;
    targetRotationX = Math.max(-1.1, Math.min(1.1, targetRotationX + dy * 0.005));
    lastX = e.clientX; lastY = e.clientY;
  });
  
  window.addEventListener('mouseup', () => { 
    isDragging = false; 
    canvas.style.cursor = 'grab'; 
  });
  
  canvas.addEventListener('click', () => {
    if (!moved) window.location.href = '/globe/';
  });
  
  // Touch support
  canvas.addEventListener('touchstart', e => {
    isDragging = true; 
    lastX = e.touches[0].clientX; 
    lastY = e.touches[0].clientY;
  }, { passive: true });
  
  canvas.addEventListener('touchmove', e => {
    if (!isDragging) return;
    targetRotationY += (e.touches[0].clientX - lastX) * 0.005;
    targetRotationX = Math.max(-1.1, Math.min(1.1, targetRotationX + (e.touches[0].clientY - lastY) * 0.005));
    lastX = e.touches[0].clientX; 
    lastY = e.touches[0].clientY;
  }, { passive: true });
  
  canvas.addEventListener('touchend', () => { isDragging = false; });
  
  // Resize handler
  const resize = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(canvas);
  
  // Animation loop
  const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const animate = () => {
    requestAnimationFrame(animate);
    if (!isDragging && !reduceMotion) targetRotationY += 0.0018;
    currentRotationX += (targetRotationX - currentRotationX) * 0.06;
    currentRotationY += (targetRotationY - currentRotationY) * 0.06;
    globeGroup.rotation.x = currentRotationX;
    globeGroup.rotation.y = currentRotationY;
    renderer.render(scene, camera);
  };
  animate();
  
  canvas.style.cursor = 'grab';
  canvas.title = 'Drag to spin preview or click to open full interactive 3D globe';
  
  return {
    scene,
    camera,
    renderer,
    globeGroup,
    earth,
    plotPreviewPoints,
    dispose: () => {
      renderer.dispose();
      geometry.dispose();
      earthMat.dispose();
      wireGeo.dispose();
      wireMat.dispose();
      atmoGeo.dispose();
      atmoMat.dispose();
    }
  };
}

export default { initPreviewGlobe };