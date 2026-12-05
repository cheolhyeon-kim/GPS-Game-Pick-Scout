// Play-style character 3D models (8 lines x 3 classes). Earlier version, kept for reference.
// All original models built only from primitives (spheres, capsules, cylinders, boxes).
// Units: head radius = 1. Soles at y = 0, facing +z.
import * as THREE from "three";

// ------------------------------------------------------------------ materials
const mats = new Map();
function mat(color, opt = {}) {
  const k = color + JSON.stringify(opt);
  if (!mats.has(k)) {
    mats.set(k, new THREE.MeshPhysicalMaterial({
      color, roughness: opt.rough ?? 0.55, metalness: opt.metal ?? 0.0,
      clearcoat: opt.coat ?? 0.25, clearcoatRoughness: 0.4,
      emissive: opt.glow ? new THREE.Color(opt.glow) : new THREE.Color(0x000000),
      emissiveIntensity: opt.glowI ?? 0.0, transparent: opt.alpha !== undefined, opacity: opt.alpha ?? 1,
      side: opt.double ? THREE.DoubleSide : THREE.FrontSide,
    }));
  }
  return mats.get(k);
}
const GOLD = () => mat("#F2C14E", { metal: 0.6, rough: 0.3, coat: 0.6 });
const SILVER = () => mat("#C9D2DC", { metal: 0.7, rough: 0.28, coat: 0.6 });
const DARK = () => mat("#2B2523", { rough: 0.35, coat: 0.6 });
const WHITE = () => mat("#FFFFFF", { rough: 0.4 });

// ------------------------------------------------------------------ shape helpers
function mesh(geo, material, pos = [0, 0, 0], rot = [0, 0, 0], scl = [1, 1, 1]) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(...pos); m.rotation.set(...rot); m.scale.set(...scl);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
const sphere = (r, c, pos, scl, rot) => mesh(new THREE.SphereGeometry(r, 48, 32), c, pos, rot, scl);
const capsule = (r, len, c, pos, rot, scl) => mesh(new THREE.CapsuleGeometry(r, len, 12, 32), c, pos, rot, scl);
const cyl = (rt, rb, h, c, pos, rot, scl) => mesh(new THREE.CylinderGeometry(rt, rb, h, 40), c, pos, rot, scl);
const box = (w, h, d, c, pos, rot) => mesh(roundedBox(w, h, d, Math.min(w, h, d) * 0.22), c, pos, rot);
const torus = (r, t, c, pos, rot, arc = Math.PI * 2, scl) => mesh(new THREE.TorusGeometry(r, t, 16, 64, arc), c, pos, rot, scl);
const cone = (r, h, c, pos, rot) => mesh(new THREE.ConeGeometry(r, h, 32), c, pos, rot);

function roundedBox(w, h, d, r) {
  const shape = new THREE.Shape();
  const x = -w / 2, y = -h / 2;
  shape.moveTo(x + r, y); shape.lineTo(x + w - r, y); shape.quadraticCurveTo(x + w, y, x + w, y + r);
  shape.lineTo(x + w, y + h - r); shape.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  shape.lineTo(x + r, y + h); shape.quadraticCurveTo(x, y + h, x, y + h - r);
  shape.lineTo(x, y + r); shape.quadraticCurveTo(x, y, x + r, y);
  const g = new THREE.ExtrudeGeometry(shape, { depth: d - r, bevelEnabled: true, bevelThickness: r / 2, bevelSize: r / 2, bevelSegments: 4, curveSegments: 8 });
  g.translate(0, 0, -(d - r) / 2);
  return g;
}

// capsule joining two points (arms and legs)
function limb(a, b, r, c) {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b);
  const len = A.distanceTo(B);
  const m = mesh(new THREE.CapsuleGeometry(r, len, 10, 24), c);
  m.position.copy(A.clone().add(B).multiplyScalar(0.5));
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize());
  return m;
}

// ------------------------------------------------------------------ head
const HEAD_Y = 2.2;

function face(g, expr, skin) {
  const ink = DARK();
  if (expr === "sleepy") {
    for (const sx of [-1, 1]) g.add(torus(0.14, 0.035, ink, [sx * 0.36, HEAD_Y - 0.06, 0.9], [0, 0, Math.PI], Math.PI));
  } else {
    for (const sx of [-1, 1]) {
      g.add(sphere(0.17, ink, [sx * 0.36, HEAD_Y - 0.05, 0.86], [1, 1.25, 0.6]));
      g.add(sphere(0.06, WHITE(), [sx * 0.36 + 0.06, HEAD_Y + 0.05, 0.96]));
      g.add(sphere(0.028, WHITE(), [sx * 0.36 - 0.05, HEAD_Y - 0.12, 0.96]));
    }
    if (expr === "fierce") {
      for (const sx of [-1, 1]) g.add(capsule(0.035, 0.18, ink, [sx * 0.37, HEAD_Y + 0.27, 0.9], [0, 0, sx * -1.15]));
    } else {
      for (const sx of [-1, 1]) g.add(capsule(0.03, 0.14, ink, [sx * 0.37, HEAD_Y + 0.28, 0.9], [0, 0, Math.PI / 2 + sx * 0.15]));
    }
  }
  // blush
  const blush = mat("#FF8FA3", { alpha: 0.6, rough: 0.9, coat: 0 });
  for (const sx of [-1, 1]) g.add(sphere(0.15, blush, [sx * 0.58, HEAD_Y - 0.25, 0.78], [1, 0.55, 0.3]));
  // mouth
  if (expr === "grin") { g.add(mesh(new THREE.SphereGeometry(0.13, 32, 16, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), mat("#C2505A"), [0, HEAD_Y - 0.33, 0.9], [0.25, 0, 0], [1.3, 1.0, 0.6])); }
  else if (expr === "sleepy") g.add(sphere(0.06, mat("#C2505A"), [0, HEAD_Y - 0.4, 0.92], [1, 0.8, 0.5]));
  else g.add(torus(0.08, 0.025, ink, [0, HEAD_Y - 0.31, 0.95], [0, 0, Math.PI], Math.PI));
}

