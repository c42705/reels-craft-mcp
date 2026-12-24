// Object library. builder(p, api) -> Group (or {object, set:{track: fn(v, t)}, tick(t)}).
// Sizes are in scene units (1 unit = 100 px at the presenter's plane). p.color / p.accent / p.ink / p.finish / p.text are common.
import * as T from 'three';
import {at, ball, box, cyl, ease, extrude, group, inkOn, label, mat, mesh, poly, prog, rnd} from '/lib/util.js';

const D = {color: '#4F6BED', accent: '#B2DD4C', ink: '#15131F', paper: '#FFFBF0', finish: 'matte'};
const M = (p, c = p.color, o) => mat(c, p.finish, o);
const size = (p, w, h, d) => { const s = p.size; return Array.isArray(s) ? [s[0] ?? w, s[1] ?? h, s[2] ?? d] : s ? [w * s, h * s, d * s] : [w, h, d]; };
// A text may change over time: [{at, text}, ...]. The stage shows each one until the next.
const text = (p, t, w, h, over, o = {}) => t === undefined || t === null || t === '' ? null
  : Array.isArray(t) && t[0]?.at !== undefined ? group(t.map((k, i) => { const m = text(p, k.text || ' ', w, h, over, o); m.userData.from = k.at; m.userData.until = t[i + 1]?.at ?? 1e9; return m; }))
  : label(t, w, h, {color: p.textColor || inkOn(over), font: p.font, weight: p.weight, size: p.textSize, ...o});
const lines = (n, w, y0, step, z, m) => Array.from({length: n}, (_, i) => { const k = [1, .72, .86, .6][i % 4]; return at(box(w * k, .2, .07, m, .04), -w * (1 - k) / 2, y0 - i * step, z); });

