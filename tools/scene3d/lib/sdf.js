// Raymarched backdrops (signed distance fields): endless worlds that cost no triangles. They write their depth,
// so ordinary meshes cross them correctly. spec.sdf = [{kind, at, until, color, accent, sky, glow, speed, y, z, step, ...}]
//   tiles   endless field of app tiles rising and falling; a few light up (accent)
//   tunnel  rings in depth, the camera flies through them
//   blobs   soft spheres that merge into one (smooth union)
//   gyroid  porous lattice, complex but ordered
//   grid    endless floor with lines of light to the horizon
//   city    endless street between toy buildings and trees; night (0..1) lights the windows; road = half width of the street
import * as T from 'three';

export const KINDS = ['tiles', 'tunnel', 'blobs', 'gyroid', 'grid', 'city'];

const FRAG = `
precision highp float;
uniform vec2 uRes; uniform mat4 uProjInv, uCamWorld, uProj, uView; uniform vec3 uCam, uLight;
uniform float uT, uKind, uSpeed, uY, uZ, uStep, uGlow, uHeight, uFog, uCount, uNight, uRoad;
uniform vec3 uColor, uAccent, uSkyTop, uSkyLow;
// whole-number hash: every graphics card gives the same value (sin-based ones do not)
float h1(vec2 p) { uvec2 q = uvec2(ivec2(floor(p + .5))); uint n = q.x * 1597334677u ^ q.y * 3812015801u; n = (n ^ (n >> 15)) * 2246822519u; n ^= n >> 13; return float(n & 0xffffffu) / 16777216.; }
float rbox(vec3 p, vec3 b, float r) { vec3 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.) - r; }
float smin(float a, float b, float k) { float h = clamp(.5 + .5 * (b - a) / k, 0., 1.); return mix(b, a, h) - k * h * (1. - h); }
vec2 tiles(vec3 p) {
  p.z += uT * uSpeed; vec2 c = floor(p.xz / uStep), q = p.xz - (c + .5) * uStep;
  float n = h1(c), wave = .5 + .5 * sin(uT * 1.3 + c.x * .45 + c.y * .31 + n * 6.);
  float h = uHeight * (.25 + .75 * wave * (.4 + .6 * n));
  float d = rbox(vec3(q.x, p.y - uY - h * .5, q.y), vec3(uStep * .36, h * .5, uStep * .36), uStep * .09);
  float lit = step(.86, h1(c + floor(uT * .8)));
  return vec2(max(d * .7, p.z - uT * uSpeed - uZ), lit); // only behind uZ: it never covers the presenter
}
vec2 tunnel(vec3 p) {
  p.z += uT * uSpeed; float k = floor(p.z / uStep), z = p.z - (k + .5) * uStep;
  float a = .25 * sin(k * .7 + uT * .6); vec2 xy = mat2(cos(a), -sin(a), sin(a), cos(a)) * (p.xy - vec2(0., uY));
  float R = uHeight, ring = length(vec2(length(xy) - R, z)) - uStep * .09;
  float lit = step(.8, h1(vec2(k, 3.)));
  return vec2(ring, lit);
}
vec2 blobs(vec3 p) {
  float d = 1e9, merge = clamp(uT * uSpeed * .25, 0., 1.);
  for (int i = 0; i < 7; i++) { if (float(i) >= uCount) break;
    float f = float(i), r = uHeight * (1. - .82 * merge);
    vec3 c = vec3(sin(uT * .7 + f * 2.1) * r, uY + cos(uT * .9 + f * 1.7) * r * .7, uZ + sin(uT * .5 + f * 2.9) * r * .5);
    d = smin(d, length(p - c) - uStep * (.55 + .25 * sin(f * 3.)), .9 + 1.6 * merge);
  }
  return vec2(d, 0.);
}
vec2 gyroid(vec3 p) {
  vec3 q = p / uStep; q.z += uT * uSpeed / uStep; q.y -= uT * .05;
  float g = abs(dot(sin(q), cos(q.yzx))) - .16;
  float shell = max(g * uStep * .55, p.z - uZ); // only behind uZ, so it never covers the presenter
  return vec2(shell, step(.92, fract(q.x * .21 + q.y * .13 + uT * .2)));
}
vec2 city(vec3 p) { // y: 0 ground, 1 building, 2 tree
  float cut = p.z - uZ, sideX = step(0., p.x); p.z += uT * uSpeed; float ground = p.y - uY, x = abs(p.x) - uRoad;
  vec2 c = vec2(max(floor(x / uStep), 0.), floor(p.z / uStep)); float n = h1(c + vec2(sideX * 57., 3.));
  vec3 q = vec3(x - (c.x + .5) * uStep, 0., p.z - (c.y + .5) * uStep); float h = uHeight * (.3 + .8 * n + .12 * c.x);
  float b = max(rbox(vec3(q.x, p.y - uY - h * .5, q.z), vec3(uStep * .38, h * .5, uStep * .4), .18) * .75, cut);
  float tz = p.z - (floor(p.z / uStep) + .5) * uStep, trunk = max(length(vec2(x + .9, tz)) - .13, p.y - uY - 1.4);
  float tree = max(min(trunk, length(vec3(x + .9, p.y - uY - 2., tz)) - .85) * .8, cut);
  if (ground < b && ground < tree) return vec2(ground, 0.); return b < tree ? vec2(b, 1.) : vec2(tree, 2.);
}
vec3 cityColor(vec3 p, vec3 n, float id) {
  p.z += uT * uSpeed; float x = abs(p.x) - uRoad;
  if (id < .5) { // street, dashes, kerb, grass
    float w = fwidth(p.x) + .01, dash = (1. - smoothstep(.12, .12 + w, abs(p.x))) * step(.45, fract(p.z / 5.)), edge = 1. - smoothstep(.08, .08 + w, abs(x + 2.3));
    vec3 road = mix(vec3(.12, .125, .17), vec3(.95, .93, .85), max(dash, edge)); return mix(road, x < 0. ? vec3(.62, .61, .66) : uAccent * .55, smoothstep(-2., -2. + w, x));
  }
  if (id > 1.5) return p.y - uY < 1.25 ? vec3(.3, .18, .1) : uAccent * .75;
  vec2 c = vec2(max(floor(x / uStep), 0.), floor(p.z / uStep)); float k = h1(c + vec2(step(0., p.x) * 57., 9.));
  vec3 wall = mix(uColor, .55 + .4 * cos(6.283 * (k + vec3(0., .33, .62))), .55);
  if (n.y > .5) return wall * .9;
  float along = abs(n.x) > .5 ? p.z : p.x; vec2 g = vec2(along / 1.15, (p.y - uY) / 1.25), f = fract(g); float win = step(.24, f.x) * step(f.x, .76) * step(.26, f.y) * step(f.y, .78) * step(1., g.y);
  win = mix(win, .27, smoothstep(.25, .7, max(fwidth(g.x), fwidth(g.y)))); // far windows blend instead of flickering
  float on = step(.45, h1(floor(g) + c * 17.)); vec3 glass = mix(vec3(.35, .55, .8), vec3(1., .8, .4) * mix(.25, 2.2 * uGlow, on), uNight); return mix(wall * (1. - .82 * uNight), glass, win);
}
vec2 world(vec3 p) {
  if (uKind > 4.5) return city(p);
  if (uKind < .5) return tiles(p); if (uKind < 1.5) return tunnel(p); if (uKind < 2.5) return blobs(p); return gyroid(p);
}
vec3 normal(vec3 p) { vec2 e = vec2(.002, -.002); return normalize(e.xyy * world(p + e.xyy).x + e.yyx * world(p + e.yyx).x + e.yxy * world(p + e.yxy).x + e.xxx * world(p + e.xxx).x); }
float shade(vec3 p, vec3 l) { float s = 1., t = .08; for (int i = 0; i < 22; i++) { float h = world(p + l * t).x; s = min(s, 10. * h / t); t += clamp(h, .05, .9); if (s < .02 || t > 14.) break; } return clamp(s, 0., 1.); }
float occ(vec3 p, vec3 n) { float o = 0., k = 1.; for (int i = 1; i < 6; i++) { float d = .14 * float(i); o += (d - world(p + n * d).x) * k; k *= .6; } return clamp(1. - 1.6 * o, 0., 1.); }
vec3 sky(vec3 rd) { return mix(uSkyLow, uSkyTop, smoothstep(-.25, .6, rd.y)); }
void main() {
  vec2 ndc = gl_FragCoord.xy / uRes * 2. - 1.;
  vec4 v = uProjInv * vec4(ndc, 1., 1.); vec3 rd = normalize((uCamWorld * vec4(normalize(v.xyz / v.w), 0.)).xyz), ro = uCam;
  vec3 col = sky(rd), hit = vec3(0.); float far = 160., t = 0.; bool got = false; float lit = 0.;
  if (uKind > 3.5 && uKind < 4.5) { // grid floor: a plane, solved exactly
    float d = (uY - ro.y) / rd.y; if (d > 0. && d < far) { hit = ro + rd * d; vec2 g = (hit.xz + vec2(0., uT * uSpeed)) / uStep;
      vec2 w = abs(fract(g) - .5) / fwidth(g); float line = 1. - clamp(min(w.x, w.y) - .2, 0., 1.);
      float pulse = step(.93, h1(floor(g) + floor(uT * 1.5)));
      col = mix(uColor, uAccent * uGlow, line) + uAccent * uGlow * .35 * pulse; t = d; got = true; }
  } else {
    for (int i = 0; i < 220; i++) { if (i > 140 && uKind < 4.5) break; vec3 p = ro + rd * t; vec2 h = world(p); if (h.x < .002 * t) { got = true; lit = h.y; break; } t += h.x; if (t > far) break; }
    if (got && uKind > 4.5) for (int i = 0; i < 8; i++) t += world(ro + rd * t).x; // land exactly on the wall: windows need it
    if (got) { hit = ro + rd * t; vec3 n = normal(hit), l = normalize(uLight);
      float dif = clamp(dot(n, l), 0., 1.) * shade(hit + n * .01, l), ao = occ(hit, n), fre = pow(1. - clamp(dot(n, -rd), 0., 1.), 4.);
      vec3 base = mix(uColor, uAccent, lit);
      if (uKind > 4.5) { base = cityColor(hit, n, lit); lit = 0.; fre *= .25; }
      if (uKind > 1.5 && uKind < 2.5) base = uColor + .35 * (.5 + .5 * cos(6.283 * (fre + vec3(0., .33, .67) + uT * .05))); // thin-film tint
      col = base * (.28 * ao + 1.05 * dif) + sky(reflect(rd, n)) * fre * .55 + uAccent * lit * uGlow;
    }
  }
  if (got) col = mix(col, sky(rd), 1. - exp(-uFog * max(0., t - (uKind > 4.5 ? 34. : 12.))));
  gl_FragColor = vec4(col, 1.);
  if (got) { vec4 c = uProj * uView * vec4(hit, 1.); gl_FragDepth = clamp(c.z / c.w * .5 + .5, 0., 1.); } else gl_FragDepth = .99999;
}`;

