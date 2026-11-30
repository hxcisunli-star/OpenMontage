// Server-room props (fig3d/props) for a cutaway "transparent machine room": a check-in terminal, a multi-lane entrance gate with a
// barrier bar, a worker slot (a small console with a status lamp), a database tank, a bundle of see-through pipes from a manifold to
// the tank, a cache cabinet, a breaker lever, a tray for finished work and a bin for failed work. First made for the software-testing
// demo 《看不见的雪崩》 (projects/avalanche-livebook-cn); course-neutral, generic shapes, no maker's name or logo. Every mesh carries a
// material slot (looks.js turns slots into materials). No words on any surface here: labels come from the page.
import * as T from 'three';
import { slab, cyl, lathe, torus, ball, pipe, screen, led, canvasTex, at, tag, TAU } from './kit.js';

// ---------------------------------------------------------------- a check-in terminal: a pedestal with a tilted touch screen
export function checkinTerminal({ h = 0.55 } = {}) {
  const g = new T.Group(); g.name = 'terminal';
  g.add(lathe([[0, 0], [0.09, 0], [0.095, 0.01], [0.07, 0.025], [0, 0.025]], 'paintDark', { seg: 28 }));
  g.add(at(slab(0.06, h - 0.12, 0.05, 'paintLight', { r: 0.02, bevel: 0.006 }), 0, (h - 0.12) / 2 + 0.02, 0));
  const head = new T.Group();
  head.add(slab(0.16, 0.12, 0.03, 'plastic', { r: 0.015, bevel: 0.005 }));
  const tex = canvasTex(128, 96, (gx, w, hh) => { gx.fillStyle = '#123247'; gx.fillRect(0, 0, w, hh); gx.fillStyle = '#4fb3f0'; gx.fillRect(w * 0.1, hh * 0.15, w * 0.8, hh * 0.18); gx.fillStyle = '#2f9e64'; gx.beginPath(); gx.arc(w * 0.5, hh * 0.65, hh * 0.18, 0, TAU); gx.fill(); gx.strokeStyle = '#fff'; gx.lineWidth = 6; gx.beginPath(); gx.moveTo(w * 0.43, hh * 0.65); gx.lineTo(w * 0.49, hh * 0.73); gx.lineTo(w * 0.59, hh * 0.57); gx.stroke(); });
  const sc = screen(0.14, 0.1, tex); sc.position.z = 0.016; head.add(sc);
  head.position.set(0, h - 0.03, 0.01); head.rotation.x = -0.6;
  g.add(head);
  return g;
}

// ---------------------------------------------------------------- the entrance gate: `lanes` lanes between posts, a rotating arm per lane,
// a lamp per lane, and a barrier bar across the front that can be lowered (userData.barrier: rotate about z from up to down)
export function laneGate({ lanes = 4, laneW = 0.22, depth = 0.4, h = 0.42 } = {}) {
  const g = new T.Group(); g.name = 'gate';
  const W = lanes * laneW;
  for (let i = 0; i <= lanes; i++) {
    const z = -W / 2 + i * laneW;
    g.add(at(slab(depth, h, 0.06, 'paintLight', { r: 0.025, bevel: 0.008 }), 0, h / 2, z));
    g.add(at(slab(depth + 0.02, 0.025, 0.08, 'plasticLight', { r: 0.01, bevel: 0.004 }), 0, h + 0.012, z));
  }
  const arms = [], lamps = [];
  for (let i = 0; i < lanes; i++) {
    const z = -W / 2 + (i + 0.5) * laneW;
    const arm = new T.Group();
    arm.add(at(cyl(0.018, 0.018, 0.05, 'metal', { seg: 14 }), 0, 0, 0, 0, 0, Math.PI / 2));
    for (let k = 0; k < 3; k++) { const a = k / 3 * TAU; arm.add(at(cyl(0.008, 0.008, laneW * 0.42, 'metal', { seg: 8 }), 0, Math.sin(a) * laneW * 0.21, Math.cos(a) * laneW * 0.21, a, 0, 0)); }
    arm.position.set(0.04, h * 0.62, z - laneW * 0.32 + 0.03);
    g.add(arm); arms.push(arm);
    const lamp = at(led(0.014, '#35d07f'), depth / 2 - 0.02, h + 0.04, z);
    g.add(lamp); lamps.push(lamp);
  }
  // the barrier: a striped bar on a pivot post at the front-left, swinging down across the lanes when the limiter is on
  const pivot = new T.Group();
  pivot.add(at(cyl(0.025, 0.03, h + 0.1, 'paintDark', { seg: 16 }), 0, (h + 0.1) / 2, 0));
  const bar = new T.Group();
  const stripes = 8;
  for (let k = 0; k < stripes; k++) bar.add(at(slab(0.03, W / stripes, 0.03, k % 2 ? 'stamp' : 'plasticLight', { r: 0.005, bevel: 0.002 }), 0, 0, W / stripes * (k + 0.5)));
  bar.position.y = h + 0.06;
  pivot.add(bar);
  pivot.position.set(-depth / 2 - 0.08, 0, -W / 2 - 0.02);
  g.add(pivot);
  g.userData = { ...g.userData, arms, lamps, barrier: bar, W, h, depth, laneW, lanes };
  return g;
}