export const objects = {
  /** Plain solid, optional text on its front face; stripe = colour of a small bar, for pieces that only suggest content. */
  block(p) { const [w, h, d] = size(p, 1.8, 1.8, 1.8); return group(box(w, h, d, M(p), p.round ?? .22), p.stripe ? at(box(w * .5, .16, .1, M(p, p.stripe), .04), -w * .11, h * .13, d / 2 + .02) : null, ...(p.faces ? [[0, 0, 0, 0, d], [0, Math.PI / 2, 1, 0, w], [0, Math.PI, 0, 0, -d], [0, -Math.PI / 2, -1, 0, w], [-Math.PI / 2, 0, 0, 1, h], [Math.PI / 2, 0, 0, -1, h]].map(([rx, ry, sx, sy, k]) => { const m = text(p, p.text, w * .94, h * .9, p.color); m.rotation.set(rx, ry, 0); const o = k / 2 + Math.sign(k) * .015; return at(m, sx * o, sy * o, sx || sy ? 0 : o); }) : [at2(text(p, p.text, w * .94, h * .9, p.color), 0, 0, d / 2 + .015)])); },
  sphere(p) { const [w] = size(p, 1.6); return group(ball(w / 2, M(p))); },
  cylinder(p) { const [w, h] = size(p, 1.6, 2); return group(cyl(w / 2, w / 2, h, M(p))); },
  /** Stack of discs (data, savings, layers); track `value` 0..1 fills it up. */
  discs(p) { const n = p.count ?? 3, [w, h] = size(p, 2.3, .85), g = group(); const ds = Array.from({length: n}, (_, i) => { const k = group(at(cyl(w / 2, w / 2, h * .86, M(p)), 0, h / 2, 0), at(cyl(w / 2 + .02, w / 2 + .02, h * .12, M(p, p.accent)), 0, h * .33, 0)); k.position.y = (i - n / 2) * h; g.add(k); return k; });
    return {object: g, set: {value: v => ds.forEach((k, i) => { const q = Math.min(1, Math.max(0, v * n - i)); k.visible = q > 0; k.scale.y = Math.max(.001, q); })}}; },
  /** Browser / app window. text = title, rows = placeholder lines, button = call to action, frames = folder with an image sequence,
   *  dots = how many, bar = height of the title bar, close = adds a close button that track `value` lights up. */
  window(p, api) { const [w, h, d] = size(p, 6.6, 4.2, .28), bar = p.bar ?? Math.min(.8, h * .22), g = group(box(w, h, d, M(p, p.paper), .14), at(box(w, bar, d + .05, M(p), .14), 0, h / 2 - bar / 2, 0),
      Array.from({length: p.dots ?? 3}, (_, i) => at(ball(.11, M(p, inkOn(p.color))), -w / 2 + .38 + i * .34, h / 2 - bar / 2, d / 2 + .04)), at2(text(p, p.text, w * .55, bar * .78, p.color, {weight: 700}), .1, h / 2 - bar / 2, d / 2 + .04));
    const inner = h - bar; let tick, set;
    if (p.close) { const k = box(.56, .56, .24, M(p, p.ink), .1), off = new T.Color(p.ink), on = new T.Color(p.accent); g.add(at(k, w / 2 - .45, h / 2 - bar / 2, .16), at(label('×', .56, .56, {color: p.paper, weight: 900}), w / 2 - .45, h / 2 - bar / 2 + .02, .3)); set = {value: v => k.material.color.copy(off).lerp(on, v)}; }
    if (p.frames) { const s = api.sequence(p.frames, p.fps ?? 30, p.at0 ?? 0), q = mesh(new T.PlaneGeometry(w - .4, inner - .4), new T.MeshBasicMaterial({map: s.texture, toneMapped: false})); q.userData.flat = true; g.add(at(q, 0, -bar / 2, d / 2 + .02)); tick = s.tick; }
    else { const b = p.button ? inner * .3 : 0; g.add(...lines(p.rows ?? 3, w * .84, h / 2 - bar - .55, Math.min(.55, (inner - b - .6) / Math.max(1, p.rows ?? 3)), d / 2 + .02, M(p, '#D9D2C3')));
      const by = -h / 2 + (p.rows === 0 ? inner * .4 : b * .85); if (b) g.add(at(box(w * .68, b, .24, M(p, p.accent), .25), 0, by, d / 2 + .06), at(text(p, p.button, w * .64, b * .7, p.accent, {weight: 700, size: undefined, color: inkOn(p.accent)}), 0, by, d / 2 + .2)); }
    return {object: g, tick, set}; },
  /** Flat card / sheet: text, or placeholder rows; icon "play" | "check" | "cross"; heading = colour of a title bar, band = colour of a strip across the top. */
  card(p) { const [w, h, d] = size(p, 2.8, 1.8, .24), on = p.color; return group(box(w, h, d, M(p), p.round ?? .18), p.heading ? at(box(w * .56, h * .1, .1, M(p, p.heading), .05), -w * .12, h * .33, d / 2 + .02) : null, p.band ? at(box(w, h * .24, d + .02, M(p, p.band), .05), 0, h * .39, .01) : null, p.icon ? at(icon(p.icon, Math.min(w, h) * .5, mat(p.accent, p.finish)), 0, p.text ? h * .16 : 0, d / 2 + .05) : null,
      p.text ? at(text(p, p.text, w * .9, p.icon ? h * .3 : p.band ? h * .62 : h * .8, on), 0, p.icon ? -h * .3 : p.band ? -h * .1 : 0, d / 2 + .02) : null, p.rows ? lines(p.rows, w * .78, h / 2 - h * (p.heading ? .38 : .22), h * (p.heading ? .48 : .62) / p.rows, d / 2 + .02, M(p, p.accent)) : null); },
  /** Label with a hole, e.g. hanging attributes; shape "round" = pill. */
  tag(p) { const [w, h, d] = size(p, 3, 1.1, .28); if (p.shape === 'round') return group(box(w, h, d, M(p), .25), at(ball(h * .12, M(p, p.ink)), -w / 2 + h * .27, 0, d / 2 - .02), at(text(p, p.text, w - h * .5, h * .87, p.color), h * .14, 0, d / 2 + .03)); const s = poly([[-w / 2, 0], [-w / 2 + h * .5, h / 2], [w / 2, h / 2], [w / 2, -h / 2], [-w / 2 + h * .5, -h / 2]]), o = new T.Path(); o.absarc(-w / 2 + h * .48, 0, h * .12, 0, 7, true); s.holes.push(o); const e = extrude(s, d - .1, M(p)); e.position.z = -d / 2; return group(e, at(text(p, p.text, w - h * 1.1, h * .66, p.color), h * .32, 0, d / 2 + .02)); },
  /** Cardboard / shipping box with tape. */
  box(p) { const [w, h, d] = size(p, 3, 2.2, 1.8); return group(box(w, h, d, M(p), .07), box(w * .17, h + .02, d + .02, M(p, p.accent), .03), at2(text(p, p.text, w * .9, h * .42, p.color), 0, -.05, d / 2 + .03)); },
  /** Cog; `spin` = radians per second, or track `value` = turns, to start and stop it. */
  gear(p) { const [w, , d] = size(p, 2.2, 2.2, .45), R = w / 2, N = p.teeth ?? 10, s = poly(Array.from({length: N * 4}, (_, i) => { const a = i / (N * 4) * 2 * Math.PI, q = i % 4 < 2 ? R : R * .78; return [Math.cos(a) * q, Math.sin(a) * q]; })), o = new T.Path(); o.absarc(0, 0, R * .34, 0, 7, true); s.holes.push(o); const e = extrude(s, d, M(p)); e.position.z = -d / 2; const spin = group(e); return {object: group(spin), set: {value: v => { spin.rotation.z = v * 2 * Math.PI; }}, tick: t => { spin.rotation.z = t * (p.spin ?? 1.6); }}; },
  /** Month sheet. Track `value` 0..1 crosses days off. text = header. */
  calendar(p) { const [w, h, d] = size(p, 4.4, 3.6, .32), n = p.days ?? 14, cols = p.columns ?? 7, rows = Math.ceil(n / cols), hd = h * .24, cw = w * .88 / cols, ch = Math.min((h - hd) * .84 / rows, cw * 1.25), c = Math.min(cw, ch) * .74;
    const off = new T.Color(p.cell ?? '#E0D8C8'), on = new T.Color(p.mark ?? p.ink), cells = Array.from({length: n}, (_, i) => at(box(c, c, .1, M(p, off), .06), (i % cols - (cols - 1) / 2) * cw, h / 2 - hd - (h - hd) * .08 - ch * (Math.floor(i / cols) + .5), d / 2 + .02));
    return {object: group(box(w, h, d, M(p, p.paper), .16), at(box(w, hd, d + .06, M(p), .14), 0, h / 2 - hd / 2, 0), at2(text(p, p.text, w * .8, hd * .72, p.color), 0, h / 2 - hd / 2, d / 2 + .05), cells), set: {value: v => cells.forEach((m, i) => m.material.color.copy(v * n > i + .5 ? on : off))}}; },
  /** Clock face; `speed` = minute-hand turns per second, `start` = turns at second 0, `hour` = speed of the other hand against it. */
  clock(p) { const [w] = size(p, 4), R = w / 2, f = cyl(R, R, .36, M(p, p.paper)); f.rotation.x = Math.PI / 2; const hand = (l, k, c) => { const b = box(k, l, .1, M(p, c), .04); b.geometry.translate(0, l * .4, 0); return b; }, a = hand(R * .78, .15, p.ink), b = hand(R * .5, .17, p.accent);
    return {object: group(f, mesh(new T.TorusGeometry(R, R * .09, 16, 64), M(p)), Array.from({length: 12}, (_, i) => at(ball(R * .04, M(p, p.ink)), Math.sin(i * Math.PI / 6) * R * .8, Math.cos(i * Math.PI / 6) * R * .8, .2)), at(a, 0, 0, .26), at(b, 0, 0, .34), at(ball(R * .08, M(p, p.ink)), 0, 0, .34)), tick: t => { const q = (t * (p.speed ?? .5) + (p.start ?? 0)) * 2 * Math.PI; a.rotation.z = -q; b.rotation.z = -q * (p.hour ?? 1 / 12) - (p.start === undefined ? 1 : 0); }}; },
  /** Half-dial; track `value` 0..1 moves the needle. */
  gauge(p) { const [w] = size(p, 4.8), R = w / 2, f = mesh(new T.CylinderGeometry(R, R, .38, 64, 1, false, Math.PI / 2, Math.PI), M(p, p.paper)); f.rotation.x = Math.PI / 2; const nd = box(.15, R * .8, .15, M(p), .06); nd.geometry.translate(0, R * .36, 0); nd.position.set(0, .1, .34); nd.rotation.z = 1.4;
    return {object: group(f, nd, at(ball(R * .11, M(p, p.ink)), 0, .1, .32), at(box(w + .2, .3, .5, M(p, p.ink), .1), 0, -.12, 0), Array.from({length: 9}, (_, i) => at(ball(R * .042, M(p, i > 6 ? p.accent : '#A9A5A0')), -Math.cos(Math.PI * i / 8) * R * .84, Math.sin(Math.PI * i / 8) * R * .84 + .08, .22))), set: {value: (v, t) => { nd.rotation.z = 1.4 - 2.8 * v + (p.tremble ?? 0) * Math.sin(t * 40); }}}; },
  /** Task board; columns = cards in each column. */
  board(p) { const [w, h, d] = size(p, 2.9, 2.2, .34), c = p.columns ?? [3, 2, 1], cw = w / (c.length + .22), n = Math.max(...c); return group(box(w, h, d, M(p), .16), c.map((k, i) => Array.from({length: k}, (_, j) => at(box(cw * .78, h / n * .62, .14, M(p, p.paper), .07), (i - (c.length - 1) / 2) * cw, h * .31 - j * h * .255 * 3 / n, d / 2 + .03)))); },
  /** Connector with two prongs. */
  plug(p) { const [w, h, d] = size(p, 3, 1.9, 1.1), m = mat('#A9A5A0', 'satin'); return group(box(w, h, d, M(p), .3), [-1, 1].map(s => at(cyl(h * .074, h * .074, h * .37, m), s * w * .183, h * .63, 0)), at2(text(p, p.text, w * .94, h * .9, p.color), 0, 0, d / 2 + .03)); },
  chair(p) { const k = size(p, 1)[0]; const g = group(box(2.3, .36, 2, M(p), .16), at(box(2.2, 2.1, .36, M(p), .16), 0, 1.25, -.95), at(cyl(.14, .14, 1.1, mat('#A9A5A0', 'metal')), 0, -.7, 0), [0, 1, 2, 3, 4].map(i => { const l = box(1.15, .16, .22, mat('#A9A5A0', 'metal'), .06); l.geometry.translate(.55, 0, 0); l.position.y = -1.25; l.rotation.y = i * 1.2566; return l; })); g.scale.setScalar(k); return group(g); },
  /** Simple person token. */
  figure(p) { const k = size(p, 1)[0], g = group(at(mesh(new T.CapsuleGeometry(.78, 1.1, 10, 28), M(p)), 0, -.55, 0), at(ball(.66, M(p, p.head ?? p.color)), 0, 1.45, 0)); g.scale.setScalar(k); return group(g); },
  /** Chat bubble with typing dots or text. */
  bubble(p) { const [w, h, d] = size(p, 3, 1.9, .7), dots = p.text ? [] : [-1, 0, 1].map(i => at(ball(h * .1, M(p, inkOn(p.color))), i * w * .2, 0, d / 2)), tail = extrude(poly([[-w * .3, -h * .35], [-w * .02, -h * .35], [-w * .3, -h * .78]]), d * .5, M(p)); tail.position.z = -d * .25; return {object: group(box(w, h, d, M(p), .42), tail, dots, at2(text(p, p.text, w * .86, h * .72, p.color), 0, 0, d / 2 + .02)), tick: t => dots.forEach((b, i) => { b.position.y = Math.max(0, Math.sin(t * 6 - i * .8)) * h * .1; })}; },
  /** Screen with bars; track `value` 0..1 raises them. values = relative heights; low = colour the bars fade to when they drop; stand = on a foot. */
  chart(p) { const [w, h, d] = size(p, 6, 4, .4), v = p.values ?? [.35, .6, .45, .8, .6, 1], top = Math.max(...v), bw = w * .84 / v.length, H = h * (p.text ? .58 : .76), bars = v.map((k, i) => { const b = box(bw * .72, 1, .16, M(p, i === (p.highlight ?? v.length - 1) ? p.accent : p.bar ?? '#B9A9F2'), .05); b.position.set((i - (v.length - 1) / 2) * bw, 0, d / 2 + .06); return b; }), low = p.low && new T.Color(p.low), own = bars.map(b => b.material.color.clone()); const set = q => bars.forEach((b, i) => { const y = Math.max(.04, v[i] / top * H * q); b.scale.y = y; b.position.y = -h * .42 + y / 2; if (low) b.material.color.copy(low).lerp(own[i], Math.min(1, q)); }); set(1); return {object: group(box(w, h, d, M(p), .2), bars, p.stand ? [at(box(w * .15, h * .22, .4, M(p, '#A9A5A0'), .08), 0, -h * .57, -.1), at(box(w * .42, .22, 1.3, M(p, '#A9A5A0'), .08), 0, -h * .67, 0)] : null, at2(text(p, p.text, w * .84, h * .25, p.color), 0, h * .345, d / 2 + .13)), set: {value: set}}; },
  /** Clipboard; items = row labels or a count; track `value` 0..1 ticks them. */
  checklist(p) { const it = Array.isArray(p.items) ? p.items : Array.from({length: p.items ?? 3}, () => ''), [w, h, d] = size(p, 4.6, 4.4, .3), st = Math.min(h * .78 / it.length, h * .21), b = Math.min(.8, st * .62), ck = []; const g = group(box(w, h, d, M(p, p.paper), .2), at(box(w * .36, .45, d + .2, M(p), .12), 0, h / 2, .05));
    it.forEach((l, i) => { const y = h * .36 - st * (i + .5) + .05, c = at(icon('check', b * .95, M(p, p.accent)), -w * .36, y, d / 2 + .14); ck.push(c); g.add(at(box(b, b, .1, M(p, p.ink), .1), -w * .36, y, d / 2 + .02), c, l ? at(text(p, l, w * .66, b * .85, p.paper, {align: 'left', weight: 700}), w * .12, y, d / 2 + .02) : at(box(w * [.6, .48, .54][i % 3], .24, .07, M(p, '#CFC5B3'), .05), w * (-.22 + [.3, .24, .27][i % 3]), y, d / 2 + .02)); });
    return {object: g, set: {value: v => ck.forEach((c, i) => c.scale.setScalar(Math.max(.001, ease.back(Math.min(1, Math.max(0, v * it.length - i))))))}}; },
  /** Free-standing words. `depth` stacks slightly offset copies for a solid look. */
  text(p) { const [w, h] = size(p, 8, 2), n = p.depth ?? 0, g = group(); for (let i = n; i >= 0; i--) { const l = label(p.text, w, h, {color: i ? p.accent : p.color, font: p.font, weight: p.weight ?? 900, align: p.align, size: p.fontSize}); l.renderOrder = 11 - i * .01; g.add(at(l, i * .03, -i * .03, -i * .04)); } return g; },
  icon(p) { const [w] = size(p, 2); return group(icon(p.name ?? 'check', w, M(p))); },
  /** Coil, ring, cone, plane: neutral shapes for abstract looks. */
  ring(p) { const [w] = size(p, 3); return group(mesh(new T.TorusGeometry(w / 2, w * (p.thickness ?? .09), 20, 80), M(p))); },
  cone(p) { const [w, h] = size(p, 1.8, 2.4); return group(mesh(new T.ConeGeometry(w / 2, h, p.sides ?? 40), M(p))); },
  gem(p) { const [w] = size(p, 1.8); const m = M(p); m.flatShading = true; return group(mesh(new T.IcosahedronGeometry(w / 2, p.detail ?? 0), m)); },
  /** Tube through points (cables, routes, line charts); track `value` 0..1 draws it. Points are relative to pos. */
  path(p) { const m = mesh(new T.TubeGeometry(new T.CatmullRomCurve3((p.points ?? [[-2, 0, 0], [0, 1, 0], [2, 0, 0]]).map(q => new T.Vector3(q[0], q[1], q[2] ?? 0))), 160, p.thickness ?? .1, 12), M(p)), n = m.geometry.index.count; return {object: group(m), centered: false, set: {value: v => m.geometry.setDrawRange(0, Math.floor(n * Math.min(1, Math.max(0, v)) / 72) * 72)}}; },
  /** Image sequence or still on a plane, without a frame. */
  picture(p, api) { const [w, h] = size(p, 8.6, 9.3), s = api.sequence(p.frames, p.fps ?? 30, p.at0 ?? 0), q = mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({map: s.texture, toneMapped: false, transparent: true})); q.userData.flat = true; return {object: group(q), tick: s.tick}; },
};
function at2(m, x, y, z) { return m && at(m, x, y, z); }
export function icon(name, s, m) {
  const bar = (w, h, r, x = 0, y = 0) => { const b = box(w * s, h * s, .14, m, .05); b.rotation.z = r; b.position.set(x * s, y * s, 0); return b; };
  if (name === 'cross') return group(bar(1, .2, .785), bar(1, .2, -.785));
  if (name === 'plus') return group(bar(1, .22, 0), bar(.22, 1, 0));
  if (name === 'play') return group(extrude(poly([[-.36 * s, .46 * s], [.5 * s, 0], [-.36 * s, -.46 * s]]), .1, m, .03));
  if (name === 'arrow') return group(bar(.8, .2, 0, -.1), bar(.5, .2, -.785, .24, .14), bar(.5, .2, .785, .24, -.14));
  if (name === 'cursor') return group(extrude(poly([[0, 0], [0, -1.7], [.42, -1.32], [.7, -1.95], [1, -1.82], [.73, -1.2], [1.25, -1.2]].map(q => [(q[0] - .6) * s * .55, (q[1] + 1) * s * .55])), .16, m, .04));
  return group(bar(.22, .5, .8, -.27, -.08), bar(.22, 1, -.7, .16, .08));
}
export const defaults = D;