/** One full-screen quad per backdrop, drawn first. */
export function backdrop(d, lightFrom) {
  const c = x => new T.Color(x), sky = d.sky || [d.skyTop || '#1B1830', d.skyLow || '#3443C4'];
  const u = {
    uRes: {value: new T.Vector2(1, 1)}, uProjInv: {value: new T.Matrix4()}, uCamWorld: {value: new T.Matrix4()}, uProj: {value: new T.Matrix4()}, uView: {value: new T.Matrix4()},
    uCam: {value: new T.Vector3()}, uLight: {value: new T.Vector3(...(d.light || lightFrom || [-9, 15, 18]))}, uT: {value: 0},
    uKind: {value: Math.max(0, KINDS.indexOf(d.kind))}, uSpeed: {value: d.speed ?? 2}, uY: {value: d.y ?? (d.kind === 'tunnel' || d.kind === 'blobs' ? 0 : -6.35)}, uNight: {value: d.night ?? 0}, uRoad: {value: d.road ?? 7}, uZ: {value: d.z ?? -8},
    uStep: {value: d.step ?? ({tiles: 2.4, tunnel: 6, blobs: 2.2, gyroid: 3.2, grid: 2, city: 6})[d.kind] ?? 2.4}, uGlow: {value: d.glow ?? 1.4}, uHeight: {value: d.height ?? ({tiles: 3, tunnel: 9, blobs: 6, city: 9})[d.kind] ?? 3},
    uFog: {value: d.fog ?? .035}, uCount: {value: d.count ?? 6},
    uColor: {value: c(d.color || '#2A2550')}, uAccent: {value: c(d.accent || '#B2DD4C')}, uSkyTop: {value: c(sky[0])}, uSkyLow: {value: c(sky[1] ?? sky[0])},
  };
  const m = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({uniforms: u, vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: FRAG, depthWrite: true, depthTest: true, toneMapped: false}));
  m.frustumCulled = false; m.renderOrder = -100; m.userData.flat = true; m.userData.sdf = d;
  m.onBeforeRender = (r, _s, cam) => {
    const t = r.getRenderTarget(); if (t) u.uRes.value.set(t.width, t.height); else r.getDrawingBufferSize(u.uRes.value);
    u.uProjInv.value.copy(cam.projectionMatrixInverse); u.uCamWorld.value.copy(cam.matrixWorld); u.uProj.value.copy(cam.projectionMatrix); u.uView.value.copy(cam.matrixWorldInverse); u.uCam.value.setFromMatrixPosition(cam.matrixWorld);
  };
  return {mesh: m, pose(t) { const on = t >= (d.at ?? -1e9) && t < (d.until ?? 1e9); m.visible = on; u.uT.value = t - (d.at ?? 0); }};
}
