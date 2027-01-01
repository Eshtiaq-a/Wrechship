#!/usr/bin/env node
// Regression test for /globe/ 3D scene initialization (Desktop & Mobile profiles)
// Catches runtime ReferenceErrors inside initGlobe() / buildStarfield(), verifies
// Earth + markers + renderer.render() execute cleanly, and validates mobile camera/touch setup.

import fs from 'fs';
import vm from 'vm';
import path from 'path';
import { execFileSync } from 'child_process';

const ROOT = path.dirname(path.dirname(import.meta.dirname));
const argTarget = process.argv[2] || path.join(ROOT, 'globe', 'index.html');

const html = argTarget === '--git-head'
  ? execFileSync('git', ['show', 'HEAD:globe/index.html'], { cwd: ROOT, encoding: 'utf8' })
  : fs.readFileSync(argTarget, 'utf8');

// Extract the main globe application inline script (the one containing initGlobe)
const scriptMatches = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)];
const mainScript = scriptMatches.map(m => m[1]).find(s => s.includes('function initGlobe()'));
if (!mainScript) {
  console.error('FAIL: Could not locate main inline script with initGlobe() in globe/index.html');
  process.exit(1);
}

function createMockThree(stats) {
  class Vector2 { constructor(x = 0, y = 0) { this.x = x; this.y = y; } }
  class Vector3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
    normalize() {
      const l = Math.hypot(this.x, this.y, this.z) || 1;
      this.x /= l; this.y /= l; this.z /= l;
      return this;
    }
  }
  class Color { setHex(h) { this.hex = h; } }
  class Object3D {
    constructor() {
      this.children = [];
      this.position = new Vector3();
      this.rotation = { x: 0, y: 0, z: 0 };
      this.scale = new Vector3(1, 1, 1);
      this.visible = true;
      this.userData = {};
    }
    add(child) { this.children.push(child); }
  }
  class Scene extends Object3D {}
  class Group extends Object3D {}
  class PerspectiveCamera extends Object3D {
    constructor(fov, aspect, near, far) {
      super();
      this.fov = fov; this.aspect = aspect; this.near = near; this.far = far;
    }
    updateProjectionMatrix() {}
  }
  class BufferAttribute {
    constructor(array, itemSize) { this.array = array; this.itemSize = itemSize; this.needsUpdate = false; }
  }
  class BufferGeometry {
    constructor() { this.attributes = {}; }
    setAttribute(name, attr) { this.attributes[name] = attr; return this; }
    setFromPoints(pts) {
      this.attributes.position = new BufferAttribute(new Float32Array(pts.length * 3), 3);
      return this;
    }
  }
  class SphereGeometry extends BufferGeometry {
    constructor(radius, wSeg, hSeg) {
      super();
      this.radius = radius; this.wSeg = wSeg; this.hSeg = hSeg;
      stats.spheres.push({ radius, wSeg, hSeg });
    }
  }
  class Material {
    constructor(opts = {}) { Object.assign(this, opts); this.color = new Color(); }
  }
  class Mesh extends Object3D {
    constructor(geo, mat) { super(); this.geometry = geo; this.material = mat; stats.meshes++; }
  }
  class Points extends Object3D {
    constructor(geo, mat) {
      super();
      this.geometry = geo;
      this.material = mat;
      const count = geo.attributes.position ? geo.attributes.position.array.length / 3 : 0;
      stats.points.push({ count, size: mat.size });
    }
  }
  class Line extends Object3D { constructor(g, m) { super(); this.geometry = g; this.material = m; } }
  class LineLoop extends Line {}
  class Sprite extends Object3D { constructor(m) { super(); this.material = m || new Material(); } }
  class CanvasTexture { constructor(c) { this.canvas = c; this.needsUpdate = false; } }
  class TextureLoader { load(_url, _onLoad) {} }
  class Raycaster {
    constructor() { this.params = { Points: { threshold: 0.1 } }; }
    setFromCamera() {}
    intersectObject() { return []; }
    intersectObjects() { return []; }
  }
  class WebGLRenderer {
    constructor(opts = {}) {
      this.domElement = opts.canvas || { style: {} };
      this.opts = opts;
      this.capabilities = { getMaxAnisotropy: () => 8 };
      stats.rendererOpts = opts;
    }
    setPixelRatio(pr) { stats.pixelRatio = pr; }
    setSize(w, h) { stats.size = { w, h }; }
    render(scene, camera) {
      stats.renders++;
      stats.lastScene = scene;
      stats.lastCamera = camera;
    }
  }

  return {
    Scene, Group, PerspectiveCamera, WebGLRenderer,
    Vector2, Vector3, BufferGeometry, BufferAttribute, SphereGeometry,
    PointsMaterial: Material, MeshPhongMaterial: Material, MeshBasicMaterial: Material,
    ShaderMaterial: Material, LineBasicMaterial: Material, SpriteMaterial: Material,
    Mesh, Points, Line, LineLoop, Sprite,
    AmbientLight: Object3D, DirectionalLight: Object3D,
    CanvasTexture, TextureLoader, Raycaster,
    AdditiveBlending: 2, BackSide: 1,
  };
}

