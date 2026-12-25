// R-26: judge-only three.js view. The hidden WorldSpec reaches this module only
// after /reveal succeeds; the candidate replay keeps using public trace data.
import * as THREE from './three.module.js';

const host = document.getElementById('box3d');
const status = document.getElementById('box3d-status');
let scene, camera, renderer, lid, contents, resizeObserver, animation;

function mesh(geometry, material, x, y, z) {
  const object = new THREE.Mesh(geometry, material);
  object.position.set(x, y, z);
  return object;
}

function makeScene() {
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#070d13');
  camera = new THREE.PerspectiveCamera(38, 1, .1, 30);
  camera.position.set(5.8, 4.1, 6.8);
  camera.lookAt(0, .7, 0);
  renderer = new THREE.WebGLRenderer({antialias:true, powerPreference:'low-power'});
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  host.replaceChildren(renderer.domElement);
  scene.add(new THREE.HemisphereLight('#d6f5ff', '#1e2834', 2.2));
  const lamp = new THREE.DirectionalLight('#ffffff', 2.5);
  lamp.position.set(2, 7, 5);
  scene.add(lamp);

  const shell = new THREE.MeshStandardMaterial({color:'#24465a', metalness:.24, roughness:.62});
  const rim = new THREE.MeshStandardMaterial({color:'#69f2cf', metalness:.25, roughness:.45});
  const glass = new THREE.MeshStandardMaterial({color:'#416578', transparent:true, opacity:.27,
    metalness:.15, roughness:.5, depthWrite:false});
  scene.add(mesh(new THREE.BoxGeometry(5.1,.14,3.6), shell, 0,0,0));
  scene.add(mesh(new THREE.BoxGeometry(5.1,1.65,.12), shell, 0,.88,-1.74));
  scene.add(mesh(new THREE.BoxGeometry(.12,1.65,3.6), shell,-2.49,.88,0));
  scene.add(mesh(new THREE.BoxGeometry(.12,1.65,3.6), shell, 2.49,.88,0));
  scene.add(mesh(new THREE.BoxGeometry(5.1,1.65,.08), glass,0,.88,1.74));
  lid = new THREE.Group();
  lid.position.set(0,1.75,-1.74);
  lid.add(mesh(new THREE.BoxGeometry(5.2,.15,3.7), shell,0,0,1.82));
  lid.add(mesh(new THREE.BoxGeometry(4.55,.025,3.05), rim,0,.09,1.82));
  scene.add(lid);
  contents = new THREE.Group();
  scene.add(contents);
  resizeObserver = new ResizeObserver(render);
  resizeObserver.observe(host);
  render();
}

function render() {
  if (!renderer) return;
  const width = Math.max(1,host.clientWidth);
  const height = Math.max(1,host.clientHeight);
  if (renderer.domElement.width !== Math.round(width*renderer.getPixelRatio()) ||
      renderer.domElement.height !== Math.round(height*renderer.getPixelRatio())) {
    renderer.setSize(width,height,false);
    camera.aspect = width/height;
    camera.updateProjectionMatrix();
  }
  renderer.render(scene,camera);
}

function fillBoard(world, geometry) {
  const materials = new Set();
  contents.traverse(object => {
    object.geometry?.dispose();
    if (object.material) materials.add(object.material);
  });
  for (const material of materials) material.dispose();
  contents.clear();
  const slot = new THREE.MeshStandardMaterial({color:'#203243', roughness:.95});
  const peg = new THREE.MeshStandardMaterial({color:'#69f2cf', roughness:.34});
  const wall = new THREE.MeshStandardMaterial({color:'#ffb66d', roughness:.6});
  const friction = new THREE.MeshStandardMaterial({color:'#c2affe', roughness:.95});
  const cols = geometry.cols, rows = geometry.rows;
  const dx = 4.4/cols, dz = 2.9/rows;
  for (let i=0; i<cols*rows; i++) {
    const x = -2.2+(i%cols+.5)*dx;
    const z = -1.45+(Math.floor(i/cols)+.5)*dz;
    contents.add(mesh(new THREE.BoxGeometry(dx*.9,.025,dz*.9),slot,x,.09,z));
  }
  for (const feature of world.features) {
    const x = -2.2+(feature.slot%cols+.5)*dx;
    const z = -1.45+(Math.floor(feature.slot/cols)+.5)*dz;
    if (feature.kind === 'peg') {
      contents.add(mesh(new THREE.CylinderGeometry(.22,.22,.6,20),peg,x,.4,z));
    } else if (feature.kind === 'wall') {
      contents.add(mesh(new THREE.BoxGeometry(dx*.75,.65,dz*.28),wall,x,.42,z));
    } else if (feature.kind === 'friction') {
      contents.add(mesh(new THREE.BoxGeometry(dx*.75,.055,dz*.72),friction,x,.14,z));
    }
  }
}

function open(world, geometry) {
  window.__box3dMetrics = null;
  try {
    if (!renderer) makeScene();
  } catch (error) {
    status.textContent = '3D view unavailable; the boards below show the reveal.';
    window.__box3dMetrics = {available:false, error:String(error)};
    return;
  }
  if (animation) cancelAnimationFrame(animation);
  fillBoard(world,geometry);
  lid.rotation.x = 0;
  render();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced) {
    lid.rotation.x = -1.85;
    render();
    status.textContent = 'Lid open. The judge’s board is visible in 3D and below.';
    window.__box3dMetrics = {available:true, reducedMotion:true, frames:1};
    return;
  }
  const started = performance.now();
  const frames = [];
  status.textContent = 'Opening the box…';
  function tick(now) {
    frames.push(now);
    const t = Math.min(1,(now-started)/1300);
    lid.rotation.x = -1.85*(1-Math.pow(1-t,3));
    render();
    if (t < 1) {
      animation = requestAnimationFrame(tick);
    } else {
      animation = null;
      const durationMs = frames.at(-1)-frames[0];
      window.__box3dMetrics = {available:true, reducedMotion:false, frames:frames.length,
        durationMs, fps:durationMs>0 ? (frames.length-1)*1000/durationMs : 0};
      status.textContent = 'Lid open. The judge’s board is visible in 3D and below.';
    }
  }
  animation = requestAnimationFrame(tick);
}

window.box3d = {open};
