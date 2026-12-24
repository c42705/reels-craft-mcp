// Toy vehicles and road furniture. They look towards +z (the camera): turn them with rot[1] (90 = to the right).
// vehicle {kind: car | sport | truck | scooter | bus, color, accent, text (on both sides), plate, speed (wheel turns per second), lights (0..1), bounce}
// pump {text; track value 0..1 = level}, tank {color, text; track value 0..1 = liquid}, roadsign {shape: diamond | board | arrow, side, text}
import * as T from 'three';
import {at, ball, box, cyl, extrude, group, inkOn, label, mat, mesh, poly} from '/lib/util.js';

const DARK = '#1C1B26', side = (pts, w, m, bevel = .12) => { // side outline [forward, up] pushed across the width
  const e = extrude(poly(pts), w - bevel * 2, m, bevel); e.rotation.y = -Math.PI / 2; e.position.x = w / 2 - bevel; return group(e); };
const wheel = (r, w, x, z) => { const hub = mat('#E8E6EE', 'chrome'), g = group(cyl(r, r, w, mat(DARK, 'rubber')), cyl(r * .58, r * .58, w + .04, hub), ...[0, 1, 2].map(i => { const b = box(r * 1.02, w + .07, r * .16, mat(DARK), .02); b.rotation.y = i * Math.PI / 3; return b; }));
  g.children.forEach(c => { c.rotation.z = 0; }); const axle = group(g); g.rotation.z = Math.PI / 2; axle.position.set(x, r, z); axle.userData.spin = true; return axle; };
const lamp = (r, x, y, z, color, power) => { const m = mat(color, 'gloss'); m.emissive = new T.Color(color); m.emissiveIntensity = power; const b = ball(r, m); b.scale.z = .5; return at(b, x, y, z); };
const plates = (p, w, h, x, y, z, over) => p.text ? [1, -1].map(s => { const l = label(p.text, w, h, {color: p.textColor || inkOn(over)}); l.rotation.y = s * Math.PI / 2; return at(l, s * (x + .03), y, z); }) : [];
const front = (p, y, z, w = 1.3) => p.plate ? [at(box(w, .42, .06, mat('#FFFBF0'), .06), 0, y, z), at(label(p.plate, w * .92, .36, {color: DARK}), 0, y, z + .05)] : [];