function hair(g, style, color) {
  const h = mat(color, { rough: 0.5, coat: 0.35 });
  // crown cap: a slightly larger upper hemisphere
  const capGeo = new THREE.SphereGeometry(1.06, 48, 32, 0, Math.PI * 2, 0, Math.PI * 0.52);
  const cap = mesh(capGeo, h, [0, HEAD_Y + 0.02, -0.02], [-0.18, 0, 0]);
  if (style !== "hood") g.add(cap);
  // fringe
  const bangs = (n, y, spread, r) => {
    for (let i = 0; i < n; i++) {
      const t = (i / (n - 1) - 0.5) * spread;
      g.add(sphere(r, h, [Math.sin(t) * 0.95, HEAD_Y + y, Math.cos(t) * 0.72], [1, 0.8, 0.7]));
    }
  };
  if (style === "spiky") {
    bangs(5, 0.48, 1.9, 0.26);
    for (const [x, z, rx, rz] of [[0, 0.1, -0.2, 0], [-0.45, 0, -0.1, 0.5], [0.45, 0, -0.1, -0.5], [-0.25, -0.45, -0.7, 0.3], [0.25, -0.45, -0.7, -0.3], [0, -0.6, -1.0, 0]])
      g.add(cone(0.24, 0.6, h, [x, HEAD_Y + 0.95, z], [rx, 0, rz]));
  } else if (style === "messy") {
    bangs(6, 0.45, 2.1, 0.25);
    for (const [x, y, z] of [[-0.4, 0.95, 0.2], [0.35, 1.0, 0.1], [0, 1.05, -0.3], [0.6, 0.8, -0.2], [-0.62, 0.78, -0.25]]) g.add(sphere(0.24, h, [x, HEAD_Y + y, z]));
  } else if (style === "neat") {
    bangs(4, 0.55, 1.4, 0.26);
    g.add(sphere(0.3, h, [-0.55, HEAD_Y + 0.62, 0.45], [1.2, 0.7, 0.8]));
  } else if (style === "undercut") {
    bangs(5, 0.62, 1.4, 0.22);
  } else if (style === "pony") {
    bangs(5, 0.5, 1.8, 0.25);
    g.add(sphere(0.2, mat("#E5484D"), [0, HEAD_Y + 0.45, -1.0]));
    g.add(capsule(0.22, 0.6, h, [0, HEAD_Y - 0.15, -1.15], [0.35, 0, 0]));
  } else if (style === "long") {
    bangs(5, 0.5, 2.0, 0.27);
    g.add(capsule(0.85, 0.5, h, [0, HEAD_Y - 0.45, -0.38], [0, 0, 0], [1.1, 1, 0.65]));
    for (const sx of [-1, 1]) g.add(capsule(0.26, 0.75, h, [sx * 0.9, HEAD_Y - 0.5, 0.15], [0, 0, sx * 0.08]));
  } else if (style === "bob") {
    bangs(5, 0.5, 1.9, 0.27);
    for (const sx of [-1, 1]) g.add(sphere(0.38, h, [sx * 0.85, HEAD_Y - 0.25, 0.05], [0.8, 1.1, 1]));
  } else {
    bangs(5, 0.52, 1.8, 0.25);
  }
}

function headGroup(s) {
  const g = new THREE.Group();
  const skin = mat(s.skin, { rough: 0.6, coat: 0.15 });
  g.add(sphere(1, skin, [0, HEAD_Y, 0], [1.06, 0.97, 1]));
  for (const sx of [-1, 1]) g.add(sphere(0.2, skin, [sx * 1.03, HEAD_Y - 0.05, 0], [0.6, 1, 1]));
  face(g, s.expr, skin);
  hair(g, s.hair, s.hairColor);
  return g;
}

// ------------------------------------------------------------------ body
const SH = 1.32; // shoulder height
const HAND_L = [-0.78, 0.72, 0.28], HAND_R = [0.78, 0.72, 0.28];

function bodyGroup(s) {
  const g = new THREE.Group();
  const top = mat(s.top), legs = mat(s.legs), shoes = mat(s.shoes, { rough: 0.35, coat: 0.6 });
  const skin = mat(s.skin, { rough: 0.6, coat: 0.15 });
  // legs and shoes
  for (const sx of [-1, 1]) {
    g.add(limb([sx * 0.22, 0.55, 0], [sx * 0.24, 0.2, 0.02], 0.17, legs));
    g.add(sphere(0.22, shoes, [sx * 0.25, 0.12, 0.1], [1, 0.65, 1.35]));
  }
  // torso
  g.add(capsule(0.5, 0.42, top, [0, 0.98, 0], [0, 0, 0], [1.08, 1, 0.9]));
  // arms and hands
  const sleeve = mat(s.sleeve || s.top);
  g.add(limb([-0.5, SH - 0.08, 0.02], [HAND_L[0], HAND_L[1] + 0.05, HAND_L[2] - 0.05], 0.15, sleeve));
  g.add(limb([0.5, SH - 0.08, 0.02], [HAND_R[0], HAND_R[1] + 0.05, HAND_R[2] - 0.05], 0.15, sleeve));
  g.add(sphere(0.17, skin, HAND_L));
  g.add(sphere(0.17, skin, HAND_R));
  g.add(cyl(0.2, 0.22, 0.25, skin, [0, 1.48, 0]));  // neck
  return g;
}