function makeElem(id = '') {
  return {
    id,
    style: {},
    dataset: {},
    children: [],
    value: '0',
    textContent: '',
    innerHTML: '',
    clientWidth: 0,
    clientHeight: 0,
    scrollTop: 0,
    hidden: false,
    className: '',
    classList: {
      _s: new Set(),
      add(...c) { c.forEach(x => this._s.add(x)); },
      remove(...c) { c.forEach(x => this._s.delete(x)); },
      toggle(c, force) {
        const has = force !== undefined ? force : !this._s.has(c);
        if (has) this._s.add(c); else this._s.delete(c);
        return has;
      },
      contains(c) { return this._s.has(c); }
    },
    appendChild(child) {
      this.children.push(child);
      if (child && child.src && child.src.includes('three.min.js') && typeof child.onload === 'function') {
        child._triggerThreeLoad = child.onload;
      }
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter(x => x !== child);
    },
    remove() {},
    addEventListener() {},
    querySelectorAll() { return []; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 800, height: 600 }; },
    getContext() {
      return {
        createRadialGradient: () => ({ addColorStop() {} }),
        createLinearGradient: () => ({ addColorStop() {} }),
        fillRect() {}, beginPath() {}, arc() {}, fill() {}, stroke() {}, drawImage() {}
      };
    }
  };
}

