// Test-lab props (fig3d/props): a climate test chamber with glass walls on a plinth, a small quadcopter on a test stand, a dial knob
// with detents, a radio mast, a wall thermometer, and the drone's status screens (running / stopped / restarting). First made for the
// software-testing demo 《极寒试验箱》 (projects/cold-chamber-livebook-cn); course-neutral, generic shapes, no maker's name or logo.
// Every mesh carries a material slot (looks.js turns slots into materials). All wording on screens is a parameter.
import * as T from 'three';
import { slab, cyl, lathe, torus, ball, pipe, screen, led, canvasTex, group, at, tag, TAU } from './kit.js';

const FONT = '"Noto Sans CJK SC","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif';

// ---------------------------------------------------------------- the drone's status screen
// state 'ok': dark panel, a green status bar, the setting lines and the firmware word; 'crash': a plain blue field with a big word and a
// small line; 'boot': dark with a progress bar (progress 0..1). lines: up to four short strings. Returns a CanvasTexture.
export function droneScreen({ state = 'ok', title = '', word = '', lines = [], sub = '', progress = 0 } = {}) {
  return canvasTex(512, 300, (g, w, h) => {
    g.textBaseline = 'middle';
    if (state === 'crash') {
      g.fillStyle = '#1f4fbf'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#2a5cd0'; for (let y = 0; y < h; y += 20) g.fillRect(0, y, w, 8);
      g.fillStyle = '#ffffff'; g.font = `bold ${Math.round(h * 0.2)}px ${FONT}`; g.fillText(word, w * 0.07, h * 0.36);
      g.font = `${Math.round(h * 0.1)}px ${FONT}`; g.fillText(sub, w * 0.07, h * 0.66);
      return;
    }
    g.fillStyle = '#0f1a24'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#1b3243'; g.fillRect(0, 0, w, h * 0.18);
    g.fillStyle = '#dbe8f2'; g.font = `${Math.round(h * 0.1)}px ${FONT}`; g.fillText(title, w * 0.05, h * 0.09);
    if (state === 'boot') {
      g.fillStyle = '#163b8f'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#ffffff'; g.font = `bold ${Math.round(h * 0.17)}px ${FONT}`; g.fillText(word, w * 0.07, h * 0.4);
      g.fillStyle = '#2a4f9e'; g.fillRect(w * 0.07, h * 0.62, w * 0.86, h * 0.1);
      g.fillStyle = '#9cc2ff'; g.fillRect(w * 0.07, h * 0.62, w * 0.86 * Math.max(0, Math.min(1, progress)), h * 0.1);
      return;
    }
    // the setting: up to four lines, in two columns, big enough to read on the small screen
    g.font = `bold ${Math.round(h * 0.12)}px ${FONT}`;
    lines.slice(0, 4).forEach((t, i) => { g.fillStyle = '#cfe0ee'; g.fillText(t, w * (0.05 + (i % 2) * 0.48), h * (0.36 + Math.floor(i / 2) * 0.2)); });
    g.fillStyle = '#2f9e64'; g.fillRect(0, h * 0.76, w, h * 0.24);
    g.fillStyle = '#ffffff'; g.font = `bold ${Math.round(h * 0.15)}px ${FONT}`; g.fillText(word, w * 0.05, h * 0.88);
  });
}