// ------------------------------------------------------------------ props
const P = {
  belt: (c = "#5A3E2B") => { const g = new THREE.Group(); g.add(torus(0.52, 0.06, mat(c), [0, 0.72, 0], [Math.PI / 2, 0, 0], undefined, [1.08, 0.9, 1])); g.add(box(0.2, 0.16, 0.08, GOLD(), [0, 0.72, 0.5])); return g; },
  vest: (c) => { const g = new THREE.Group(); for (const sx of [-1, 1]) g.add(box(0.36, 0.72, 0.12, mat(c), [sx * 0.27, 0.98, 0.42], [0.1, sx * 0.25, 0])); return g; },
  cape: (c, trim) => { const g = new THREE.Group(); const geo = new THREE.CylinderGeometry(0.55, 0.95, 1.35, 40, 1, true, Math.PI * 0.55, Math.PI * 0.9);
    g.add(mesh(geo, mat(c, { double: true }), [0, 0.82, -0.08])); if (trim) g.add(torus(0.95, 0.045, GOLD(), [0, 0.16, -0.08], [-Math.PI / 2, 0, Math.PI * 0.05], Math.PI * 0.9)); return g; },
  headband: (c, gold) => { const g = new THREE.Group(); g.add(torus(1.02, 0.08, mat(c), [0, HEAD_Y + 0.42, -0.02], [Math.PI / 2 - 0.2, 0, 0], undefined, [1.04, 1, 1]));
    for (const sx of [0.2, -0.15]) g.add(box(0.12, 0.45, 0.05, mat(c), [0.95, HEAD_Y + 0.2 + sx, -0.55], [0.3, 0.5, sx * 2]));
    if (gold) g.add(sphere(0.12, GOLD(), [0, HEAD_Y + 0.62, 0.93], [1, 1, 0.6])); return g; },
  blaster: (big, glow) => { const g = new THREE.Group(); const c = mat(big ? "#3B4252" : "#5E6B7D", { rough: 0.3, coat: 0.6 });
    g.add(box(big ? 0.75 : 0.55, 0.22, 0.22, c, [0.2, 0.05, 0.1]));
    g.add(box(0.14, 0.3, 0.16, c, [0.02, -0.12, 0.05], [0, 0, 0.2]));
    g.add(sphere(0.09, mat(glow ? "#7FE3FF" : "#9AA5B4", { glow: glow ? "#7FE3FF" : undefined, glowI: glow ? 1.4 : 0 }), [big ? 0.6 : 0.5, 0.05, 0.1]));
    g.position.set(...HAND_R); g.rotation.set(0, -0.5, 0); return g; },
  dogtag: () => { const g = new THREE.Group(); g.add(torus(0.3, 0.015, SILVER(), [0, 1.3, 0.25], [1.2, 0, 0])); g.add(box(0.12, 0.17, 0.03, SILVER(), [0, 1.05, 0.48])); return g; },
  armor: () => { const g = new THREE.Group(); g.add(capsule(0.53, 0.34, SILVER(), [0, 1.0, 0.01], [0, 0, 0], [1.08, 0.95, 0.92]));
    for (const sx of [-1, 1]) g.add(sphere(0.25, SILVER(), [sx * 0.55, 1.3, 0], [1, 0.75, 1]));
    g.add(mesh(new THREE.OctahedronGeometry(0.13), GOLD(), [0, 1.05, 0.5])); return g; },
  scroll: () => { const g = new THREE.Group(); g.add(cyl(0.09, 0.09, 0.55, mat("#F3E3BC"), [0, 0, 0], [0, 0, Math.PI / 2])); for (const sx of [-1, 1]) g.add(cyl(0.11, 0.11, 0.06, mat("#B08A55"), [sx * 0.29, 0, 0], [0, 0, Math.PI / 2])); g.position.set(...HAND_L); return g; },
  compass: () => { const g = new THREE.Group(); g.add(cyl(0.18, 0.18, 0.06, GOLD(), [0, 0, 0], [Math.PI / 2, 0, 0])); g.add(cyl(0.15, 0.15, 0.07, WHITE(), [0, 0, 0.01], [Math.PI / 2, 0, 0])); g.add(cone(0.04, 0.2, mat("#E5484D"), [0, 0.03, 0.06])); g.position.set(HAND_R[0], HAND_R[1] + 0.05, HAND_R[2] + 0.12); return g; },
  safari: (feather) => { const g = new THREE.Group(); const c = mat("#D9C29A"); g.add(cyl(1.45, 1.45, 0.07, c, [0, HEAD_Y + 0.62, 0], [-0.12, 0, 0]));
    g.add(sphere(0.86, c, [0, HEAD_Y + 0.7, -0.06], [1.08, 0.75, 1.05])); g.add(cyl(0.9, 0.93, 0.14, mat("#7A4E2D"), [0, HEAD_Y + 0.73, -0.06], [-0.12, 0, 0]));
    if (feather) g.add(capsule(0.08, 0.8, mat("#E5484D"), [0.75, HEAD_Y + 1.25, -0.3], [0.3, 0, -0.6], [1, 1, 0.4])); return g; },
  lantern: () => { const g = new THREE.Group(); g.add(cyl(0.16, 0.16, 0.32, mat("#FFE9A8", { glow: "#FFC95E", glowI: 1.5 }), [0, -0.25, 0]));
    g.add(cyl(0.2, 0.2, 0.06, mat("#6B4FA0"), [0, -0.07, 0])); g.add(cyl(0.2, 0.2, 0.06, mat("#6B4FA0"), [0, -0.43, 0])); g.add(torus(0.1, 0.02, DARK(), [0, 0.03, 0], [0, 0, 0]));
    const light = new THREE.PointLight("#FFC95E", 1.5, 3); light.position.set(0, -0.25, 0.3); g.add(light); g.position.set(...HAND_R); return g; },
  coat: (c) => { const g = new THREE.Group(); g.add(cyl(0.58, 0.72, 0.95, mat(c), [0, 0.82, -0.02], [0, 0, 0], [1, 1, 0.85])); g.add(capsule(0.08, 0.8, GOLD(), [0, 0.9, 0.55], [0.08, 0, 0], [1, 1, 0.4])); return g; },
  hood: (c) => { const g = new THREE.Group(); const geo = new THREE.SphereGeometry(1.14, 48, 32, Math.PI * 0.8, Math.PI * 1.4, 0, Math.PI * 0.75);
    g.add(mesh(geo, mat(c, { double: true }), [0, HEAD_Y + 0.02, -0.02], [0.15, 0, 0])); g.add(torus(0.9, 0.12, mat(c), [0, HEAD_Y - 0.05, 0.42], [0.2, 0, 0], Math.PI * 2, [1.05, 1.12, 1])); return g; },
  staff: () => { const g = new THREE.Group(); g.add(cyl(0.06, 0.06, 2.1, mat("#9C6B43"), [0, 0.3, 0])); g.add(sphere(0.12, mat("#9C6B43"), [0, 1.37, 0])); g.position.set(HAND_R[0], HAND_R[1] - 0.3, HAND_R[2]); return g; },
  backpack: () => { const g = new THREE.Group(); g.add(box(0.75, 0.85, 0.42, mat("#E08A3C"), [0, 1.0, -0.6])); g.add(box(0.55, 0.3, 0.12, mat("#C46E25"), [0, 0.85, -0.83])); return g; },
  torch: () => { const g = new THREE.Group(); g.add(cyl(0.06, 0.05, 0.7, mat("#7A4E2D"), [0, 0.2, 0])); g.add(cone(0.15, 0.4, mat("#FF9F45", { glow: "#FF7A1A", glowI: 1.6 }), [0, 0.7, 0]));
    g.add(cone(0.08, 0.22, mat("#FFE08A", { glow: "#FFE08A", glowI: 2 }), [0, 0.64, 0.02])); const l = new THREE.PointLight("#FFA040", 2, 3); l.position.set(0, 0.7, 0.3); g.add(l); g.position.set(...HAND_R); return g; },
  sword: () => { const g = new THREE.Group(); g.add(box(0.14, 1.1, 0.05, mat("#FFF4C2", { metal: 0.5, rough: 0.2, glow: "#FFF0A0", glowI: 0.6 }), [0, 0.75, 0])); g.add(cone(0.1, 0.18, mat("#FFF4C2", { metal: 0.5, glow: "#FFF0A0", glowI: 0.6 }), [0, 1.38, 0], [0, Math.PI / 4, 0]));
    g.add(box(0.48, 0.09, 0.12, GOLD(), [0, 0.18, 0])); g.add(cyl(0.05, 0.05, 0.25, mat("#6B4226"), [0, 0.02, 0])); g.position.set(...HAND_R); g.rotation.set(0, 0, -0.15); return g; },
  shield: () => { const g = new THREE.Group(); g.add(cyl(0.45, 0.45, 0.1, mat("#2C5AA0", { coat: 0.6 }), [0, 0, 0], [Math.PI / 2, 0, 0])); g.add(torus(0.45, 0.05, GOLD(), [0, 0, 0.02]));
    g.add(mesh(new THREE.OctahedronGeometry(0.15), GOLD(), [0, 0, 0.1])); g.position.set(HAND_L[0] - 0.05, HAND_L[1] + 0.1, HAND_L[2] + 0.12); g.rotation.set(0, -0.5, 0); return g; },
  circlet: () => torus(1.0, 0.06, GOLD(), [0, HEAD_Y + 0.42, -0.02], [Math.PI / 2 - 0.2, 0, 0], undefined, [1.04, 1, 1]),
  glasses: () => { const g = new THREE.Group(); for (const sx of [-1, 1]) { g.add(torus(0.22, 0.035, DARK(), [sx * 0.36, HEAD_Y - 0.04, 0.98])); g.add(cyl(0.2, 0.2, 0.01, mat("#DDF3FF", { alpha: 0.35 }), [sx * 0.36, HEAD_Y - 0.04, 0.96], [Math.PI / 2, 0, 0])); }
    g.add(capsule(0.025, 0.12, DARK(), [0, HEAD_Y - 0.02, 1.0], [0, 0, Math.PI / 2])); return g; },
  tie: (c) => { const g = new THREE.Group(); g.add(box(0.12, 0.08, 0.06, mat(c), [0, 1.36, 0.43])); g.add(box(0.12, 0.42, 0.05, mat(c), [0, 1.08, 0.47], [0.12, 0, 0])); return g; },
  notebook: () => { const g = new THREE.Group(); g.add(box(0.38, 0.5, 0.07, mat("#F7F3E8"))); g.add(box(0.4, 0.52, 0.03, mat("#4A78B5"), [0, 0, -0.05])); g.position.set(HAND_L[0], HAND_L[1] + 0.1, HAND_L[2] + 0.12); g.rotation.set(-0.2, 0.4, 0); return g; },
  pencil: () => { const g = new THREE.Group(); g.add(cyl(0.035, 0.035, 0.45, mat("#F5C84B"))); g.add(cone(0.035, 0.08, DARK(), [0, -0.26, 0], [Math.PI, 0, 0])); g.position.set(HAND_R[0], HAND_R[1] + 0.1, HAND_R[2] + 0.05); g.rotation.set(0, 0, 0.5); return g; },
  buttons: () => { const g = new THREE.Group(); for (const y of [1.25, 1.05, 0.85]) g.add(sphere(0.045, GOLD(), [0, y, 0.48])); for (const sx of [-1, 1]) g.add(box(0.36, 0.08, 0.3, GOLD(), [sx * 0.5, 1.4, 0], [0, 0, -sx * 0.25])); return g; },
  chess: () => { const g = new THREE.Group(); const w = mat("#FBF7EF", { coat: 0.6 }); g.add(cyl(0.18, 0.2, 0.08, w)); g.add(cyl(0.08, 0.14, 0.35, w, [0, 0.2, 0])); g.add(sphere(0.12, w, [0, 0.42, 0]));
    g.add(box(0.05, 0.2, 0.05, w, [0, 0.6, 0])); g.add(box(0.14, 0.05, 0.05, w, [0, 0.62, 0])); g.position.set(HAND_R[0] + 0.05, HAND_R[1] + 0.1, HAND_R[2] + 0.12); return g; },
  bicorne: () => { const g = new THREE.Group(); const c = mat("#1F2A44"); g.add(mesh(new THREE.SphereGeometry(1, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2), c, [0, HEAD_Y + 0.55, -0.05], [0, 0, 0], [1.55, 0.7, 0.5]));
    g.add(torus(1.0, 0.04, GOLD(), [0, HEAD_Y + 0.57, -0.05], [Math.PI / 2, 0, 0], Math.PI * 2, [1.55, 0.5, 1])); g.add(sphere(0.12, GOLD(), [0, HEAD_Y + 0.95, 0.3])); return g; },
  fan: () => { const g = new THREE.Group(); for (let i = -2; i <= 2; i++) g.add(capsule(0.09, 0.55, mat("#FBF7EF"), [i * 0.1, 0.45, 0], [0, 0, i * 0.25], [1, 1, 0.3])); g.add(cyl(0.04, 0.04, 0.4, mat("#7A4E2D"), [0, 0.05, 0])); g.position.set(...HAND_R); return g; },
  overalls: () => { const g = new THREE.Group(); const c = mat("#4A78B5"); g.add(box(0.7, 0.55, 0.2, c, [0, 0.82, 0.36])); for (const sx of [-1, 1]) { g.add(box(0.1, 0.45, 0.06, c, [sx * 0.26, 1.2, 0.44])); g.add(sphere(0.05, GOLD(), [sx * 0.26, 1.03, 0.48])); } return g; },
  hammer: () => { const g = new THREE.Group(); g.add(cyl(0.05, 0.05, 0.8, mat("#9C6B43"), [0, 0.15, 0])); g.add(box(0.42, 0.2, 0.2, mat("#8A93A3", { metal: 0.6, rough: 0.3 }), [0, 0.55, 0])); g.position.set(...HAND_R); return g; },
  hardhat: (c) => { const g = new THREE.Group(); const m = mat(c, { rough: 0.3, coat: 0.8 }); g.add(sphere(1.0, m, [0, HEAD_Y + 0.45, -0.03], [1.07, 0.72, 1.05]));
    g.add(cyl(1.18, 1.18, 0.07, m, [0, HEAD_Y + 0.44, 0.08])); g.add(box(0.12, 0.5, 1.6, m, [0, HEAD_Y + 0.88, 0], [Math.PI / 2 - 1.55, 0, 0])); return g; },
  safety: () => { const g = new THREE.Group(); for (const sx of [-1, 1]) { g.add(box(0.36, 0.72, 0.12, mat("#F28C28"), [sx * 0.27, 0.98, 0.42], [0.1, sx * 0.25, 0])); g.add(box(0.37, 0.07, 0.13, mat("#E8EEF2", { rough: 0.2 }), [sx * 0.27, 0.9, 0.43], [0.1, sx * 0.25, 0])); } return g; },
  blueprint: () => { const g = new THREE.Group(); g.add(cyl(0.1, 0.1, 0.7, mat("#5C8DD6"), [0, 0, 0], [0, 0, Math.PI / 2])); g.position.set(...HAND_L); return g; },
  tablet: () => { const g = new THREE.Group(); g.add(box(0.5, 0.36, 0.05, DARK())); g.add(box(0.44, 0.3, 0.02, mat("#7FD6F5", { glow: "#7FD6F5", glowI: 0.8 }), [0, 0, 0.03]));
    for (const [x, h] of [[-0.12, 0.25], [0, 0.4], [0.12, 0.3]]) g.add(box(0.07, h, 0.07, mat("#9BE7FF", { alpha: 0.7, glow: "#2BB3E0", glowI: 1 }), [x, 0.25 + h / 2, 0.05]));
    g.position.set(HAND_R[0], HAND_R[1] + 0.1, HAND_R[2] + 0.12); g.rotation.set(-0.3, -0.4, 0); return g; },
  suit: () => { const g = new THREE.Group(); g.add(mesh(new THREE.ConeGeometry(0.18, 0.4, 3), WHITE(), [0, 1.27, 0.43], [Math.PI, 0, 0], [1, 1, 0.3])); g.add(box(0.1, 0.36, 0.05, mat("#C0392B"), [0, 1.1, 0.48])); return g; },
  earbuds: () => { const g = new THREE.Group(); for (const sx of [-1, 1]) g.add(sphere(0.1, WHITE(), [sx * 1.08, HEAD_Y - 0.08, 0.05])); return g; },
  hoodie: () => { const g = new THREE.Group(); g.add(box(0.55, 0.22, 0.1, mat("#7CC2A4"), [0, 0.82, 0.45])); for (const sx of [-1, 1]) g.add(cyl(0.02, 0.02, 0.3, WHITE(), [sx * 0.12, 1.22, 0.47])); return g; },
  cardigan: () => { const g = new THREE.Group(); for (const sx of [-1, 1]) { g.add(box(0.36, 0.78, 0.1, mat("#E3CDA8"), [sx * 0.27, 0.96, 0.42], [0.1, sx * 0.25, 0])); g.add(sphere(0.04, mat("#8B6B4A"), [sx * 0.1, 1.0, 0.5])); } return g; },
  mug: () => { const g = new THREE.Group(); g.add(cyl(0.17, 0.15, 0.32, WHITE())); g.add(cyl(0.15, 0.15, 0.02, mat("#6B4226"), [0, 0.15, 0])); g.add(torus(0.1, 0.03, WHITE(), [0.18, 0, 0], [0, 0, 0]));
    g.add(box(0.2, 0.09, 0.03, mat("#F08A8A"), [0, 0, 0.17])); for (const x of [-0.05, 0.06]) g.add(capsule(0.025, 0.18, mat("#E8E2D8", { alpha: 0.7 }), [x, 0.35, 0], [0, 0, x * 3])); g.position.set(HAND_R[0] - 0.05, HAND_R[1] + 0.12, HAND_R[2] + 0.15); return g; },
  blanket: () => { const g = new THREE.Group(); const geo = new THREE.CylinderGeometry(0.75, 1.0, 1.4, 40, 1, true, Math.PI * 0.6, Math.PI * 0.8);
    g.add(mesh(geo, mat("#7BAFD4", { double: true, rough: 0.9, coat: 0 }), [0, 0.95, -0.05])); return g; },
  cat: () => { const g = new THREE.Group(); const c = mat("#F5A65B", { rough: 0.8 }); g.add(sphere(0.38, c, [0, 0.9, 0.55], [1.1, 0.9, 0.8])); g.add(sphere(0.27, c, [0, 1.2, 0.68]));
    for (const sx of [-1, 1]) { g.add(cone(0.09, 0.16, c, [sx * 0.15, 1.42, 0.66], [0, 0, -sx * 0.3])); g.add(torus(0.035, 0.012, DARK(), [sx * 0.09, 1.22, 0.93], [0, 0, Math.PI], Math.PI)); }
    g.add(sphere(0.03, mat("#C2505A"), [0, 1.16, 0.95])); return g; },
  bow: () => { const g = new THREE.Group(); const c = mat("#FFB3C7"); for (const sx of [-1, 1]) g.add(sphere(0.18, c, [0.55 + sx * 0.15, HEAD_Y + 0.85, 0.3], [1, 0.7, 0.5])); g.add(sphere(0.08, c, [0.55, HEAD_Y + 0.85, 0.35])); return g; },
  pajamas: () => { const g = new THREE.Group(); for (const [x, y] of [[-0.2, 1.1], [0.15, 0.85], [0.3, 1.2], [-0.25, 0.75]]) g.add(sphere(0.05, WHITE(), [x, y, 0.47], [1, 1, 0.3])); return g; },
  cap: (c) => { const g = new THREE.Group(); const m = mat(c, { coat: 0.5 }); g.add(sphere(1.0, m, [0, HEAD_Y + 0.42, -0.03], [1.05, 0.68, 1.03])); g.add(box(0.75, 0.06, 0.6, m, [0, HEAD_Y + 0.4, -1.1], [-0.15, 0, 0])); g.add(sphere(0.08, WHITE(), [0, HEAD_Y + 1.1, 0])); return g; },
  carkey: () => { const g = new THREE.Group(); g.add(box(0.2, 0.3, 0.1, DARK())); g.add(sphere(0.05, mat("#E5484D"), [0, 0.03, 0.06])); g.add(torus(0.08, 0.02, SILVER(), [0, 0.2, 0])); g.position.set(HAND_R[0], HAND_R[1] + 0.05, HAND_R[2] + 0.15); return g; },
  stripes: (c) => { const g = new THREE.Group(); for (const sx of [-1, 1]) g.add(box(0.08, 0.75, 0.04, mat(c), [sx * 0.2, 0.98, 0.47])); g.add(box(0.2, 0.14, 0.04, mat("#F5C84B"), [0.25, 1.2, 0.45])); return g; },
  helmet: () => { const g = new THREE.Group(); g.add(sphere(0.38, mat("#E5484D", { rough: 0.2, coat: 1 }))); g.add(sphere(0.3, mat("#2F3640", { rough: 0.1, coat: 1 }), [0, 0.02, 0.15], [1.1, 0.6, 0.8])); g.add(box(0.1, 0.5, 0.05, WHITE(), [0, 0.1, 0.33], [0.4, 0, 0]));
    g.position.set(HAND_L[0] - 0.05, HAND_L[1] + 0.1, HAND_L[2] + 0.05); return g; },
  laurel: () => { const g = new THREE.Group(); const c = mat("#5BAA5F", { coat: 0.5 });
    for (let i = 0; i < 7; i++) for (const sx of [-1, 1]) { const a = -0.9 + i * 0.32;
      g.add(sphere(0.17, c, [sx * 1.04 * Math.cos(a * 0.6), HEAD_Y + 0.3 + i * 0.07, Math.sin(a) * 0.85], [1, 0.45, 0.6], [0, -sx * a, sx * 0.6])); }
    g.add(sphere(0.12, GOLD(), [0, HEAD_Y + 0.62, 0.9])); return g; },
  trophy: () => { const g = new THREE.Group(); const m = GOLD(); g.add(cyl(0.28, 0.12, 0.38, m, [0, 0.38, 0])); for (const sx of [-1, 1]) g.add(torus(0.1, 0.03, m, [sx * 0.27, 0.42, 0], [0, 0, 0]));
    g.add(cyl(0.04, 0.04, 0.15, m, [0, 0.12, 0])); g.add(box(0.3, 0.1, 0.2, mat("#8B5E3C"), [0, 0.03, 0])); g.position.set(HAND_R[0], HAND_R[1] + 0.05, HAND_R[2] + 0.05); return g; },
  banner: (big, royal) => { const g = new THREE.Group(); const top = big ? 2.4 : 1.4; g.add(cyl(0.05, 0.05, top + 0.6, royal ? GOLD() : mat("#9C6B43"), [0, top / 2 - 0.3, 0]));
    const flag = mat(royal ? "#B22E3A" : "#8C3B4A", { double: true, rough: 0.8, coat: 0 });
    if (big) { g.add(box(0.75, 0.95, 0.04, flag, [0.42, top - 0.6, 0])); g.add(mesh(new THREE.OctahedronGeometry(0.16), GOLD(), [0.42, top - 0.55, 0.05])); g.add(sphere(0.1, GOLD(), [0, top + 0.02, 0])); }
    else g.add(mesh(new THREE.ConeGeometry(0.28, 0.6, 3), flag, [0.3, top - 0.35, 0], [0, 0, -Math.PI / 2], [1, 1, 0.15]));
    g.position.set(HAND_R[0], HAND_R[1] - 0.25, HAND_R[2]); return g; },
  pauldrons: () => { const g = new THREE.Group(); for (const sx of [-1, 1]) g.add(sphere(0.26, SILVER(), [sx * 0.55, 1.3, 0], [1, 0.75, 1])); return g; },
  emblem: () => mesh(new THREE.OctahedronGeometry(0.13), GOLD(), [0, 1.02, 0.5]),
  crown: () => { const g = new THREE.Group(); g.add(cyl(0.6, 0.62, 0.3, GOLD(), [0, HEAD_Y + 0.95, -0.08], [-0.15, 0, 0]));
    for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; g.add(cone(0.1, 0.3, GOLD(), [Math.sin(a) * 0.55, HEAD_Y + 1.22, Math.cos(a) * 0.55 - 0.1])); }
    g.add(sphere(0.09, mat("#E5484D", { rough: 0.1, coat: 1 }), [0, HEAD_Y + 0.98, 0.53])); return g; },
  ermine: () => { const g = new THREE.Group(); g.add(torus(0.5, 0.12, WHITE(), [0, 1.38, 0], [Math.PI / 2, 0, 0], undefined, [1.1, 1, 1])); return g; },
};

