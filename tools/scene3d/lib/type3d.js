// Real 3D type: extruded, bevelled letters with a material, animated letter by letter. For reels that only have the voice.
// object {type: "word3d", params: {text ("LINE|LINE"), size, depth, bevel, color, accent (sides), finish, sideFinish,
//          anim: cascade | spin | type | slam | drag | none, stagger, dur, wave, width, leading, tracking, font3d}}
// font3d: "inter" (default, 900), "inter-800", or a .ttf / .otf / .woff file inside the project.
import * as T from 'three';
import {TTFLoader} from 'three/addons/loaders/TTFLoader.js';
import {Font} from 'three/addons/loaders/FontLoader.js';
import {TextGeometry} from 'three/addons/geometries/TextGeometry.js';
import {ease, group, mat, prog} from '/lib/util.js';

const BUILTIN = {inter: '/fontsource/inter/files/inter-latin-900-normal.woff', 'inter-800': '/fontsource/inter/files/inter-latin-800-normal.woff'};
const loading = new Map(), ready = new Map(), shapes = new Map();
const url = name => BUILTIN[name] || '/project/' + String(name).split('/').map(encodeURIComponent).join('/');

export function loadFont(name = 'inter') {
  if (!loading.has(name)) loading.set(name, new Promise((ok, no) => new TTFLoader().load(url(name), json => { const f = new Font(json); ready.set(name, f); ok(f); }, undefined, () => no(new Error('No se pudo leer la fuente 3D ' + name)))));
  return loading.get(name);
}
export const fontsOf = spec => [...new Set((spec.objects || []).filter(o => o.type === 'word3d').map(o => o.params?.font3d || 'inter'))];

function glyph(font, name, ch, size, depth, bevel) {
  const key = [name, ch, size, depth, bevel].join('|');
  if (!shapes.has(key)) {
    const g = new TextGeometry(ch, {font, size, depth, curveSegments: 6, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel * .8, bevelSegments: 3});
    g.translate(0, 0, -depth / 2); shapes.set(key, g);
  }
  return shapes.get(key);
}

export function word3d(p) {
  const name = p.font3d || 'inter', font = ready.get(name); if (!font) throw new Error('Fuente 3D sin cargar: ' + name);
  const size = p.fontSize ?? 1.5, depth = p.depth ?? size * .38, bevel = p.bevel ?? size * .035, res = font.data.resolution, k = size / res;
  const face = mat(p.color, p.finish), side = mat(p.accent ?? p.color, p.sideFinish ?? p.finish), letters = [];
  const rows = String(p.text ?? '').split('|'), inner = group();
  rows.forEach((line, r) => {
    let x = 0; const row = [];
    for (const ch of line) {
      const gl = font.data.glyphs[ch] || font.data.glyphs[ch.normalize('NFD')[0]] || font.data.glyphs['?'];
      if (ch.trim() && gl) { const m = new T.Mesh(glyph(font, name, font.data.glyphs[ch] ? ch : ch.normalize('NFD')[0], size, depth, bevel), [face, side]); m.position.x = x; row.push(m); }
      x += (gl?.ha ?? res * .3) * k + (p.tracking ?? -.02) * size;
    }
    const y = ((rows.length - 1) / 2 - r) * size * (p.leading ?? 1.08) - size * .36;
    for (const m of row) { m.position.x -= x / 2; m.position.y = y; m.castShadow = m.receiveShadow = true; inner.add(m); letters.push({m, base: m.position.clone(), i: letters.length}); }
  });
  const box = new T.Box3().setFromObject(inner), w = box.max.x - box.min.x, fit = Math.min(1, (p.width ?? 8.4) / Math.max(w, .001));
  inner.scale.setScalar(fit);
  const anim = p.anim ?? 'cascade', st = p.stagger ?? .045, dur = p.dur ?? (anim === 'drag' ? 1.4 : .5), at0 = p.at0 ?? 0, n = letters.length;
  return {
    object: inner, centered: false,
    tick(t) {
      const u0 = t - at0;
      for (const {m, base, i} of letters) {
        const u = prog(u0, i * st, dur), s = m.scale, r = m.rotation; m.position.copy(base); s.setScalar(1); r.set(0, 0, 0); m.visible = anim === 'none' || u > 0;
        if (anim === 'cascade') { const q = ease.back(u); m.position.y += (1 - q) * size * 2.2; r.x = (1 - ease.out(u)) * -1.6; }
        else if (anim === 'spin') { r.y = (1 - ease.out(u)) * Math.PI * 1.5; s.setScalar(Math.max(.001, ease.out(u))); }
        else if (anim === 'type') s.setScalar(Math.max(.001, ease.back(u)));
        else if (anim === 'slam') { const q = ease.in(Math.min(1, u * 1.4)); m.position.z += (1 - q) * 16; s.setScalar(1 + (1 - q) * .6); r.z = (1 - q) * (i % 2 ? .3 : -.3); }
        else if (anim === 'drag') { const q = ease.out(u); m.position.x += (1 - q) * -(n - i) * size * .9; s.x = 1 + (1 - q) * .8; } // letters arrive late, stretched: slowness
        if (p.wave && u >= 1) m.position.y += Math.sin(t * 3.2 + i * .55) * size * .06 * p.wave;
      }
    },
  };
}