// ---------------------------------------------------------------- a worker slot: a small floor pad, a console with a screen and a status lamp.
// userData.lamp (recolour: idle grey, busy green, waiting red), userData.screen, userData.hold (an Object3D where the packet in work sits)
export function workerSlot({ w = 0.2, d = 0.16 } = {}) {
  const g = new T.Group(); g.name = 'slot';
  g.add(at(slab(w, 0.02, d, 'paintDark', { r: 0.02, bevel: 0.005 }), 0, 0.01, 0));
  g.add(at(slab(w * 0.7, 0.09, d * 0.35, 'paintLight', { r: 0.015, bevel: 0.005 }), 0, 0.065, -d * 0.22));
  const tex = canvasTex(64, 40, (gx, ww, hh) => { gx.fillStyle = '#1b3243'; gx.fillRect(0, 0, ww, hh); gx.fillStyle = '#5fa8e8'; for (let i = 0; i < 3; i++) gx.fillRect(ww * 0.1, hh * (0.2 + i * 0.25), ww * (0.4 + i * 0.15), hh * 0.12); });
  const sc = screen(w * 0.55, 0.05, tex); sc.position.set(0, 0.085, -d * 0.22 + d * 0.18); sc.rotation.x = -0.5; g.add(sc);
  const lamp = tag(new T.Mesh(new T.CylinderGeometry(0.018, 0.018, 0.03, 16)), 'led', { color: '#7d8791', on: true });
  lamp.castShadow = false; lamp.position.set(w * 0.38, 0.13, -d * 0.22); g.add(lamp);
  const hold = at(new T.Object3D(), 0, 0.045, d * 0.18); g.add(hold);
  g.userData = { ...g.userData, lamp, screen: sc, hold };
  return g;
}

// ---------------------------------------------------------------- the database: a tank with rings and a lid
export function dbTank({ r = 0.26, h = 0.62 } = {}) {
  const g = new T.Group(); g.name = 'db';
  g.add(lathe([[0, 0], [r * 1.08, 0], [r * 1.1, 0.03], [r, 0.05], [r, h - 0.05], [r * 0.92, h], [0, h + 0.02]], 'paint', { seg: 48 }));
  for (let k = 1; k <= 3; k++) g.add(at(torus(r + 0.005, 0.012, 'alu', { seg: 48, tube: 8 }), 0, h * k / 4, 0, Math.PI / 2));
  const lamp = at(led(0.02, '#35d07f'), r * 0.7, h + 0.02, r * 0.5); g.add(lamp);
  g.userData = { ...g.userData, lamp, r, h };
  return g;
}