// ---------------------------------------------------------------- a small quadcopter
// userData: rotors (4 groups that spin about y), screen (the status screen mesh, tilted to face up and back), bars (4 battery LED
// meshes), antenna (an Object3D at the antenna tip), body
export function drone({ tone = '#e8e6e0', tex = droneScreen() } = {}) {
  const g = new T.Group();
  g.name = 'drone';
  const body = new T.Group();
  body.add(slab(0.24, 0.07, 0.17, 'plasticLight', { r: 0.035, bevel: 0.012 }));
  body.add(at(slab(0.2, 0.03, 0.13, 'plastic', { r: 0.03, bevel: 0.008 }), 0, -0.045, 0));          // the belly
  body.add(at(slab(0.07, 0.04, 0.05, 'plastic', { r: 0.012, bevel: 0.005 }), 0, -0.065, 0.075));          // camera pod
  body.add(at(cyl(0.017, 0.017, 0.02, 'rubber', { seg: 20 }), 0, -0.065, 0.1, Math.PI / 2));
  body.add(at(cyl(0.011, 0.011, 0.004, 'screen', { seg: 20 }), 0, -0.065, 0.111, Math.PI / 2));          // the lens: dark glossy, not a transmissive glass (that costs a second pass of the scene every frame)
  g.add(body);
  // four arms, motors and two-blade propellers at the corners
  const rotors = [];
  const blade = (() => { const s = new T.Shape(); s.moveTo(0, -0.008); s.quadraticCurveTo(0.07, -0.016, 0.125, -0.006); s.quadraticCurveTo(0.13, 0, 0.125, 0.006); s.quadraticCurveTo(0.07, 0.012, 0, 0.008); s.lineTo(0, -0.008); return s; })();
  [[1, 1], [-1, 1], [-1, -1], [1, -1]].forEach(([sx, sz], i) => {
    const x = sx * 0.19, z = sz * 0.15;
    const arm = pipe([[sx * 0.08, 0.005, sz * 0.05], [x, 0.012, z]], 0.012, 'plastic', { radial: 10 });
    g.add(arm);
    g.add(at(cyl(0.026, 0.028, 0.04, 'plastic', { seg: 24 }), x, 0.03, z));
    g.add(at(cyl(0.02, 0.02, 0.012, 'metal', { seg: 20 }), x, 0.055, z));
    const r = new T.Group();
    for (const a of [0, Math.PI]) {
      const m = tag(new T.Mesh(new T.ExtrudeGeometry(blade, { depth: 0.003, bevelEnabled: false })), 'plastic', { color: i < 2 ? '#2f343c' : '#b3261e' });
      m.rotation.set(Math.PI / 2, 0, a);
      m.position.y = 0.002;
      m.castShadow = false;
      r.add(m);
    }
    r.add(at(cyl(0.008, 0.008, 0.012, 'metal', { seg: 12 }), 0, 0.004, 0));
    r.position.set(x, 0.064, z);
    g.add(r); rotors.push(r);
    // landing legs under the two side arms
  });
  for (const sx of [-1, 1]) {
    g.add(pipe([[sx * 0.07, -0.04, -0.06], [sx * 0.09, -0.12, -0.07], [sx * 0.09, -0.12, 0.07], [sx * 0.07, -0.04, 0.06]], 0.006, 'plastic', { bend: 0.03, radial: 8 }));
  }
  // battery pack on top with four LED segments along its back
  const bat = at(slab(0.12, 0.035, 0.08, 'paintDark', { r: 0.01, bevel: 0.004 }), 0, 0.05, -0.01);
  g.add(bat);
  const bars = [];
  for (let i = 0; i < 4; i++) { const b = tag(new T.Mesh(new T.BoxGeometry(0.018, 0.008, 0.004)), 'led', { color: '#35d07f', on: true }); b.castShadow = false; b.position.set(-0.033 + i * 0.022, 0.05, 0.031); g.add(b); bars.push(b); }
  // the status screen on a bracket above the nose, tilted back so it faces a viewer looking down from the front
  const holder = new T.Group();
  holder.add(slab(0.3, 0.18, 0.014, 'plastic', { r: 0.012, bevel: 0.004 }));
  const sc = screen(0.276, 0.16, tex);
  sc.position.z = 0.0075;
  holder.add(sc);
  holder.position.set(0, 0.15, 0.075);
  holder.rotation.x = -0.7;
  g.add(holder);
  g.add(at(slab(0.03, 0.08, 0.012, 'plastic', { r: 0.005, bevel: 0.002 }), 0, 0.085, 0.045, -0.3));
  // antenna on the right side
  g.add(at(cyl(0.004, 0.006, 0.09, 'rubber', { seg: 10 }), 0.1, 0.075, -0.06));
  const tip = at(new T.Object3D(), 0.1, 0.12, -0.06);
  g.add(tip);
  g.userData = { ...g.userData, rotors, screen: sc, holder, bars, antenna: tip, body, tone };
  return g;
}