// ------------------------------------------------------------------ outfit per line and class
export function spec(key, tier) {
  const s = { skin: "#F6CBA8", hairColor: "#3B2A22", hair: "short", expr: "smile", top: "#CCCCCC", sleeve: null, legs: "#4B5563", shoes: "#2F2A28", extras: [] };
  const add = (...xs) => s.extras.push(...xs);
  if (key === "charger") {
    Object.assign(s, { skin: "#F1C29B", hairColor: "#2E211B", hair: "spiky", expr: "fierce", legs: "#4A5240", top: "#7D8C52" });
    if (tier === 0) add(P.dogtag());
    if (tier === 1) add(P.headband("#E5484D"), P.vest("#4F5A35"), P.belt(), P.blaster(false, false));
    if (tier === 2) { s.top = "#B9C3CF"; s.sleeve = "#8E99A8"; add(P.headband("#E5484D", true), P.armor(), P.cape("#C0392B", true), P.blaster(true, true)); }
  } else if (key === "explorer") {
    Object.assign(s, { skin: "#FFDCC2", hairColor: "#8A5A3B", hair: "pony", legs: "#A68A5B", shoes: "#6B4226", top: "#EFE6D2" });
    if (tier === 0) add(P.vest("#9C6B43"), P.scroll());
    if (tier === 1) add(P.vest("#9C6B43"), P.belt(), P.safari(false), P.scroll(), P.compass());
    if (tier === 2) { s.sleeve = "#6B4FA0"; add(P.coat("#6B4FA0"), P.belt(), P.safari(true), P.scroll(), P.lantern()); }
  } else if (key === "adventurer") {
    Object.assign(s, { skin: "#E9B88F", hairColor: "#2D2D3A", hair: "messy", expr: "grin", legs: "#5C4A3A", shoes: "#4A3528" });
    if (tier === 0) { s.top = "#A08060"; s.sleeve = "#8B6B4A"; s.hair = "hood"; add(P.hood("#8B6B4A"), P.staff()); }
    if (tier === 1) { s.top = "#4E8A55"; add(P.headband("#E5484D"), P.belt(), P.backpack(), P.torch()); }
    if (tier === 2) { s.top = "#3D6FB5"; s.sleeve = "#2C5AA0"; add(P.circlet(), P.belt(), P.emblem(), P.cape("#2FA39A", true), P.sword(), P.shield()); }
  } else if (key === "strategist") {
    Object.assign(s, { skin: "#FFE0C7", hairColor: "#1F2A44", hair: "neat", expr: "calm", legs: "#3A4256" });
    add(P.glasses());
    if (tier === 0) { s.top = "#F7F7F7"; add(P.tie("#2F4A7A"), P.notebook(), P.pencil()); }
    if (tier === 1) { s.top = "#2F4A7A"; add(P.buttons(), P.notebook(), P.chess()); }
    if (tier === 2) { s.top = "#1F2A44"; s.legs = "#14203A"; add(P.bicorne(), P.coat("#24345A"), P.cape("#14203A"), P.fan()); }
  } else if (key === "builder") {
    Object.assign(s, { skin: "#F1C29B", hairColor: "#B5651D", hair: "short", legs: "#4A78B5", shoes: "#6B4226", top: "#F5C84B" });
    if (tier === 0) add(P.overalls(), P.hammer());
    if (tier === 1) add(P.overalls(), P.safety(), P.hardhat("#F5C84B"), P.blueprint(), P.hammer());
    if (tier === 2) { s.top = "#3A3F4B"; s.legs = "#2D313A"; s.shoes = "#1E1E1E"; add(P.suit(), P.hardhat("#F2C14E"), P.blueprint(), P.tablet()); }
  } else if (key === "chiller") {
    Object.assign(s, { skin: "#FFDCC2", hairColor: "#5B3A29", hair: "long", expr: "sleepy", legs: "#B8BEC8", shoes: "#F7F7F7" });
    if (tier === 0) { s.top = "#8FD3B6"; add(P.earbuds(), P.hoodie()); }
    if (tier === 1) { s.top = "#FBF3E4"; s.sleeve = "#E3CDA8"; add(P.cardigan(), P.mug()); }
    if (tier === 2) { s.top = "#F2D1DC"; s.legs = "#F2D1DC"; s.shoes = "#FFFFFF"; add(P.pajamas(), P.blanket(), P.cat(), P.bow()); }
  } else if (key === "racer") {
    Object.assign(s, { skin: "#D9A07A", hairColor: "#151515", hair: "undercut", expr: "grin", legs: "#2F3640", shoes: "#E5484D" });
    if (tier === 0) { s.top = "#7FB8E6"; add(P.cap("#E5484D"), P.carkey()); }
    if (tier === 1) { s.top = "#3BA7E0"; s.legs = "#3BA7E0"; add(P.stripes("#FFFFFF"), P.belt("#2F3640"), P.helmet()); }
    if (tier === 2) { s.top = "#FBF7EF"; s.legs = "#FBF7EF"; add(P.stripes("#F2C14E"), P.belt("#2F3640"), P.laurel(), P.helmet(), P.trophy()); }
  } else if (key === "guildmaster") {
    Object.assign(s, { skin: "#F6C9A4", hairColor: "#C9A227", hair: "long", legs: "#5A3E2B", shoes: "#3B2A22", top: "#8C3B4A" });
    if (tier === 0) add(P.emblem(), P.belt(), P.banner(false, false));
    if (tier === 1) { s.sleeve = "#9AA5B4"; add(P.pauldrons(), P.emblem(), P.belt(), P.banner(true, false)); }
    if (tier === 2) { s.top = "#B22E3A"; s.sleeve = "#B22E3A"; add(P.crown(), P.ermine(), P.emblem(), P.belt(), P.cape("#9E1F2C", true), P.banner(true, true)); }
  }
  return s;
}

// 2nd class: a glowing ring under the feet + floating sparkles
function aura(color) {
  const g = new THREE.Group();
  g.add(mesh(new THREE.RingGeometry(1.05, 1.35, 64), mat(color, { glow: color, glowI: 1.2, alpha: 0.75, double: true }), [0, 0.02, 0], [-Math.PI / 2, 0, 0]));
  for (const [x, y, z, s] of [[-1.6, 3.4, 0.2, 1], [1.7, 3.0, 0.1, 0.8], [1.5, 1.2, 0.5, 0.7], [-1.5, 1.6, 0.4, 0.6]]) {
    g.add(mesh(new THREE.OctahedronGeometry(0.16 * s), mat("#FFE08A", { glow: "#FFD24A", glowI: 1.6 }), [x, y, z], [0.3, 0.5, 0], [1, 1.6, 1]));
  }
  return g;
}

export function buildCharacter(key, tier, color) {
  const s = spec(key, tier);
  const root = new THREE.Group();
  root.add(bodyGroup(s));
  root.add(headGroup(s));
  for (const e of s.extras) root.add(e);
  if (tier === 2) root.add(aura(color));
  return root;
}