async function runProfile({ name, isMobile, width, height, reducedMotion }) {
  const stats = { spheres: [], meshes: 0, points: [], renders: 0, appendedScripts: [] };
  const elements = new Map();
  const getEl = (id) => {
    if (!elements.has(id)) {
      const el = makeElem(id);
      if (id === 'app') { el.clientWidth = width; el.clientHeight = height; }
      elements.set(id, el);
    }
    return elements.get(id);
  };

  const body = makeElem('body');
  let threeScriptEl = null;
  body.appendChild = (child) => {
    body.children.push(child);
    if (child && child.src) {
      stats.appendedScripts.push(child);
      if (child.src.includes('three.min.js')) {
        threeScriptEl = child;
      } else if (typeof child.onload === 'function') {
        Promise.resolve().then(() => child.onload());
      }
    }
    return child;
  };

  const document = {
    hidden: false,
    body,
    documentElement: makeElem('html'),
    getElementById: getEl,
    createElement(tag) { return makeElem(tag); },
    createDocumentFragment() { return makeElem('frag'); },
    addEventListener() {},
  };

  const sampleSlim = {
    cats: ['military', 'cargo_merchant'],
    seas: ['North Atlantic'],
    precisions: ['exact'],
    incidentTypes: ['shipwreck'],
    items: [
      ['RMS Titanic', 41.7269, -49.9482, 1, 1912, 4, 15, '1912-04-15', 0, 1517, 0, 0, '1912-04-15', 0, 0],
      ['HMS Hood', 63.3333, -31.8333, 0, 1941, 5, 24, '1941-05-24', 0, 1415, 0, 0, '1941-05-24', 0, 1]
    ]
  };

  class MockWorker {
    postMessage(data) {
      const items = (data.INCIDENTS || []).map(x => ({
        ...x,
        _year: 1912,
        dateInfo: { year: 1912, month: 4, day: 15, iso: '1912-04-15', raw: '1912-04-15' }
      }));
      Promise.resolve().then(() => {
        if (this.onmessage) this.onmessage({ data: { ALL_INCIDENTS: items, INCIDENTS_CLEAN: items } });
      });
    }
  }

  let rafQueue = [];
  const window = {
    innerWidth: width,
    innerHeight: height,
    devicePixelRatio: isMobile ? 3 : 2,
    location: { search: '' },
    matchMedia(q) {
      if (q.includes('max-width: 1023px')) return { matches: isMobile };
      if (q.includes('prefers-reduced-motion')) return { matches: !!reducedMotion };
      return { matches: false };
    },
    addEventListener() {},
    requestAnimationFrame(cb) { rafQueue.push(cb); return rafQueue.length; },
    setTimeout(cb) { cb(); return 1; },
    clearInterval() {},
    setInterval() { return 1; },
    clearTimeout() {},
  };

  const sandbox = {
    window,
    document,
    sessionStorage: { getItem: () => null, removeItem() {} },
    performance: { now: () => 0 },
    requestAnimationFrame: window.requestAnimationFrame,
    setTimeout: window.setTimeout,
    clearTimeout: window.clearTimeout,
    setInterval: window.setInterval,
    clearInterval: window.clearInterval,
    URLSearchParams,
    URL,
    Worker: MockWorker,
    Image: class { set src(_v) { if (this.onload) this.onload(); } },
    INCIDENTS: [
      { name: 'RMS Titanic', lat: 41.7269, lon: -49.9482, cls: 'passenger_ferry', sea: 'North Atlantic', deaths: 1517, precision: 'exact', src: [] },
      { name: 'HMS Hood', lat: 63.3333, lon: -31.8333, cls: 'military', sea: 'Denmark Strait', deaths: 1415, precision: 'exact', src: [] }
    ],
    EMODNET_INCIDENTS: [],
    fetch: async () => ({ ok: true, status: 200, json: async () => sampleSlim }),
    THREE: createMockThree(stats),
    console,
  };

  vm.createContext(sandbox);
  vm.runInContext(mainScript, sandbox, { filename: 'globe/index.html' });

  // Flush microtasks so async boot completes and appends three.min.js
  for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r));

  if (!threeScriptEl || typeof threeScriptEl.onload !== 'function') {
    throw new Error(`[${name}] finishBoot() never appended three.min.js script`);
  }

  // Execute three.min.js onload -> initGlobe()!
  threeScriptEl.onload();

  if (stats.renders < 1) {
    throw new Error(`[${name}] renderer.render() was never called!`);
  }
  const starPoints = stats.points[0];
  const expectedStars = isMobile ? 500 : 2800;
  if (!starPoints || starPoints.count !== expectedStars) {
    throw new Error(`[${name}] expected ${expectedStars} stars, got ${starPoints ? starPoints.count : 'none'}`);
  }
  if (stats.points.length < 2) {
    throw new Error(`[${name}] expected shipwreck marker THREE.Points to be added to globeGroup`);
  }
  const earthSphere = stats.spheres.find(s => s.radius === 5);
  if (!earthSphere) {
    throw new Error(`[${name}] Earth SphereGeometry(5) was never created`);
  }
  const canvasEl = getEl('globeCanvas');
  if (canvasEl.style.touchAction === 'pinch-zoom') {
    throw new Error(`[${name}] globeCanvas inline touchAction='pinch-zoom' overrides CSS touch-action:none and breaks WebGL pinch zoom`);
  }

  // Drive entrance animation to t=1 (end of cinematic zoom) if active
  for (const cb of [...rafQueue]) {
    try { cb(2000); } catch (err) { throw new Error(`[${name}] rAF callback error: ${err.message}`); }
  }

  const finalZ = window.camera.position.z;
  if (isMobile && width <= 430 && finalZ < 28) {
    throw new Error(`[${name}] portrait phone camera final z (${finalZ.toFixed(2)}) is too close (whole globe clips horizontally; expected >= 28)`);
  }
  if (isMobile && width > 430 && finalZ < 20) {
    throw new Error(`[${name}] tablet camera final z (${finalZ.toFixed(2)}) is too close (expected >= 20)`);
  }
  if (!isMobile && finalZ !== 13) {
    throw new Error(`[${name}] desktop camera final z (${finalZ}) changed from 13`);
  }

  console.log(`PASS [${name}]: renders=${stats.renders}, stars=${starPoints.count}, earthSeg=${earthSphere.wSeg}, finalCameraZ=${finalZ.toFixed(2)}`);
}

try {
  await runProfile({ name: 'Desktop 1440x900', isMobile: false, width: 1440, height: 900, reducedMotion: false });
  await runProfile({ name: 'iPad 820x1180', isMobile: true, width: 820, height: 1180, reducedMotion: false });
  await runProfile({ name: 'Phone 390x844', isMobile: true, width: 390, height: 844, reducedMotion: false });
  await runProfile({ name: 'SmallPhone 360x740', isMobile: true, width: 360, height: 740, reducedMotion: false });
  await runProfile({ name: 'Mobile ReducedMotion', isMobile: true, width: 390, height: 844, reducedMotion: true });
  console.log('ALL GLOBE INIT TESTS PASSED (5/5)');
} catch (err) {
  console.error('GLOBE INIT TEST FAILED:', err.stack || err.message);
  process.exit(1);
}