// ---------------------------------------------------------------- a dial knob with detents on a short pedestal
// levels: how many detents; spread: angle between two detents (radians). The detent marks sit on a ring; detent i is at angle
// angleOf(i) about +y (0 = pointing to +z, towards the reader). userData.grip (the turning part, rotate it about y), userData.angleOf,
// userData.marks (one small mesh per detent, can be relit), userData.top (height of the grip's top)
export function dialKnob({ levels = 4, spread = 0.95, tone = '#2c5d86' } = {}) {
  const g = new T.Group();
  g.name = 'knob';
  const angleOf = (i) => (i - (levels - 1) / 2) * spread;
  g.add(lathe([[0, 0], [0.2, 0], [0.205, 0.01], [0.19, 0.05], [0, 0.05]], 'paintDark', { seg: 48 }));          // pedestal
  g.add(at(cyl(0.175, 0.175, 0.012, 'alu', { seg: 48 }), 0, 0.056, 0));          // dial plate
  const marks = [];
  for (let i = 0; i < levels; i++) {
    const a = angleOf(i);
    const m = tag(new T.Mesh(new T.BoxGeometry(0.018, 0.006, 0.05)), 'led', { color: '#ffffff', on: false });
    m.castShadow = false;
    m.position.set(Math.sin(a) * 0.15, 0.064, Math.cos(a) * 0.15);
    m.rotation.y = a;
    g.add(m); marks.push(m);
  }
  const grip = new T.Group();
  grip.add(lathe([[0, 0], [0.11, 0], [0.115, 0.012], [0.105, 0.09], [0.09, 0.11], [0, 0.112]], 'plastic', { seg: 40 }));
  for (let k = 0; k < 18; k++) { const a = k / 18 * TAU; grip.add(at(slab(0.012, 0.075, 0.016, 'plastic', { r: 0.004, bevel: 0.002 }), Math.sin(a) * 0.11, 0.05, Math.cos(a) * 0.11, 0, a)); }
  grip.add(at(cyl(0.07, 0.07, 0.012, 'plastic', { seg: 32, }), 0, 0.116, 0));
  const cap = at(cyl(0.062, 0.062, 0.01, 'paint', { seg: 32 }), 0, 0.124, 0);
  cap.userData.color = tone;
  grip.add(cap);
  const fin = at(slab(0.03, 0.03, 0.15, 'plasticLight', { r: 0.008, bevel: 0.004 }), 0, 0.13, 0.04);          // the pointer ridge
  grip.add(fin);
  grip.add(at(slab(0.012, 0.012, 0.03, 'led', { r: 0.003, bevel: 0.001 }), 0, 0.146, 0.1));
  grip.position.y = 0.062;
  g.add(grip);
  g.userData = { ...g.userData, grip, angleOf, marks, top: 0.062 + 0.14, levels };
  return g;
}

// ---------------------------------------------------------------- a radio mast: a tripod foot, a pole, a flat panel antenna, a box
// userData.tip (an Object3D at the antenna face), userData.lamp (an LED)
export function radioMast({ h = 0.9 } = {}) {
  const g = new T.Group();
  g.name = 'mast';
  for (let i = 0; i < 3; i++) { const a = i / 3 * TAU + 0.5; g.add(pipe([[0, 0.12, 0], [Math.sin(a) * 0.16, 0.005, Math.cos(a) * 0.16]], 0.009, 'metal', { radial: 8 })); }
  g.add(at(cyl(0.016, 0.018, h, 'metal', { seg: 16 }), 0, h / 2, 0));
  const panel = at(slab(0.12, 0.26, 0.04, 'plasticLight', { r: 0.02, bevel: 0.006 }), 0.045, h - 0.1, 0, 0, 0);
  g.add(panel);
  g.add(at(slab(0.14, 0.1, 0.08, 'paintDark', { r: 0.012, bevel: 0.005 }), -0.02, h * 0.45, 0.04));
  const lamp = at(led(0.008, '#35d07f'), 0.03, h * 0.45 + 0.03, 0.082);
  g.add(lamp);
  const tip = at(new T.Object3D(), 0.07, h - 0.1, 0);
  g.add(tip);
  g.userData = { ...g.userData, tip, lamp };
  return g;
}

