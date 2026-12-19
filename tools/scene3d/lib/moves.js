// Moves. A move receives the elapsed time and edits the pose o = {x,y,z,rx,ry,rz,sx,sy,sz,visible}.
// enter(o, u, k): u = seconds since it must be in place (negative = on its way in), k = its parameters.
// exit(o, u, k, i): u = seconds since it starts leaving. action(o, u, k): a gesture while on stage.
import {ease, rnd} from '/lib/util.js';
const scale = (o, s) => { o.sx *= s; o.sy *= s; o.sz *= s; };
const thump = u => u < 0 ? 0 : Math.exp(-u * 10) * Math.cos(u * 24);
const arrive = (u, dur) => Math.min(1, Math.max(0, 1 + u / dur)); // 0 -> 1, finished at u = 0
const side = d => ({left: [-1, 0], right: [1, 0], top: [0, 1], bottom: [0, -1]})[d] || [-1, 0];

export const enter = {
  none() {},
  drop(o, u, k) { const d = k.dur ?? .3, h = k.distance ?? 14; if (u < 0) { if (u < -d) o.visible = false; o.y += h * (1 - arrive(u, d) ** 2); o.sy *= 1.06; } else { o.y += Math.abs(Math.sin(u * 13)) * Math.exp(-u * 8) * Math.min(1.1, h * .1) * (k.bounce ?? 1); o.sy *= 1 - .2 * thump(u) * (k.bounce ?? 1); } },
  rise(o, u, k) { o.y -= (k.distance ?? 9) * (1 - (ease[k.ease] || ease.back)(arrive(u, k.dur ?? .36))); },
  pop(o, u, k) { scale(o, Math.max(.001, ease.back(arrive(u, k.dur ?? .24)))); },
  slide(o, u, k) { const [x, y] = side(k.from), q = 1 - (ease[k.ease] || ease.out)(arrive(u, k.dur ?? .4)), d = k.distance ?? 13; o.x += x * d * q; o.y += y * d * q; },
  /** Fast slide that hits its neighbour and settles. */
  snap(o, u, k) { const [x, y] = side(k.from), d = k.distance ?? 12, q = u < 0 ? 1 - arrive(u, k.dur ?? .22) ** 2 : 0, r = u < 0 ? 0 : Math.exp(-u * 12) * Math.sin(u * 30) * .22; o.x += x * (d * q + r); o.y += y * (d * q + r); },
  spin(o, u, k) { const q = ease.out(arrive(u, k.dur ?? .5)); scale(o, Math.max(.001, q)); o.ry += (1 - q) * Math.PI * 2 * (k.turns ?? 1); },
  /** Flies in from the depth towards its place. */
  zoom(o, u, k) { const q = 1 - ease.out(arrive(u, k.dur ?? .5)); o.z -= (k.distance ?? 30) * q; o.y += q * (k.arc ?? 2); },
  float(o, u, k) { const q = 1 - ease.out(arrive(u, k.dur ?? .9)); o.y -= (k.distance ?? 2.5) * q; scale(o, Math.max(.001, 1 - .7 * q)); },
};
export const exit = {
  none(o) { o.visible = false; },
  /** Falls through a trapdoor: straight down, hidden by the floor. */
  trap(o, u) { o.y -= 26 * u * u + u; },
  /** Thrown off: lift up, gravity down, force sideways (away from the centre), spin and tumble while it goes. */
  fall(o, u, k, i) { const s = o.x < 0 ? -1 : 1; o.y += (k.lift ?? 4) * u - (k.gravity ?? 32) * u * u; o.x += s * u * (k.force ?? 4); o.rz -= s * u * (k.spin ?? 3); o.rx -= u * (k.tumble ?? 0); },
  /** Like fall, but every copy breaks away in its own direction. */
  collapse(o, u, k, i) { const a = rnd(i, 1) * 2 - 1, b = rnd(i, 2); const v = Math.max(0, u - b * (k.spread ?? .25)); o.x += a * v * (k.force ?? 6); o.z += b * v * 3; o.y += v * (2 + 3 * b) - 28 * v * v; o.rz += a * v * 4; o.rx += b * v * 3; },
  pop(o, u, k) { scale(o, Math.max(.001, 1 - ease.in(Math.min(1, u / (k.dur ?? .18))))); },
  sink(o, u, k) { o.y -= (k.distance ?? 10) * ease.in(Math.min(1, u / (k.dur ?? .4))); },
  slide(o, u, k) { const [x, y] = side(k.to); o.x += x * 30 * u * u; o.y += y * 30 * u * u; },
  /** Every copy is squeezed into one point (many things become one). */
  compress(o, u, k) { const q = ease.in(Math.min(1, u / (k.dur ?? .26))), p = k.point ?? [0, o.y, o.z]; o.x += (p[0] - o.x) * q; o.y += (p[1] - o.y) * q; o.z += (p[2] - o.z) * q; scale(o, Math.max(.001, 1 - q * q)); },
  zoom(o, u, k) { o.z += 60 * u * u; o.y += 4 * u; },
};
/** Gestures while the object is on stage. */
export const action = {
  shake(o, u, k) { const d = k.dur ?? .6; if (u < d) { const a = (k.amount ?? .12) * (1 - u / d); o.x += Math.sin(u * 55) * a; o.rz += Math.sin(u * 47) * a * .3; } },
  jump(o, u, k) { const d = k.dur ?? .45; if (u < d) o.y += Math.sin(u / d * Math.PI) * (k.amount ?? 1.2); else o.sy *= 1 - .15 * thump(u - d); },
  pulse(o, u, k) { scale(o, 1 + (k.amount ?? .18) * Math.exp(-u * 7) * Math.cos(u * 18)); },
  squash(o, u, k) { o.sy *= 1 - (k.amount ?? .3) * thump(u); },
  /** Hangs and swings, or wobbles in place (higher speed). */
  swing(o, u, k) { o.rz += (k.amount ?? .05) * Math.sin(u * (k.speed ?? 9)) * Math.exp(-u * (k.decay ?? 2.5)); },
  /** Pushed down by a blow and back. */
  recoil(o, u, k) { o.y -= (k.amount ?? .3) * Math.exp(-u * 4) * Math.cos(u * 11); },
  /** Strain that builds up and stops at once, e.g. just before something breaks. */
  tremble(o, u, k, i) { if (u < (k.dur ?? 1)) o.x += (k.amount ?? .07) * Math.min(1, u / (k.ramp ?? .5)) * Math.sin(u * 48 + i * 2); },
  turn(o, u, k) { o.ry += ease.inOut(Math.min(1, u / (k.dur ?? .6))) * Math.PI * 2 * (k.turns ?? 1); },
};
