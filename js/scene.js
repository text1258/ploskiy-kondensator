// 3D-сцена: загружает models/setup.glb (модель из Blender) или строит заглушку
// с теми же именами узлов, что требует SPEC.md. Координаты three.js: Y вверх,
// X вправо, Z к студенту, метры. Нулевое положение модели: x = 150 мм, d = 0.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { DisplayTexture } from './displays.js';

const MM = 0.001;
const Z0 = 0.093; // верх нижней пластины над столом, м

export async function createScene(container) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x1b1f24);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const camera = new THREE.PerspectiveCamera(40, 1, 0.01, 20);
  camera.position.set(0.26, 0.44, 0.9);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0.16, 0.08, 0);
  controls.enableDamping = true;
  controls.minDistance = 0.12;
  controls.maxDistance = 2.5;
  controls.maxPolarAngle = Math.PI * 0.49;

  scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x2a2622, 0.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(0.6, 1.2, 0.8);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -0.8, right: 0.8, top: 0.8, bottom: -0.8, near: 0.1, far: 4 });
  sun.shadow.bias = -0.0004;
  scene.add(sun);

  let rig, source;
  try {
    rig = await loadGlb('models/setup.glb');
    source = 'glb';
  } catch (e) {
    rig = buildPlaceholder();
    source = 'placeholder';
  }
  scene.add(rig.root);

  // Начальный вид: камера Cam_Student из модели (если есть) или вид по умолчанию.
  const view = { pos: new THREE.Vector3(0.26, 0.44, 0.9), target: new THREE.Vector3(0.16, 0.08, 0), fov: 40 };
  const camNode = rig.root.getObjectByName('Cam_Student');
  if (camNode && camNode.isCamera) {
    camNode.updateWorldMatrix(true, false);
    view.pos.setFromMatrixPosition(camNode.matrixWorld);
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camNode.getWorldQuaternion(new THREE.Quaternion()));
    const dist = view.pos.distanceTo(new THREE.Vector3(0.07, 0.105, 0));
    view.target.copy(view.pos).addScaledVector(fwd, dist);
    if (camNode.fov) view.fov = camNode.fov;
    // Камера студента смотрит в упор на пластины; для обзора отодвигаем её и берём в кадр LCR-метр.
    view.target.set(0.19, 0.11, -0.01);
    view.pos.set(0.24, 0.5, 0.95);
    view.fov = 40;
  }
  const resetView = () => {
    camera.position.copy(view.pos);
    controls.target.copy(view.target);
    camera.fov = view.fov;
    camera.updateProjectionMatrix();
  };
  resetView();

  // Плоскости дисплеев -> canvas-текстуры.
  const flipY = source !== 'glb';
  const displays = {
    lcr: new DisplayTexture('lcr', { width: 640, height: 480, flipY }),
    height: new DisplayTexture('gauge', { width: 480, height: 160, flipY }),
    caliper: new DisplayTexture('gauge', { width: 480, height: 160, flipY }),
  };
  bindDisplay(rig.root, 'Display_LCR', displays.lcr);
  bindDisplay(rig.root, 'Display_HeightGauge', displays.height);
  bindDisplay(rig.root, 'Display_Caliper', displays.caliper);

  const xAxis = rig.root.getObjectByName('X_Axis');
  const zAxis = rig.root.getObjectByName('Z_Axis');
  const xBase = xAxis.position.x, zBase = zAxis.position.y;
  const plateUpper = rig.root.getObjectByName('Plate_Upper');
  const plateLower = rig.root.getObjectByName('Plate_Lower');
  const slab = rig.root.getObjectByName('Dielectric_Slab');
  const slabBase = slab ? slab.position.y : Z0;
  const slabMats = slab ? collectMaterials(slab) : [];
  const plateMats = { upper: plateUpper ? collectMaterials(plateUpper) : [], lower: plateLower ? collectMaterials(plateLower) : [] };
  if (slab) slab.visible = false;
  const knob = rig.root.getObjectByName('HeightGauge_Knob');
  const knobBase = knob ? knob.rotation.x : 0;
  const morphMesh = (name, target) => {
    let found = null;
    rig.root.getObjectByName(name)?.traverse((o) => {
      if (!found && o.isMesh && o.morphTargetDictionary && target in o.morphTargetDictionary) found = o;
    });
    return found ? { mesh: found, i: found.morphTargetDictionary[target] } : null;
  };
  const cableLower = morphMesh('Cable_Lower', 'x0');
  const cableUpper = morphMesh('Cable_Upper', 'd50');
  const clamp01 = (v) => Math.min(1, Math.max(0, v));

  const state = { xMm: 150, dMm: 0, aMm: 150, bMm: 150, tMm: 0 };

  function applyGeometry() {
    const sx = state.bMm / 150, sz = state.aMm / 150;
    for (const p of [plateUpper, plateLower]) if (p) p.scale.set(sx, 1, sz);
    xAxis.position.x = xBase + (state.xMm - state.bMm) * MM;
    zAxis.position.y = zBase + state.dMm * MM;
    if (slab) {
      slab.scale.set(sx, Math.max(state.tMm, 0.001), sz);
      slab.position.y = slabBase + (state.dMm - state.tMm) * MM;
    }
    if (knob) knob.rotation.x = knobBase - state.dMm * 2 * Math.PI; // 1 оборот маховика = 1 мм
    if (cableLower) cableLower.mesh.morphTargetInfluences[cableLower.i] = clamp01((state.bMm - state.xMm) / 150);
    if (cableUpper) cableUpper.mesh.morphTargetInfluences[cableUpper.i] = clamp01(state.dMm / 50);
    if (rig.updateCables) rig.updateCables();
  }

  // ---- Взаимодействие мышью: тянуть каретку, крутить маховик, нажимать кнопки LCR ----
  const listeners = {};
  const emit = (ev, ...args) => (listeners[ev] || []).forEach((fn) => fn(...args));
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const ancestorNames = (o) => { const n = []; for (; o; o = o.parent) n.push(o.name); return n; };
  function pick(e) {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObject(rig.root, true).find((h) => h.object.visible);
    if (!hit) return null;
    const names = ancestorNames(hit.object);
    if (names.includes('X_Axis')) return { kind: 'x', point: hit.point };
    if (names.includes('Z_Axis')) return { kind: 'd', point: hit.point };
    const btn = names.find((n) => n.startsWith('LCR_Btn_'));
    if (btn) return { kind: 'btn', name: btn };
    return null;
  }
  let drag = null;
  const dragPlane = new THREE.Plane();
  const tmpV = new THREE.Vector3();
  renderer.domElement.addEventListener('pointerdown', (e) => {
    const p = pick(e);
    if (!p) return;
    if (p.kind === 'btn') { emit('button', p.name); return; }
    controls.enabled = false;
    renderer.domElement.setPointerCapture(e.pointerId);
    if (p.kind === 'x') {
      dragPlane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0), p.point);
      drag = { kind: 'x', lastX: p.point.x };
    } else {
      drag = { kind: 'd', lastY: e.clientY };
    }
  });
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (!drag) {
      const p = pick(e);
      renderer.domElement.style.cursor = p ? (p.kind === 'x' ? 'ew-resize' : p.kind === 'd' ? 'ns-resize' : 'pointer') : '';
      return;
    }
    if (drag.kind === 'x') {
      const r = renderer.domElement.getBoundingClientRect();
      ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      if (ray.ray.intersectPlane(dragPlane, tmpV)) {
        emit('drag', 'x', (tmpV.x - drag.lastX) / MM);
        drag.lastX = tmpV.x;
      }
    } else {
      const dy = drag.lastY - e.clientY;
      drag.lastY = e.clientY;
      emit('drag', 'd', dy * (e.shiftKey ? 0.002 : 0.02));
    }
  });
  const endDrag = () => { drag = null; controls.enabled = true; };
  renderer.domElement.addEventListener('pointerup', endDrag);
  renderer.domElement.addEventListener('pointercancel', endDrag);

  function setPlateMaterial(which, preset) {
    for (const m of plateMats[which]) {
      m.color.setHex(preset.color);
      m.metalness = preset.metalness;
      m.roughness = preset.roughness;
      m.needsUpdate = true;
    }
  }

  function setDielectric({ visible, tMm, color, opacity }) {
    state.tMm = visible ? tMm : 0;
    if (slab) {
      slab.visible = visible && tMm > 0;
      for (const m of slabMats) {
        m.color.setHex(color);
        m.transparent = opacity < 1;
        m.opacity = opacity;
        m.depthWrite = opacity >= 1;
        m.needsUpdate = true;
      }
    }
    applyGeometry();
  }

  function resize() {
    const { clientWidth: w, clientHeight: h } = container;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(h, 1);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(container);
  resize();

  renderer.setAnimationLoop(() => {
    controls.update();
    renderer.render(scene, camera);
  });

  applyGeometry();
  return {
    source,
    displays,
    setX(mm) { state.xMm = mm; applyGeometry(); },
    setD(mm) { state.dMm = mm; applyGeometry(); },
    setPlateSize(aMm, bMm) { state.aMm = aMm; state.bMm = bMm; applyGeometry(); },
    setPlateMaterial,
    setDielectric,
    resetView,
    on(ev, fn) { (listeners[ev] ||= []).push(fn); },
    renderer,
  };
}