// ---------------------------------------------------------------- a wall thermometer: a glass tube with a bulb on a scale plate
// userData.fill (the coloured column: scale it in y from 0 to 1), userData.len
export function thermometer({ len = 0.5 } = {}) {
  const g = new T.Group();
  g.name = 'thermo';
  g.add(slab(0.09, len + 0.12, 0.02, 'paper', { r: 0.02, bevel: 0.004 }));
  for (let i = 0; i <= 8; i++) g.add(at(new T.Mesh(new T.BoxGeometry(i % 2 ? 0.02 : 0.032, 0.004, 0.004)), -0.026, -len / 2 + i * len / 8, 0.012));
  g.children.slice(-9).forEach((m) => tag(m, 'paintDark'));
  const tube = at(cyl(0.012, 0.012, len, 'plasticLight', { seg: 16 }), 0.012, 0.01, 0.02); tube.userData.opacity = 0.35; tube.castShadow = false; g.add(tube);          // see-through tube without transmission
  g.add(at(ball(0.022, 'stamp', { w: 16, h: 12 }), 0.012, -len / 2 - 0.02, 0.02));
  const fill = new T.Group();
  const col = at(cyl(0.007, 0.007, len, 'stamp', { seg: 12 }), 0, len / 2, 0);
  fill.add(col);
  fill.position.set(0.012, -len / 2 + 0.01, 0.02);
  g.add(fill);
  g.userData = { ...g.userData, fill, col, len };
  return g;
}

