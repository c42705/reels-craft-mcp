// Effects drawn on the graphics card, as pure functions of time (any frame can be drawn on its own):
// spec.swarms = [{kind, at, until, count, colors, size, ...}]: thousands of glowing points
//   flow   a stream from "from" to "to" along a curved path (data, notifications, attention moving)
//   dust   motes floating in a box (pos, box): air, calm, light made visible
//   burst  an explosion from "pos" that slows and falls (an idea, a release)
//   orbit  a ring turning around "pos" (radius, tilt): things circling, distraction
//   rain   streaks falling over "pos"/"box" (overload, noise)
// spec.beams = [{at, until, from, to, radius, color, power, keys}]: a cone of volumetric light (focus, spotlight)
import * as T from 'three';
import {keyed, lerp, rnd} from '/lib/util.js';

export const SWARMS = ['flow', 'dust', 'burst', 'orbit', 'rain'];

const PV = `
attribute vec4 seed; attribute vec3 tint;
uniform float uT, uKind, uSize, uSpeed, uDur, uRadius, uTilt, uGravity, uScale; uniform vec3 uFrom, uTo, uPos, uBox;
varying vec3 vTint; varying float vFade;
vec3 bez(vec3 a, vec3 b, vec3 c, float k) { return mix(mix(a, b, k), mix(b, c, k), k); }
void main() {
  vec3 p; float fade = 1., t = uT * uSpeed;
  if (uKind < .5) { // flow
    float k = fract(seed.x + t / uDur); vec3 mid = (uFrom + uTo) * .5 + vec3(0., uRadius, 0.);
    vec3 off = (seed.yzw - .5) * uBox * sin(3.1416 * k);
    p = bez(uFrom, mid, uTo, k) + off; fade = smoothstep(0., .08, k) * (1. - smoothstep(.9, 1., k));
  } else if (uKind < 1.5) { // dust
    vec3 w = vec3(sin(t * .31 + seed.x * 40.), sin(t * .23 + seed.y * 40.), sin(t * .17 + seed.z * 40.)) * .35;
    p = uPos + (seed.xyz - .5) * uBox + w; fade = .55 + .45 * sin(t * 1.7 + seed.w * 30.);
  } else if (uKind < 2.5) { // burst
    float th = seed.x * 6.2832, ph = acos(2. * seed.y - 1.), v = uRadius * (.35 + seed.z);
    vec3 dir = vec3(sin(ph) * cos(th), cos(ph), sin(ph) * sin(th)); float drag = (1. - exp(-uT * 2.4)) / 2.4;
    p = uPos + dir * v * drag - vec3(0., uGravity * uT * uT * .5, 0.); fade = 1. - smoothstep(uDur * .5, uDur, uT + seed.w * .3);
  } else if (uKind < 3.5) { // orbit
    float a = seed.x * 6.2832 + t * (.6 + seed.y * .5), r = uRadius * (.85 + .3 * seed.z);
    p = vec3(cos(a) * r, (seed.w - .5) * uBox.y, sin(a) * r); p.yz = mat2(cos(uTilt), -sin(uTilt), sin(uTilt), cos(uTilt)) * p.yz; p += uPos;
  } else { // rain
    p = uPos + vec3((seed.x - .5) * uBox.x, uBox.y * .5 - fract(seed.y + t * (.6 + seed.z * .5)) * uBox.y, (seed.z - .5) * uBox.z);
  }
  vTint = tint; vFade = fade;
  vec4 mv = modelViewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * mv;
  gl_PointSize = uSize * (.6 + .8 * seed.w) * projectionMatrix[1][1] * uScale / -mv.z; // uScale: half the frame height in pixels
}`;
const PF = `
uniform float uKind, uPower; varying vec3 vTint; varying float vFade;
void main() {
  vec2 q = gl_PointCoord - .5; if (uKind > 3.5) q.x *= 4.; // rain: thin streaks
  float d = length(q), a = smoothstep(.5, 0., d); a = a * a;
  if (a < .01) discard;
  gl_FragColor = vec4(vTint * uPower * a * vFade, a * vFade);
}`;