const BUILD = {
  car(p, M, G) { const L = p.lights ?? .5; return [
    side([[-2.3, .42], [-2.35, 1.05], [-2.1, 1.25], [1.1, 1.25], [2.15, 1.1], [2.35, .85], [2.3, .42]], 2.2, M),
    side([[-1.75, 1.2], [-1.35, 2.05], [.35, 2.05], [1.15, 1.2]], 1.85, G), side([[-1.4, 2.02], [-1.32, 2.16], [.32, 2.16], [.42, 2.02]], 1.9, M, .06),
    at(box(2.24, .16, 4.5, mat(p.accent), .05), 0, .78, 0), ...[-1, 1].flatMap(s => [lamp(.27, s * .72, .95, 2.32, '#FFF4CF', L), lamp(.17, s * .8, .98, -2.34, '#FF4B3A', L)]),
    ...front(p, .56, 2.42), ...plates(p, 2.6, .5, 1.1, 1.03, -.2, p.color), ...[-1, 1].flatMap(s => [wheel(.52, .36, s * 1.0, 1.45), wheel(.52, .36, s * 1.0, -1.45)])]; },
  sport(p, M, G) { const L = p.lights ?? .8; return [
    side([[-2.5, .38], [-2.55, 1.0], [-2.2, 1.2], [-.6, 1.12], [1.0, .98], [2.35, .7], [2.65, .48], [2.55, .34]], 2.45, M),
    side([[-1.7, 1.08], [-.95, 1.72], [.05, 1.72], [1.15, .95]], 1.8, G), side([[-1.0, 1.7], [-.92, 1.82], [.02, 1.82], [.1, 1.7]], 1.84, M, .05),
    at(box(2.5, .1, .5, M, .04), 0, 1.72, -2.35), ...[-1, 1].map(s => at(box(.12, .5, .3, mat(DARK), .03), s * .8, 1.45, -2.3)),
    at(box(2.49, .12, 3.6, mat(p.accent), .04), 0, .62, 0),
    ...[-1, 1].flatMap(s => [lamp(.24, s * .85, .72, 2.42, '#F4FFE0', L), lamp(.18, s * .85, 1.0, -2.55, '#FF4B3A', L)]),
    ...front(p, .5, 2.86, 1.5), ...plates(p, 2.6, .46, 1.225, .9, -.25, p.color), ...[-1, 1].flatMap(s => [wheel(.55, .44, s * 1.08, 1.55), wheel(.58, .5, s * 1.06, -1.5)])]; },
  truck(p, M, G) { const L = p.lights ?? .5; return [
    at(box(3, 3.5, 7.4, mat(p.accent, p.finish), .16), 0, 2.95, -1.7), at(box(2.7, .35, 9.6, mat(DARK), .06), 0, .95, -.6),
    at(box(2.9, 2.5, 2.1, M, .3), 0, 2.25, 3.35), at(box(2.5, 1.0, .2, G, .1), 0, 2.75, 4.36), at(box(2.94, .8, 1.1, G, .1), 0, 2.75, 3.5), at(box(3, .5, .4, mat('#E8E6EE', 'chrome'), .1), 0, .95, 4.45),
    ...[0, 1, 2].map(i => at(box(1.5, .1, .1, mat('#E8E6EE', 'chrome'), .03), 0, 1.45 + i * .22, 4.42)), ...[-1, 1].flatMap(s => [lamp(.27, s * 1.1, 1.5, 4.42, '#FFF4CF', L), at(cyl(.12, .12, 2.6, mat('#E8E6EE', 'chrome')), s * 1.3, 3.3, 2.15)]),
    ...front(p, .95, 4.7, 1.7), ...plates(p, 6.4, 1.9, 1.5, 3.05, -1.7, p.accent), ...[-1, 1].flatMap(s => [3.2, -.9, -2.4, -4.2].map(z => wheel(.75, .5, s * 1.25, z)))]; },
  bus(p, M, G) { const L = p.lights ?? .5; return [
    at(box(2.8, 2.9, 7.6, M, .35), 0, 2.05, 0), at(box(2.86, .95, 6.6, G, .12), 0, 2.55, -.1), at(box(2.4, 1.2, .2, G, .12), 0, 2.45, 3.76), at(box(2.86, .22, 7.4, mat(p.accent), .05), 0, 1.35, 0),
    ...[-1, 1].map(s => lamp(.26, s * .95, 1.15, 3.8, '#FFF4CF', L)), ...front(p, .85, 3.86, 1.6), ...plates(p, 5.6, .62, 1.4, .98, 0, p.color), ...[-1, 1].flatMap(s => [2.4, -2.4].map(z => wheel(.62, .45, s * 1.18, z)))]; },
  scooter(p, M, G) { const L = p.lights ?? .7, bar = cyl(.07, .07, 1.7, mat('#E8E6EE', 'chrome')); bar.rotation.z = Math.PI / 2; const fork = cyl(.09, .09, 1.7, mat('#E8E6EE', 'chrome')); fork.rotation.x = -.32; return [
    side([[-1.75, .75], [-1.65, 1.45], [-.55, 1.5], [-.3, .62], [.75, .55], [.95, .42], [-.5, .38], [-1.3, .5]], .95, M), at(box(.8, .24, 1.35, mat(DARK, 'rubber'), .1), 0, 1.66, -1.1),
    side([[.72, .5], [1.0, 1.95], [1.16, 1.95], [1.0, .5]], 1.05, M, .06), at(fork, 0, 1.35, 1.25), at(bar, 0, 2.2, 1.0), ...[-1, 1].map(s => at(cyl(.11, .11, .36, mat(DARK, 'rubber')), 0, 0, 0)).map((g, i) => { g.rotation.z = Math.PI / 2; return at(g, (i ? 1 : -1) * .82, 2.2, 1.0); }),
    lamp(.26, 0, 1.95, 1.2, '#FFF4CF', L), at(box(1.15, .95, 1.0, mat(p.accent), .14), 0, 2.2, -1.75), ...plates({...p}, .95, .5, .575, 2.2, -1.75, p.accent), ...(p.plate ? [at(label(p.plate, 1.0, .4, {color: inkOn(p.color)}), 0, 1.35, 1.17)] : []),
    wheel(.52, .3, 0, 1.55), wheel(.52, .34, 0, -1.3)]; },
};

