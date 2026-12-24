import * as T from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

// --- time helpers: everything is a pure function of t, so any frame can be drawn on its own
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const prog = (t, start, dur) => dur > 0 ? clamp((t - start) / dur) : +(t >= start);
export const ease = {
  linear: x => x, in: x => x * x * x, out: x => 1 - (1 - x) ** 3,
  inOut: x => x < .5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2,
  back: x => 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2,
};
/** Value of a keyframe list [{at, ease, curve, value}] at t; `mix(a, b, k)` blends two values. `ease` = seconds, `curve` = out | linear | in | inOut | back. */
export function keyed(keys, t, mix, dflt) {
  if (!keys.length) return dflt;
  let i = 0; while (i + 1 < keys.length && t >= keys[i + 1].at) i++;
  if (!i) return keys[0].value;
  const u = prog(t, keys[i].at, keys[i].ease ?? .35), k = (ease[keys[i].curve] || ease.out)(u);
  return u >= 1 ? keys[i].value : mix(keys[i - 1].value, keys[i].value, k);
}
export const lerp = (a, b, k) => a + (b - a) * k;
export const lerp3 = (a, b, k) => a.map((v, i) => lerp(v, b[i], k));
/** Deterministic pseudo-random 0..1 from integers (no Math.random: frames must repeat exactly). */
export const rnd = (...n) => { let h = 2166136261; for (const v of n) h = Math.imul(h ^ (v + 1013), 16777619) ^ (h >>> 13); return ((h >>> 0) % 100003) / 100003; };

// --- materials and basic solids
export const FINISHES = {
  matte: {roughness: .6}, paper: {roughness: 1}, gloss: {roughness: .18}, rubber: {roughness: .85},
  metal: {roughness: .28, metalness: .9}, satin: {roughness: .45, metalness: .35},
  glass: {roughness: .08, metalness: .1, transparent: true, opacity: .38},
};
// Physical finishes: real refraction (crystal, frosted), thin-film colour (iridescent), mirror metal (chrome) and lacquer.
export const PHYSICAL = {
  crystal: {roughness: .04, metalness: 0, transmission: 1, thickness: .9, ior: 1.46, clearcoat: 1, clearcoatRoughness: .03, attenuationDistance: 6},
  frosted: {roughness: .42, metalness: 0, transmission: 1, thickness: 1.4, ior: 1.38},
  iridescent: {roughness: .18, metalness: .2, iridescence: 1, iridescenceIOR: 1.35, iridescenceThicknessRange: [180, 620], clearcoat: 1, clearcoatRoughness: .08},
  chrome: {roughness: .06, metalness: 1, envMapIntensity: 1.6},
  lacquer: {roughness: .32, metalness: 0, clearcoat: 1, clearcoatRoughness: .04, sheen: .4},
};
export function mat(color, finish = 'matte', extra = {}) {
  if (PHYSICAL[finish]) { const m = new T.MeshPhysicalMaterial({color, ...PHYSICAL[finish], ...extra}); if (m.attenuationDistance < Infinity) m.attenuationColor = new T.Color(color); return m; }
  return new T.MeshStandardMaterial({color, ...(FINISHES[finish] || FINISHES.matte), ...extra});
}
export const at = (m, x = 0, y = 0, z = 0) => (m.position.set(x, y, z), m);
export const group = (...c) => { const g = new T.Group(); c.flat(9).filter(Boolean).forEach(m => g.add(m)); return g; };
export const mesh = (g, m) => new T.Mesh(g, m);
export const box = (w, h, d, m, r = .16) => mesh(new RoundedBoxGeometry(w, h, d, 4, Math.max(.001, Math.min(r, w / 2.1, h / 2.1, d / 2.1))), m);
export const ball = (r, m) => mesh(new T.SphereGeometry(r, 32, 22), m);
export const cyl = (r1, r2, h, m, seg = 48) => mesh(new T.CylinderGeometry(r1, r2, h, seg), m);
export const extrude = (shape, depth, m, bevel = .05) => mesh(new T.ExtrudeGeometry(shape, {depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 3}), m);
export const poly = pts => { const s = new T.Shape(); pts.forEach((p, i) => i ? s.lineTo(...p) : s.moveTo(...p)); s.closePath(); return s; };

/** Flat text on a transparent plane of w x h units. All lines share one size so the block reads as one. */
export function label(text, w, h, {size, color = '#111111', font = 'Inter, "Space Grotesk", Arial, sans-serif', weight = 800, align = 'center', tracking = -.03, leading = .98, stroke, strokeWidth = .16} = {}) {
  const lines = Array.isArray(text) ? text.map(String) : String(text ?? '').split('|');
  const c = document.createElement('canvas'), px = 100; c.width = Math.max(2, Math.round(w * px)); c.height = Math.max(2, Math.round(h * px));
  const x = c.getContext('2d'), fit = c.height / lines.length / leading * .92;
  let s = Math.min(size ? size * px : fit, fit);
  const set = () => { x.font = `${weight} ${s}px ${font}`; x.letterSpacing = `${s * tracking}px`; };
  set(); const widest = Math.max(1, ...lines.map(l => x.measureText(l).width)); if (widest > c.width * .97) { s *= c.width * .97 / widest; set(); }
  x.fillStyle = color; x.textBaseline = 'middle'; x.textAlign = align;
  const ax = align === 'left' ? c.width * .015 : align === 'right' ? c.width * .985 : c.width / 2;
  if (stroke) { x.strokeStyle = stroke; x.lineJoin = 'round'; x.lineWidth = s * strokeWidth; lines.forEach((l, i) => x.strokeText(l, ax, c.height / 2 + (i - (lines.length - 1) / 2) * s * leading + s * .04)); }
  lines.forEach((l, i) => x.fillText(l, ax, c.height / 2 + (i - (lines.length - 1) / 2) * s * leading + s * .04));
  const tex = new T.CanvasTexture(c); tex.colorSpace = T.SRGBColorSpace; tex.anisotropy = 8;
  const m = mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({map: tex, transparent: true, toneMapped: false, depthWrite: false}));
  m.userData.flat = true; m.renderOrder = 10; return m;
}
/** Readable ink for a background colour. */
export const inkOn = c => { const k = new T.Color(c), l = .2126 * k.r + .7152 * k.g + .0722 * k.b; return l > .22 ? '#15131F' : '#FFFBF0'; };
