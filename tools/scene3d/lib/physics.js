// Real rigid-body physics (Rapier): objects with "physics" fall, bounce, pile up and get pushed.
// object.physics = {drop, velocity, spin, bounce, friction, density, shape: box | ball}; it appears at enter.at.
// spec.physics = {gravity, ground, walls, kicks: [{at, pos, strength, radius, up}]}
// The simulation always starts at the first spawn and steps at a fixed rate, so a frame is the same in every segment.
import RAPIER from '/rapier/dist/rapier.mjs';

let ready = null;
export const init = () => (ready = ready || RAPIER.init());
const RATE = 240;

export function simulation(items, cfg, floorY, wallZ, person = null) {
  const bodies = items.filter(it => it.o.physics);
  if (!bodies.length) return null;
  const g = cfg.gravity ?? 32, ground = cfg.ground ?? floorY ?? -6.35, kicks = [...(cfg.kicks || [])].sort((a, b) => a.at - b.at);
  const spawn = it => it.o.enter?.at ?? 0, t0 = Math.min(...bodies.map(spawn));
  let world, clock, made, kicked, cols = [];
  // The presenter as a solid: one tall kinematic box per column of her outline, moved every step to the top of that column.
  const COL = 15, place = t => {
    if (!person) return; const n = person.columns, i = Math.min(person.tops.length - 1, Math.max(0, Math.round(t * person.fps / person.every))), top = person.tops[i], c = person.at(t);
    cols.forEach((b, k) => { const empty = top[k] >= .999, x = c.x + (-person.W + (k + .5) * 2 * person.W / n) * c.s, y = c.y + (person.H - top[k] * 2 * person.H) * c.s - COL;
      b.setNextKinematicTranslation({x, y: empty ? -300 : y, z: person.z ?? 0}); });
  };
  function reset() {
    world?.free(); world = new RAPIER.World({x: 0, y: -g, z: 0}); world.timestep = 1 / RATE; clock = t0; made = new Map(); kicked = 0;
    world.createCollider(RAPIER.ColliderDesc.cuboid(80, 1, 80).setTranslation(0, ground - 1, 0).setFriction(.8));
    if (cfg.walls !== false) { const w = cfg.width ?? 9.5, z = cfg.back ?? (wallZ ?? -5); // invisible sides and back keep the pile in frame
      for (const s of [-1, 1]) world.createCollider(RAPIER.ColliderDesc.cuboid(1, 40, 80).setTranslation(s * (w + 1), ground + 40, 0));
      world.createCollider(RAPIER.ColliderDesc.cuboid(80, 40, 1).setTranslation(0, ground + 40, z - 1));
      if (cfg.front !== undefined) world.createCollider(RAPIER.ColliderDesc.cuboid(80, 40, 1).setTranslation(0, ground + 40, cfg.front + 1)); }
    cols = [];
    if (person) { const s0 = person.at(t0).s, hw = person.W / person.columns * s0 * .92;
      for (let k = 0; k < person.columns; k++) { const b = world.createRigidBody(RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(0, -300, 0));
        world.createCollider(RAPIER.ColliderDesc.cuboid(hw, COL, (person.depth ?? 2.4) / 2).setFriction(.5).setRestitution(.2), b); cols.push(b); }
      place(t0); for (const b of cols) b.setTranslation(b.nextTranslation(), false); }
  }
  function add(it) {
    const p = it.o.physics, s = it.o.scale ?? 1, pos = it.o.pos || [0, 0, 3], rot = (it.o.rot || [0, 0, 0]).map(d => d * Math.PI / 180), half = it.size.clone().multiplyScalar(s / 2);
    const q = quat(rot), b = world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(pos[0], ground + (p.drop ?? 10) + half.y + (pos[1] || 0), pos[2]).setRotation(q)
      .setLinvel(...(p.velocity || [0, 0, 0])).setAngvel({x: (p.spin?.[0] ?? 0) * Math.PI / 180, y: (p.spin?.[1] ?? 0) * Math.PI / 180, z: (p.spin?.[2] ?? 0) * Math.PI / 180}).setCcdEnabled(true));
    const shape = p.shape === 'ball' ? RAPIER.ColliderDesc.ball(Math.max(half.x, half.y, half.z)) : RAPIER.ColliderDesc.roundCuboid(Math.max(.02, half.x - .06), Math.max(.02, half.y - .06), Math.max(.02, half.z - .06), .06);
    world.createCollider(shape.setRestitution(p.bounce ?? .25).setFriction(p.friction ?? .7).setDensity(p.density ?? 1), b);
    made.set(it, b);
  }
  function advance(t) {
    if (!world || t < clock - 1e-6) reset();
    while (clock < t - 1e-9) {
      for (const it of bodies) if (!made.has(it) && spawn(it) <= clock + 1e-9) add(it);
      while (kicked < kicks.length && kicks[kicked].at <= clock + 1e-9) { const k = kicks[kicked++], c = k.pos || [0, ground, 3];
        for (const b of made.values()) { const p = b.translation(), d = [p.x - c[0], p.y - c[1], p.z - c[2]], l = Math.hypot(...d) || 1, f = (k.strength ?? 30) * Math.max(0, 1 - l / (k.radius ?? 10)) * b.mass();
          b.applyImpulse({x: d[0] / l * f, y: (d[1] / l + (k.up ?? .8)) * f, z: d[2] / l * f}, true); } }
      place(clock + 1 / RATE); world.step(); clock += 1 / RATE;
    }
    for (const it of bodies) if (!made.has(it) && spawn(it) <= t + 1e-9) add(it);
  }
  return {
    /** Places every physical object for time t; returns the set it moved. */
    place(t) {
      advance(t);
      for (const it of bodies) {
        const b = made.get(it), gone = it.o.exit && t >= it.o.exit.at + (it.o.exit.hold ?? 0); it.holder.visible = !!b && !gone; if (!b || gone) continue;
        const p = b.translation(), r = b.rotation(), s = it.o.scale ?? 1;
        it.holder.quaternion.set(r.x, r.y, r.z, r.w); it.holder.scale.setScalar(s);
        const c = it.center.clone().multiplyScalar(s).applyQuaternion(it.holder.quaternion); it.holder.position.set(p.x - c.x, p.y - c.y, p.z - c.z);
      }
      return new Set(bodies);
    },
    dispose() { world?.free(); world = null; },
  };
}

function quat([x, y, z]) {
  const c = [Math.cos(x / 2), Math.cos(y / 2), Math.cos(z / 2)], s = [Math.sin(x / 2), Math.sin(y / 2), Math.sin(z / 2)];
  return {x: s[0] * c[1] * c[2] + c[0] * s[1] * s[2], y: c[0] * s[1] * c[2] - s[0] * c[1] * s[2], z: c[0] * c[1] * s[2] + s[0] * s[1] * c[2], w: c[0] * c[1] * c[2] - s[0] * s[1] * s[2]};
}