function collectMaterials(obj) {
  // Материал делаем уникальным для узла, чтобы перекраска не задела другие объекты.
  const out = [];
  obj.traverse((o) => {
    if (!o.isMesh) return;
    if (Array.isArray(o.material)) o.material = o.material.map((m) => m.clone());
    else o.material = o.material.clone();
    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => out.push(m));
  });
  return out;
}

function bindDisplay(root, name, display) {
  const node = root.getObjectByName(name);
  if (!node) return;
  node.traverse((o) => {
    if (o.isMesh) o.material = new THREE.MeshBasicMaterial({ map: display.texture, toneMapped: false });
  });
}

async function loadGlb(url) {
  const head = await fetch(url, { method: 'HEAD' });
  if (!head.ok) throw new Error('no model');
  const gltf = await new GLTFLoader().loadAsync(url);
  const root = gltf.scene;
  root.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  for (const n of ['X_Axis', 'Z_Axis']) if (!root.getObjectByName(n)) throw new Error(`В модели нет узла ${n}`);
  return { root };
}

// ---------- Заглушка: упрощённая установка по SPEC.md с теми же именами узлов ----------
function buildPlaceholder() {
  const M = {
    alu: new THREE.MeshStandardMaterial({ color: 0xbfc4c9, metalness: 0.9, roughness: 0.45 }),
    steel: new THREE.MeshStandardMaterial({ color: 0x8c949c, metalness: 0.9, roughness: 0.35 }),
    dark: new THREE.MeshStandardMaterial({ color: 0x2a2d31, metalness: 0.3, roughness: 0.6 }),
    stef: new THREE.MeshStandardMaterial({ color: 0xc9c27a, metalness: 0.0, roughness: 0.7 }),
    brass: new THREE.MeshStandardMaterial({ color: 0xd6b35c, metalness: 1.0, roughness: 0.3 }),
    table: new THREE.MeshStandardMaterial({ color: 0xd9d4c7, metalness: 0.0, roughness: 0.8 }),
    frame: new THREE.MeshStandardMaterial({ color: 0x6b7178, metalness: 0.6, roughness: 0.5 }),
    gauge: new THREE.MeshStandardMaterial({ color: 0x3b3f44, metalness: 0.5, roughness: 0.4 }),
    red: new THREE.MeshStandardMaterial({ color: 0xc0392b, roughness: 0.5 }),
    black: new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.5 }),
    plateU: new THREE.MeshStandardMaterial({ name: 'MAT_Plate_Upper', color: 0xc9cdd2, metalness: 1, roughness: 0.32 }),
    plateL: new THREE.MeshStandardMaterial({ name: 'MAT_Plate_Lower', color: 0xc9cdd2, metalness: 1, roughness: 0.32 }),
    diel: new THREE.MeshStandardMaterial({ name: 'MAT_Dielectric', color: 0x9fb7d9, transparent: true, opacity: 0.5, roughness: 0.2 }),
  };
  const group = (name, parent, pos = [0, 0, 0]) => {
    const g = new THREE.Group(); g.name = name; g.position.set(...pos); parent.add(g); return g;
  };
  // box: размер [x,y,z] и центр в метрах (координаты родителя)
  const box = (name, size, center, mat, parent) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(...size), mat);
    m.name = name; m.position.set(...center); m.castShadow = m.receiveShadow = true; parent.add(m); return m;
  };
  const cyl = (name, r, h, center, axis, mat, parent) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 32), mat);
    m.name = name; m.position.set(...center);
    if (axis === 'x') m.rotation.z = Math.PI / 2;
    if (axis === 'z') m.rotation.x = Math.PI / 2;
    m.castShadow = m.receiveShadow = true; parent.add(m); return m;
  };
  // Меш с pivot на заданной грани: смещаем геометрию, объект ставим в точку pivot.
  const pivotBox = (name, size, pivot, faceY, mat, parent) => {
    const g = new THREE.BoxGeometry(...size);
    g.translate(0, faceY === 'bottom' ? size[1] / 2 : -size[1] / 2, 0);
    const m = new THREE.Mesh(g, mat); m.name = name; m.position.set(...pivot);
    m.castShadow = m.receiveShadow = true; parent.add(m); return m;
  };
  const plane = (name, w, h, center, rotX, parent) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: 0x000000 }));
    m.name = name; m.position.set(...center); m.rotation.x = rotX; parent.add(m); return m;
  };

  const root = new THREE.Group(); root.name = 'Rig_Root';

  // Стол
  const table = group('Table', root);
  box('Table_Top', [1.4, 0.03, 0.75], [0, -0.015, 0], M.table, table);
  for (const [lx, lz] of [[-0.66, -0.33], [0.66, -0.33], [-0.66, 0.33], [0.66, 0.33]])
    box('Table_Leg', [0.04, 0.72, 0.04], [lx, -0.39, lz], M.frame, table);

  // Основание, опоры, рельс, упоры
  const base = group('Base', root);
  box('Base_Plate', [0.5, 0.02, 0.33], [0, 0.035, -0.035], M.alu, base);
  for (const fx of [-0.21, 0.21]) for (const fz of [0.09, -0.16]) {
    cyl('Foot', 0.03, 0.012, [fx, 0.006, fz], 'y', M.dark, base);
    cyl('Foot_Stud', 0.005, 0.014, [fx, 0.019, fz], 'y', M.steel, base);
  }
  box('Stop_X0', [0.02, 0.015, 0.02], [-0.116, 0.0525, -0.02], M.dark, base);
  box('Stop_X150', [0.02, 0.015, 0.02], [0.116, 0.0525, -0.02], M.dark, base);
  const rail = group('Rail', root);
  box('Rail_Body', [0.4, 0.015, 0.015], [0, 0.0525, 0], M.steel, rail);

  // Ось X: каретка + нижняя пластина + ползун штангенциркуля
  const xAxis = group('X_Axis', root);
  const carriage = group('Carriage', xAxis);
  box('Carriage_Block', [0.0614, 0.022, 0.034], [0.075, 0.062, 0], M.steel, carriage);
  box('Insulator_Lower', [0.15, 0.01, 0.1], [0.075, 0.078, 0], M.stef, carriage);
  const handle = cyl('Carriage_Handle', 0.0075, 0.02, [0.075, 0.078, 0.06], 'z', M.black, carriage);
  handle.name = 'Carriage_Handle';
  box('Tie_Rod_A', [0.01, 0.003, 0.09], [0.06, 0.05, 0.06], M.alu, carriage);
  box('Tie_Rod_B', [0.09, 0.003, 0.01], [0.02, 0.05, 0.1], M.alu, carriage);
  pivotBox('Plate_Lower', [0.15, 0.01, 0.15], [0.075, Z0, 0], 'top', M.plateL, carriage);
  box('Tab_Lower', [0.01, 0.002, 0.02], [0.01, Z0 - 0.005, 0.085], M.brass, carriage);
  box('Clip_Lower', [0.012, 0.01, 0.025], [0.01, Z0 - 0.005, 0.1], M.black, carriage);
  const calSlider = group('Caliper_Slider', carriage);
  box('Caliper_Slider_Body', [0.075, 0.012, 0.04], [-0.025, 0.054, 0.11], M.gauge, calSlider);
  plane('Display_Caliper', 0.05, 0.0167, [-0.025, 0.0605, 0.11], -Math.PI / 2 + 0.0, calSlider);

  const calFixed = group('Caliper_Fixed', root);
  box('Caliper_Beam', [0.34, 0.004, 0.016], [-0.06, 0.05, 0.11], M.steel, calFixed);
  box('Caliper_Jaw', [0.012, 0.004, 0.05], [-0.224, 0.05, 0.135], M.steel, calFixed);
  for (const sx of [-0.2, 0.08]) box('Caliper_Post', [0.012, 0.004, 0.012], [sx, 0.047, 0.11], M.dark, calFixed);

  // Штангенрейсмас и ось Z
  const hgFixed = group('HeightGauge_Fixed', root);
  box('HG_Base', [0.1, 0.03, 0.07], [0.075, 0.06, -0.15], M.gauge, hgFixed);
  box('HG_Column', [0.03, 0.3, 0.02], [0.075, 0.225, -0.15], M.steel, hgFixed);
  box('HG_Stop', [0.04, 0.008, 0.03], [0.075, 0.112, -0.15], M.dark, hgFixed);

  const zAxis = group('Z_Axis', root);
  const hgSlider = group('HeightGauge_Slider', zAxis);
  box('HG_Slider_Body', [0.07, 0.05, 0.035], [0.075, 0.14, -0.13], M.gauge, hgSlider);
  const knob = cyl('HeightGauge_Knob', 0.012, 0.015, [0.118, 0.13, -0.13], 'x', M.black, hgSlider);
  knob.name = 'HeightGauge_Knob';
  plane('Display_HeightGauge', 0.05, 0.0167, [0.075, 0.15, -0.1124], 0, hgSlider);
  box('Bracket_Upper_H', [0.04, 0.01, 0.095], [0.075, 0.135, -0.065], M.stef, hgSlider);
  box('Bracket_Upper_V', [0.04, 0.03, 0.01], [0.075, 0.118, -0.022], M.stef, hgSlider);
  hgSlider.getObjectByName('Bracket_Upper_H').name = 'Bracket_Upper';
  pivotBox('Plate_Upper', [0.15, 0.01, 0.15], [0.075, Z0, 0], 'bottom', M.plateU, hgSlider);
  box('Tab_Upper', [0.01, 0.002, 0.02], [0.14, Z0 + 0.005, 0.085], M.brass, hgSlider);
  box('Clip_Upper', [0.012, 0.01, 0.025], [0.14, Z0 + 0.005, 0.1], M.red, hgSlider);

  // Диэлектрик (pivot — центр нижней грани)
  pivotBox('Dielectric_Slab', [0.15, 0.001, 0.15], [0.075, Z0, 0], 'bottom', M.diel, root);

  // LCR-метр на подставке
  const lcr = group('LCR_Meter', root, [0.42, 0, 0.06]);
  lcr.rotation.x = -0.32;
  box('LCR_Body', [0.09, 0.18, 0.035], [0, 0.09, 0], M.gauge, lcr);
  plane('Display_LCR', 0.07, 0.0525, [0, 0.13, 0.0176], 0, lcr);
  const btnY = [0.075, 0.055, 0.035];
  ['LCR_Btn_Freq', 'LCR_Btn_Hold', 'LCR_Btn_Power'].forEach((n, i) =>
    box(n, [0.018, 0.01, 0.004], [-0.022 + i * 0.022, btnY[1], 0.0185], i === 2 ? M.red : M.dark, lcr));
  box('LCR_Jacks', [0.06, 0.012, 0.004], [0, 0.015, 0.0185], M.black, lcr);

  // Кабели: перестраиваются при движении пластин
  const cableMat = { upper: M.red, lower: M.black };
  const cables = {};
  for (const k of ['upper', 'lower']) {
    const mesh = new THREE.Mesh(new THREE.BufferGeometry(), cableMat[k]);
    mesh.name = k === 'upper' ? 'Cable_Upper' : 'Cable_Lower';
    mesh.castShadow = true;
    root.add(mesh); cables[k] = mesh;
  }
  const tmp = new THREE.Vector3();
  function updateCables() {
    root.updateMatrixWorld(true);
    const jack = new THREE.Vector3(0.42, 0.02, 0.075);
    for (const [k, clipName, dx] of [['upper', 'Clip_Upper', -0.01], ['lower', 'Clip_Lower', 0.01]]) {
      root.getObjectByName(clipName).getWorldPosition(tmp);
      const a = tmp.clone().add(new THREE.Vector3(0, 0, 0.012));
      const b = jack.clone().add(new THREE.Vector3(dx, 0, 0));
      const mid = a.clone().lerp(b, 0.5); mid.y = 0.004; mid.z += 0.12;
      const curve = new THREE.CatmullRomCurve3([a, a.clone().add(new THREE.Vector3(0, -0.01, 0.05)), mid, b]);
      cables[k].geometry.dispose();
      cables[k].geometry = new THREE.TubeGeometry(curve, 64, 0.0025, 8, false);
    }
  }

  return { root, updateCables };
}