export function vehicle(p) {
  const make = BUILD[p.kind || 'car']; if (!make) throw new Error('Vehículo desconocido: ' + p.kind);
  const glass = mat('#20304F', 'gloss'), body = group(...make({finish: 'lacquer', ...p}, mat(p.color, p.finish === 'matte' ? 'lacquer' : p.finish), glass)), spin = [];
  body.traverse(n => { if (n.userData.spin) spin.push(n); });
  const ph = String(p.kind || 'car').length + (p.text || '').length;
  return {object: group(body), tick(t) { const v = p.speed ?? 0; for (const w of spin) w.rotation.x = t * v * 6.283; const b = (p.bounce ?? 1) * (v ? 1 : .35); body.position.y = Math.abs(Math.sin(t * 7.3 + ph)) * .035 * b; body.rotation.z = Math.sin(t * 5.1 + ph) * .008 * b; }};
}

export function pump(p) {
  const bar = box(1.3, 1, .08, mat(p.accent), .04); bar.geometry.translate(0, .5, 0); bar.position.set(0, 2.35, .72); const m = bar.material; m.emissive = new T.Color(p.accent); m.emissiveIntensity = .5;
  const hose = mesh(new T.TubeGeometry(new T.CatmullRomCurve3([[1.0, 3.3, 0], [1.75, 3.1, .3], [1.8, 1.4, .5], [1.35, 1.6, .7]].map(q => new T.Vector3(...q))), 60, .1, 10), mat(DARK, 'rubber'));
  return {object: group(at(box(2.5, .3, 1.7, mat('#C9C6D6'), .08), 0, .15, 0), at(box(2.1, 4.3, 1.3, mat(p.color, 'lacquer'), .25), 0, 2.4, 0), at(box(1.6, 1.75, .1, mat(DARK, 'gloss'), .1), 0, 3.05, .64), bar, at(label(p.text ?? 'TOKENS', 1.9, .6, {color: inkOn(p.color)}), 0, 1.5, .68), hose),
    set: {value: v => { bar.scale.y = Math.max(.02, Math.min(1, v)) * 1.45; }}};
}

export function tank(p) {
  const [w, h] = Array.isArray(p.size) ? p.size : [2.6, 5], m = mat(p.color, 'gloss'); m.emissive = new T.Color(p.color); m.emissiveIntensity = .25;
  const liquid = cyl(w * .44, w * .44, 1, m); liquid.geometry.translate(0, .5, 0); liquid.position.y = .25;
  const shell = cyl(w * .5, w * .5, h, mat('#DDEBFF', 'glass')); shell.material.opacity = .22; shell.material.depthWrite = false; shell.userData.flat = true;
  return {object: group(liquid, at(shell, 0, h / 2 + .2, 0), at(cyl(w * .56, w * .56, .3, mat('#C9C6D6')), 0, .15, 0), at(cyl(w * .56, w * .56, .22, mat('#C9C6D6')), 0, h + .3, 0), p.text ? at(label(p.text, w * 1.5, .8, {color: p.textColor || '#15131F'}), 0, h + .95, 0) : null),
    set: {value: v => { liquid.scale.y = Math.max(.01, Math.min(1, v)) * (h - .1); }}};
}

export function roadsign(p) {
  const pole = at(cyl(.11, .11, 4.6, mat('#C9C6D6', 'satin')), 0, 2.3, -.12), ink = p.textColor || inkOn(p.color), g = [pole], m = mat(p.color, 'lacquer'), rim = mat('#FFFBF0');
  if (p.shape === 'diamond') { const f = box(2.5, 2.5, .14, m, .18), b = box(2.75, 2.75, .1, mat(DARK), .2); f.rotation.z = b.rotation.z = Math.PI / 4; g.push(at(b, 0, 4.7, -.03), at(f, 0, 4.7, .02), at(label(p.text ?? '!', 2.3, 1.7, {color: ink}), 0, 4.7, .12)); }
  else if (p.shape === 'arrow') { const s = p.side === 'left' ? -1 : 1, e = extrude(poly([[-2.5 * s, .75], [1.5 * s, .75], [2.6 * s, 0], [1.5 * s, -.75], [-2.5 * s, -.75]]), .12, m, .05); g.push(at(e, 0, 4.4, 0), at(label(p.text ?? '', 3.7, 1.05, {color: ink}), -.35 * s, 4.4, .2)); }
  else { const [w, h] = Array.isArray(p.size) ? p.size : [4.6, 2]; g.push(at(box(w + .22, h + .22, .1, rim, .22), 0, 4.6, -.02), at(box(w, h, .14, m, .18), 0, 4.6, .03), at(label(p.text ?? '', w * .92, h * .84, {color: ink}), 0, 4.6, .13)); }
  return group(...g);
}