// ---------------------------------------------------------------- the climate chamber: a frame of light posts, glass on five sides
// (back wall solid, with a cooling unit), a door handle and hinges on the front, a small control panel, feet.
// size [w, h, d] outside. userData: panes (glass meshes, front first), inner ({ x0, x1, y0, y1, z0, z1 } the inside box in local
// coordinates), panel (the control screen mesh), fan (the fan rotor group, spin about z)
export function climateChamber({ size = [1.3, 1.2, 0.95], panelTex = null } = {}) {
  const [W, H, D] = size, p = 0.08;
  const g = new T.Group();
  g.name = 'chamber';
  const y0 = 0.1;          // the floor of the box stands on feet
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    g.add(at(slab(0.08, 0.1, 0.08, 'rubber', { r: 0.02, bevel: 0.006 }), sx * (W / 2 - 0.08), 0.05, sz * (D / 2 - 0.08)));
    g.add(at(slab(p, H, p, 'paintLight', { r: 0.02, bevel: 0.008 }), sx * (W / 2 - p / 2), y0 + H / 2, sz * (D / 2 - p / 2)));
  }
  // floor slab and top frame
  g.add(at(slab(W, 0.08, D, 'paintLight', { r: 0.03, bevel: 0.01 }), 0, y0 + 0.04, 0));
  for (const sz of [-1, 1]) g.add(at(slab(W, p, p, 'paintLight', { r: 0.02, bevel: 0.008 }), 0, y0 + H - p / 2, sz * (D / 2 - p / 2)));
  for (const sx of [-1, 1]) g.add(at(slab(p, p, D, 'paintLight', { r: 0.02, bevel: 0.008 }), sx * (W / 2 - p / 2), y0 + H - p / 2, 0));
  // back wall with a cooling unit: a grille and a fan inside a shroud
  g.add(at(slab(W - 0.06, H - 0.06, 0.05, 'paint', { r: 0.02, bevel: 0.006 }), 0, y0 + H / 2, -D / 2 + 0.04));
  const unit = new T.Group();
  unit.add(slab(0.5, 0.42, 0.06, 'paintDark', { r: 0.03, bevel: 0.008 }));
  for (let i = 0; i < 9; i++) unit.add(at(slab(0.46, 0.012, 0.012, 'alu', { r: 0.004, bevel: 0.002 }), 0, -0.18 + i * 0.045, 0.035));
  unit.add(at(torus(0.12, 0.012, 'alu', { seg: 40, tube: 8 }), 0.0, 0.0, 0.045));
  const fan = new T.Group();
  for (let k = 0; k < 5; k++) { const b = at(slab(0.03, 0.1, 0.006, 'metal', { r: 0.01, bevel: 0.002 }), 0, 0.055, 0, 0, 0.3, 0); const holder = new T.Group(); holder.add(b); holder.rotation.z = k / 5 * TAU; fan.add(holder); }
  fan.add(cyl(0.025, 0.025, 0.02, 'metal', { seg: 16 }));
  fan.children[fan.children.length - 1].rotation.x = Math.PI / 2;
  fan.position.z = 0.05;
  unit.add(fan);
  unit.position.set(0, y0 + H * 0.62, -D / 2 + 0.1);
  g.add(unit);
  // glass: front (door), left, right, top
  const panes = [];
  const pane = (w, h, x, y, z, ry = 0, rx = 0) => {
    const m = tag(new T.Mesh(new T.BoxGeometry(w, h, 0.012)), 'plasticLight', { color: '#d8eef9', opacity: 0.16 });          // see-through, without transmission
    m.castShadow = false; m.position.set(x, y, z); m.rotation.set(rx, ry, 0); g.add(m); panes.push(m); return m;
  };
  pane(W - 2 * p, H - 2 * p, 0, y0 + H / 2, D / 2 - p / 2);
  pane(D - 2 * p, H - 2 * p, -W / 2 + p / 2, y0 + H / 2, 0, Math.PI / 2);
  pane(D - 2 * p, H - 2 * p, W / 2 - p / 2, y0 + H / 2, 0, Math.PI / 2);
  pane(W - 2 * p, D - 2 * p, 0, y0 + H - p / 2, 0, 0, Math.PI / 2);
  // the door: a frame on the front glass, two hinges on the left, a long handle on the right
  for (const sy of [-1, 1]) g.add(at(slab(W - 2 * p, 0.03, 0.03, 'alu', { r: 0.008, bevel: 0.003 }), 0, y0 + H / 2 + sy * (H / 2 - p - 0.015), D / 2 - p / 2 + 0.02));
  for (const sy of [-1, 1]) g.add(at(cyl(0.018, 0.018, 0.09, 'metal', { seg: 16 }), -W / 2 + p + 0.01, y0 + H / 2 + sy * 0.33, D / 2 + 0.005));
  g.add(at(pipe([[W / 2 - p - 0.06, y0 + H / 2 - 0.18, D / 2 - 0.01], [W / 2 - p - 0.06, y0 + H / 2 - 0.18, D / 2 + 0.05], [W / 2 - p - 0.06, y0 + H / 2 + 0.18, D / 2 + 0.05], [W / 2 - p - 0.06, y0 + H / 2 + 0.18, D / 2 - 0.01]], 0.014, 'metal', { bend: 0.04 }), 0, 0, 0));
  // control panel on the right post's front face
  const cp = new T.Group();
  cp.add(slab(0.2, 0.26, 0.04, 'paintDark', { r: 0.02, bevel: 0.006 }));
  let panel = null;
  if (panelTex) { panel = screen(0.16, 0.1, panelTex); panel.position.set(0, 0.05, 0.021); cp.add(panel); }
  for (let i = 0; i < 3; i++) cp.add(at(cyl(0.016, 0.016, 0.012, 'plasticLight', { seg: 16 }), -0.05 + i * 0.05, -0.07, 0.024, Math.PI / 2));
  cp.position.set(W / 2 + 0.11, y0 + H * 0.62, D / 2 - 0.16);
  cp.rotation.y = Math.PI / 2 - 0.25;
  g.add(cp);
  // the inside, in local coordinates
  const inner = { x0: -W / 2 + p, x1: W / 2 - p, y0: y0 + 0.08, y1: y0 + H - p, z0: -D / 2 + 0.08, z1: D / 2 - p };
  g.userData = { ...g.userData, panes, inner, panel, fan, size };
  return g;
}

// a cable from a to b drooping a little (a radio lead from the mast to a port in the chamber wall)
export function droopCable(a, b, { r = 0.01, sag = 0.12, slot = 'cable' } = {}) {
  const mid = [(a[0] + b[0]) / 2, Math.min(a[1], b[1]) - sag, (a[2] + b[2]) / 2];
  return pipe([a, mid, b], r, slot, { smooth: true, radial: 10 });
}

export { group, at };