export function swarm(s, halfHeight) {
  const n = s.count ?? 2000, seed = new Float32Array(n * 4), tint = new Float32Array(n * 3), colors = (s.colors || ['#B2DD4C', '#FFFBF0']).map(c => new T.Color(c));
  for (let i = 0; i < n; i++) { for (let k = 0; k < 4; k++) seed[i * 4 + k] = rnd(s.seed ?? 7, i, k); const c = colors[i % colors.length]; tint.set([c.r, c.g, c.b], i * 3); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('seed', new T.BufferAttribute(seed, 4)); g.setAttribute('tint', new T.BufferAttribute(tint, 3));
  const v = x => new T.Vector3(...(x || [0, 0, 0]));
  const u = {uT: {value: 0}, uKind: {value: Math.max(0, SWARMS.indexOf(s.kind))}, uSize: {value: s.size ?? .12}, uSpeed: {value: s.speed ?? 1}, uDur: {value: s.dur ?? 2.5}, uRadius: {value: s.radius ?? 3},
    uTilt: {value: (s.tilt ?? 20) * Math.PI / 180}, uGravity: {value: s.gravity ?? 3}, uScale: {value: halfHeight}, uPower: {value: s.power ?? 1.6},
    uFrom: {value: v(s.from || [-6, 4, 2])}, uTo: {value: v(s.to || [6, 4, 2])}, uPos: {value: v(s.pos || [0, 2, 2])}, uBox: {value: v(s.box || [12, 14, 4])}};
  const m = new T.Points(g, new T.ShaderMaterial({uniforms: u, vertexShader: PV, fragmentShader: PF, transparent: true, depthWrite: false, blending: T.AdditiveBlending, toneMapped: false}));
  m.frustumCulled = false; m.renderOrder = 8; m.userData.flat = true;
  const keys = (s.keys || []).map(k => ({at: k.at, ease: k.ease ?? .4, curve: k.curve, value: k.power ?? 1}));
  return {mesh: m, pose(t) { m.visible = t >= s.at && t < (s.until ?? s.at + (s.kind === 'burst' ? (s.dur ?? 2.5) : 1e9)); u.uT.value = t - s.at; u.uPower.value = (s.power ?? 1.6) * (keys.length ? keyed([{at: -1e9, value: 1}, ...keys], t, lerp) : 1); }};
}

const BV = `varying vec3 vLocal; varying vec3 vN; varying vec3 vView;
void main() { vLocal = position; vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position, 1.); vView = -mv.xyz; gl_Position = projectionMatrix * mv; }`;
const BF = `uniform vec3 uColor; uniform float uPower, uT, uLen; varying vec3 vLocal; varying vec3 vN; varying vec3 vView;
float h(vec3 p) { return fract(sin(dot(p, vec3(12.9, 78.2, 37.7))) * 43758.5); }
float noise(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(h(i), h(i + vec3(1,0,0)), f.x), mix(h(i + vec3(0,1,0)), h(i + vec3(1,1,0)), f.x), f.y), mix(mix(h(i + vec3(0,0,1)), h(i + vec3(1,0,1)), f.x), mix(h(i + vec3(0,1,1)), h(i + vec3(1,1,1)), f.x), f.y), f.z); }
void main() {
  float along = clamp(.5 - vLocal.y / uLen, 0., 1.); // 0 at the lamp, 1 at the target
  float edge = pow(abs(dot(normalize(vN), normalize(vView))), 1.6);
  float smoke = .65 + .35 * noise(vLocal * 1.3 + vec3(0., -uT * .6, uT * .2));
  float a = edge * smoke * (1. - along * .75) * smoothstep(0., .08, along) * uPower;
  gl_FragColor = vec4(uColor * a, a);
}`;

export function beam(b) {
  const from = new T.Vector3(...(b.from || [0, 14, 2])), to = new T.Vector3(...(b.to || [0, -6, 2])), len = from.distanceTo(to);
  const geo = new T.CylinderGeometry(b.start ?? .25, b.radius ?? 3.2, len, 64, 24, true);
  const u = {uColor: {value: new T.Color(b.color || '#FFF1DC')}, uPower: {value: b.power ?? .5}, uT: {value: 0}, uLen: {value: len}};
  const m = new T.Mesh(geo, new T.ShaderMaterial({uniforms: u, vertexShader: BV, fragmentShader: BF, transparent: true, depthWrite: false, side: T.DoubleSide, blending: T.AdditiveBlending, toneMapped: false}));
  m.position.copy(from).add(to).multiplyScalar(.5); m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), from.clone().sub(to).normalize());
  m.frustumCulled = false; m.renderOrder = 9; m.userData.flat = true;
  const keys = (b.keys || []).map(k => ({at: k.at, ease: k.ease ?? .3, curve: k.curve, value: k.value}));
  return {mesh: m, pose(t) { m.visible = t >= (b.at ?? -1e9) && t < (b.until ?? 1e9); u.uT.value = t; u.uPower.value = (b.power ?? .5) * (keys.length ? keyed([{at: -1e9, value: keys[0].value}, ...keys], t, lerp) : 1); }};
}