// ---------------------------------------------------------------- see-through pipes from a manifold (at the slots) to the tank. Each pipe is a
// curve; userData.curves (for moving packets along), userData.tubes (the glass meshes: recolour for "full / red"), userData.valve (the
// breaker lever group: rotate about z to flip it down)
export function pipeBundle({ n = 8, from = [0, 0.15, 0], to = [1.2, 0.35, 0], spread = 0.6, r = 0.03 } = {}) {
  const g = new T.Group(); g.name = 'pipes';
  const curves = [], tubes = [];
  for (let i = 0; i < n; i++) {
    const z = (i - (n - 1) / 2) * spread / Math.max(1, n - 1);
    const a = [from[0], from[1], from[2] + z], b = [to[0] - 0.12, to[1] + (i - (n - 1) / 2) * 0.03, to[2] + z * 0.35];
    const mid1 = [a[0] + (b[0] - a[0]) * 0.35, a[1] + 0.08, a[2]], mid2 = [a[0] + (b[0] - a[0]) * 0.7, b[1] + 0.05, b[2]];
    const tube = pipe([a, mid1, mid2, b], r, 'plasticLight', { smooth: true, radial: 14 });
    tube.userData.opacity = 0.28; tube.userData.color = '#cfe8f7'; tube.castShadow = false;
    g.add(tube); tubes.push(tube); curves.push(tube.userData.curve);
    g.add(at(torus(r * 1.2, 0.006, 'alu', { seg: 24, tube: 6 }), a[0], a[1], a[2], 0, Math.PI / 2, 0));
  }
  // the manifold block and the breaker lever on it
  const man = at(slab(0.1, 0.12, spread + 0.12, 'paintDark', { r: 0.02, bevel: 0.006 }), from[0] - 0.05, from[1], from[2]);
  g.add(man);
  const valve = new T.Group();
  valve.add(at(cyl(0.012, 0.012, 0.16, 'metal', { seg: 10 }), 0, 0.08, 0));
  valve.add(at(ball(0.026, 'stamp', { w: 16, h: 12 }), 0, 0.16, 0));
  valve.position.set(from[0] - 0.05, from[1] + 0.06, from[2] + spread / 2 + 0.03);
  g.add(valve);
  g.userData = { ...g.userData, curves, tubes, valve };
  return g;
}

// ---------------------------------------------------------------- a cache cabinet: shelves with small cards; userData.lamp
export function cacheCabinet({ w = 0.3, h = 0.36, d = 0.2 } = {}) {
  const g = new T.Group(); g.name = 'cache';
  g.add(at(slab(w, h, d, 'paintLight', { r: 0.02, bevel: 0.006 }), 0, h / 2, 0));
  for (let k = 0; k < 3; k++) {
    g.add(at(slab(w - 0.04, 0.012, d - 0.03, 'paintDark', { r: 0.004, bevel: 0.002 }), 0, 0.06 + k * 0.1, 0.012));
    for (let j = 0; j < 5; j++) g.add(at(slab(0.03, 0.05, 0.004, j % 2 ? 'good' : 'plasticLight', { r: 0.004, bevel: 0.001 }), -w / 2 + 0.05 + j * 0.05, 0.095 + k * 0.1, d / 2 - 0.02, -0.15));
  }
  const lamp = at(led(0.014, '#35d07f'), w / 2 - 0.03, h + 0.01, d / 2 - 0.03); g.add(lamp);
  g.userData = { ...g.userData, lamp };
  return g;
}

// ---------------------------------------------------------------- a tray for finished work and a bin for failed work
export function tray({ w = 0.36, d = 0.24, tone = 'good' } = {}) {
  const g = new T.Group(); g.name = 'tray';
  g.add(at(slab(w, 0.02, d, tone, { r: 0.02, bevel: 0.004 }), 0, 0.01, 0));
  for (const s of [-1, 1]) { g.add(at(slab(w, 0.05, 0.015, tone, { r: 0.005, bevel: 0.002 }), 0, 0.035, s * d / 2)); g.add(at(slab(0.015, 0.05, d, tone, { r: 0.005, bevel: 0.002 }), s * w / 2, 0.035, 0)); }
  return g;
}

// ---------------------------------------------------------------- a check-in "ticket": the glowing packet (a small rounded card with a tick)
export function ticketGeometry() {
  const g = new T.BoxGeometry(0.05, 0.034, 0.008);
  return g;
}
