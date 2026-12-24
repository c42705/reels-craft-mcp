// Builds the world of one segment and draws any frame of it. All times arrive already resolved in seconds.
import * as T from 'three';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import * as util from '/lib/util.js';
import {objects, defaults} from '/lib/objects.js';
import * as moves from '/lib/moves.js';
import {createPost} from '/lib/post.js';
import {backdrop} from '/lib/sdf.js';
import {swarm, beam} from '/lib/fx.js';
import * as physics from '/lib/physics.js';
import {word3d, loadFont, fontsOf} from '/lib/type3d.js';
import {vehicle, pump, tank, roadsign} from '/lib/vehicles.js';
const {at, box, group, keyed, label, lerp, lerp3, mat, mesh, prog, ease, rnd, inkOn} = util;
const RAD = Math.PI / 180;

export async function createStage(job) {
  const registry = {objects: {...objects, word3d, vehicle, pump, tank, roadsign}, enter: {...moves.enter}, exit: {...moves.exit}, action: {...moves.action}};
  if (job.module) { // project-specific pieces: export default function (kit) { kit.object('name', fn); kit.move('enter', 'name', fn) }
    const extra = await import('/project/' + job.module);
    await extra.default({T, ...util, object: (n, f) => { registry.objects[n] = f; }, move: (kind, n, f) => { registry[kind][n] = f; }});
  }
  for (const f of job.fonts || []) document.fonts.add(await new FontFace(f.family, `url("/project/${f.file}")`, {weight: String(f.weight || '100 900')}).load());
  await Promise.all(['900 40px Inter', '700 40px Inter', '700 40px "Space Grotesk"'].map(f => document.fonts.load(f).catch(() => 0)));
  const r = new T.WebGLRenderer({antialias: true, alpha: true, preserveDrawingBuffer: true});
  r.setPixelRatio(job.scale); r.setSize(job.width, job.height); document.body.append(r.domElement);
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.setClearColor(0, 0);
  const env = new T.PMREMGenerator(r).fromScene(new RoomEnvironment(), .04).texture;
  let world = null, post = null; const last = {}, probe = document.createElement('canvas'); probe.width = probe.height = 8; const px = probe.getContext('2d', {willReadFrequently: true});
  const mean = () => { px.clearRect(0, 0, 8, 8); px.drawImage(r.domElement, 0, 0, 8, 8); const d = px.getImageData(0, 0, 8, 8).data, m = [0, 0, 0]; for (let i = 0; i < d.length; i += 4) { m[0] += d[i]; m[1] += d[i + 1]; m[2] += d[i + 2]; } return m.map(v => v / 64); };
  return {
    async load(spec) { if (world) world.dispose(); for (const k in last) delete last[k]; if ((spec.objects || []).some(o => o.physics)) await physics.init(); await Promise.all(fontsOf(spec).map(loadFont)); world = buildWorld(spec, job, registry, env); },
    async frame(f, pass) {
      const t = f / job.fps; await world.pose(t, f); world.show(pass);
      if (world.post && pass !== 'presenter') {
        // Some graphics drivers now and then return a frame with a colour channel missing: draw it again.
        for (let n = 0; n < 3; n++) { (post = post || createPost(r, job)).render(world.scene, world.camera, world.post, t, f, pass); const m = mean();
          const bad = pass !== 'front' && last[pass] && m.some((v, k) => last[pass][k] > 24 && v < last[pass][k] * .45 && m[(k + 1) % 3] > last[pass][(k + 1) % 3] * .6);
          if (!bad || n === 2) { last[pass] = m; break; } }
      } else r.render(world.scene, world.camera);
      return r.domElement.toDataURL(pass === 'single' || pass === 'back' ? 'image/jpeg' : 'image/png', .96);
    },
  };
}

const images = new Map();
function loadImage(url) {
  if (!images.has(url)) { images.set(url, new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error('No se pudo leer ' + url)); i.src = url; })); if (images.size > 24) images.delete(images.keys().next().value); }
  return images.get(url);
}

function buildWorld(spec, job, registry, env) {
  const scene = new T.Scene(), textures = [], st = spec.stage || {}, W = job.width / 200, H = job.height / 200;
  const url = p => '/project/' + p.split('/').map(encodeURIComponent).join('/');
  const tag = (o, pass) => { o.traverse(n => { if (n.isMesh || n.isPoints) { n.userData.pass = pass; for (const x of [n.material].flat()) x.userData.dw ??= x.depthWrite; if (!n.userData.flat) n.castShadow = n.receiveShadow = true; } }); scene.add(o); return o; };
  const sequence = (dir, fps, t0) => {
    const files = job.media[dir] || [], texture = new T.Texture(); texture.colorSpace = T.SRGBColorSpace; texture.generateMipmaps = false; texture.minFilter = T.LinearFilter; textures.push(texture);
    return {texture, tick: async t => { if (!files.length) return; const i = Math.max(0, Math.floor((t - t0) * fps + 1e-6)) % files.length; texture.image = await loadImage(url(dir + '/' + files[i])); texture.needsUpdate = true; }};
  };
  // --- light and camera
  scene.environment = env;
  const L = st.light || {}, key = new T.DirectionalLight(L.color || '#fff1dc', 2), rim = new T.DirectionalLight(L.rim || '#8f7bff', L.rimPower ?? 1);
  key.position.set(...(L.from || [-9, 15, 18])); rim.position.set(...(L.rimFrom || [12, 4, 6])); key.castShadow = true;
  const sm = job.scale < .6 ? 1024 : 2048; key.shadow.mapSize.set(sm, sm); key.shadow.radius = L.softness ?? 6; key.shadow.bias = -.0006;
  Object.assign(key.shadow.camera, {left: -15, right: 15, top: 16, bottom: -16, near: 1, far: 70}); scene.add(key, rim);
  const cs = spec.camera || {}, fov = cs.fov ?? 30, dist = H / Math.tan(fov * RAD / 2), camera = new T.PerspectiveCamera(fov, job.width / job.height, .5, 200);
  const camKeys = (cs.keys || []).map(k => ({at: k.at, ease: k.ease ?? .8, value: [k.pos ? [k.pos[0], k.pos[1], k.pos[2] ?? dist] : [0, 0, dist], k.look || [0, 0, 0]]})), sway = {x: .6, y: .2, z: 0, speed: .5, ...(cs.sway || {})};
  const lamps = (spec.lamps || []).map(l => { const p = new T.PointLight(l.color || '#ffffff', 0, l.reach ?? 16, 1.6); p.position.set(...(l.pos || [0, 0, 5])); scene.add(p); return {p, keys: (l.keys || [{at: 0, value: 40}])}; });
  // --- ambience
  const acts = spec.acts?.length ? spec.acts : [{at: 0}], A = k => acts.map(a => ({at: a.at, ease: a.ease ?? .3, curve: a.curve, value: a[k]}));
  const col = (k, d) => { let last = d; return A(k).map(a => ({...a, value: new T.Color(last = a.value ?? last)})); }, num = (k, d) => { let last = d; return A(k).map(a => ({...a, value: last = a.value ?? last})); };
  const wallC = col('wall', '#E9E2D2'), floorC = col('floor', '#E2D3B8'), power = num('light', 1), mixC = (a, b, k) => a.clone().lerp(b, k);
  const wallZ = st.wallZ ?? -5; let wall = null, floors = [];
  if (st.wall !== false) { wall = tag(at(mesh(new T.PlaneGeometry(90, 90), mat('#fff', 'paper')), 0, 0, wallZ), 'back'); wall.castShadow = false; if (st.pattern) scene.add(tag(pattern(st, wallZ, textures), 'back')); }
  const F = st.floor === false ? null : {y: -6.35, front: 5.6, back: .4, height: 8, width: 40, finish: 'matte', ...(st.floor || {})};
  if (F?.finish === 'shadow') { const m = mesh(new T.PlaneGeometry(60, 40), new T.ShadowMaterial({opacity: F.opacity ?? .32, depthWrite: false})); m.rotation.x = -Math.PI / 2; m.position.set(0, F.y + .12, -6); tag(m, 'back'); m.castShadow = false; } // invisible ground: only the shadows show, over an sdf world
  else if (F) { const part = (z0, z1, pass, r_) => { const m = box(F.width, F.height, z1 - z0, mat('#fff', F.finish), r_); m.position.set(0, F.y - F.height / 2, (z0 + z1) / 2); floors.push(tag(m, pass)); };
    part(-F.back, 0, 'back', .02); part(0, F.front, 'front', .2); } // split at the presenter's plane so layers composite correctly
  // --- presenter card
  const P = spec.presenter; let me = null, seq = null;
  if (P?.frames) {
    const files = job.media[P.frames] || []; seq = sequence(P.frames, job.fps, 0);
    const m = new T.MeshBasicMaterial({map: seq.texture, transparent: true, alphaTest: .04, toneMapped: false, color: new T.Color(...(P.tint || [1, 1, 1]))});
    me = mesh(new T.PlaneGeometry(W * 2, H * 2), m); me.userData.flat = true; me.renderOrder = 6; tag(me, 'presenter');
    if (spec.post) Object.assign(m, {blendSrc: T.SrcAlphaFactor, blendDst: T.OneMinusSrcAlphaFactor, blendSrcAlpha: T.ZeroFactor, blendDstAlpha: T.OneMinusSrcAlphaFactor}); // marks her pixels so the grade leaves them alone
    if (P.shadow !== false) { me.castShadow = true; me.customDepthMaterial = new T.MeshDepthMaterial({depthPacking: T.RGBADepthPacking, map: seq.texture, alphaTest: .5}); }
    seq.files = files;
  }
  const poses = (P?.poses?.length ? P.poses : [{at: 0}]).map(k => ({at: k.at, ease: k.ease ?? .35, curve: k.curve, value: [k.x ?? 0, k.y ?? 0, k.scale ?? 1, k.tilt ?? 0]}));
  // --- words on the wall
  const ws = spec.words?.style || {}, words = (spec.words?.pages || []).map(p => {
    const act = acts.filter(a => p.at >= a.at - .01).at(-1) || acts[0], bg = wallC[acts.indexOf(act)].value;
    const c = p.color || act.text || ws.color || inkOn(bg), m = label(p.lines, ws.width ?? W * 1.88, ws.height ?? 3.4, {color: c, font: ws.font, weight: ws.weight ?? 900, size: p.size ?? ws.size, leading: p.leading ?? ws.leading, align: ws.align, tracking: ws.tracking, stroke: ws.stroke, strokeWidth: ws.strokeWidth});
    m.renderOrder = 5; tag(m, ws.front ? 'front' : 'back'); if (ws.front) m.renderOrder = 12; return {m, ...p};
  });
  // --- objects
  const items = (spec.objects || []).map(o => {
    const build = registry.objects[o.type]; if (!build) throw new Error(`Objeto desconocido: ${o.type}`);
    const raw = o.params || {}, p = {...defaults, ...raw, at0: raw.at0 ?? o.enter?.at ?? 0}, made = build(p, {T, ...util, sequence}), q = made.isObject3D ? {object: made} : made;
    const b = new T.Box3().setFromObject(q.object), s = new T.Vector3(), center = new T.Vector3(); b.getSize(s); b.getCenter(center); const holder = group(q.object);
    const base = q.centered === false || !isFinite(b.min.y) ? 0 : b.min.y, mats = []; q.object.traverse(n => { if (n.isMesh && n.material.isMeshStandardMaterial) mats.push({m: n.material, main: n.material.color.equals(new T.Color(p.color)), c: n.material.color.clone()}); });
    const pass = o.layer || ((o.pos?.[2] ?? 3) > 0 ? 'front' : 'back'); tag(holder, pass);
    const trs = {}; for (const [k, v] of Object.entries(o.tracks || {})) trs[k] = v.map(e => ({at: e.at, ease: e.ease ?? .4, curve: e.curve, value: k === 'color' ? new T.Color(e.value) : e.value}));
    let hole = null; if (F && o.exit?.move === 'trap' && o.on !== 'free' && o.exit.hole !== false) { const [hw, hd] = o.exit.hole || [Math.max(1.5, s.x * 1.3), Math.max(1.6, s.z * 1.8)]; hole = mesh(new T.PlaneGeometry(hw, hd), new T.MeshBasicMaterial({color: '#0B0918'})); hole.rotation.x = -Math.PI / 2; hole.userData.flat = true; tag(hole, pass); }
    const timed = []; q.object.traverse(n => { if (n.userData.from !== undefined) timed.push(n); });
    return {o, q, holder, base, mats, trs, hole, size: s, center, timed};
  });
  // --- new looks: raymarched backdrops, GPU swarms, light beams, rigid-body physics
  const side = z => z > 0 ? 'front' : 'back';
  const backs = (spec.sdf || []).map(d => { const b = backdrop(d, L.from); tag(b.mesh, 'back'); return b; });
  const swarms = (spec.swarms || []).map(x => { const w = swarm(x, job.height * job.scale / 2); tag(w.mesh, x.layer || side((x.pos || x.to || [0, 0, 2])[2])); return w; });
  const beams = (spec.beams || []).map(x => { const w = beam(x); tag(w.mesh, x.layer || 'front'); return w; });
  // Where the presenter's card is at time t (poses and slow push; gestures are left out), for the physics.
  const cardAt = t => { const [x, y, s] = keyed(poses, t, lerp3), last = poses.filter(k => t >= k.at).at(-1) || poses[0], prev = poses[poses.indexOf(last) - 1], slow = k => (P?.drift ?? 0) * Math.min(6, Math.max(0, t - k.at));
    return {x, y, s: s + slow(last) + (prev && last.ease ? slow(prev) * (1 - (ease[last.curve] || ease.out)(prog(t, last.at, last.ease))) : 0)}; };
  const body = me && P.collide && P.profile ? {...P.profile, ...(typeof P.collide === 'object' ? P.collide : {}), fps: job.fps, W, H, at: cardAt} : null;
  const sim = physics.simulation(items, spec.physics || {}, F?.y, st.wall === false ? -40 : wallZ, body);
  const bits = (spec.particles || []).flatMap((p, g) => Array.from({length: p.count ?? 36}, (_, i) => { const c = p.colors || ['#B2DD4C', '#FFFBF0'], z = (p.size ?? .1) * (.6 + rnd(g, i, 3)); const m = tag(mesh(p.shape === 'square' ? new T.BoxGeometry(z * 1.8, z * 1.8, z * .5) : new T.IcosahedronGeometry(z, 1), mat(c[i % c.length])), (p.pos?.[2] ?? 4) > 0 ? 'front' : 'back'); return {m, p, a: rnd(p.seed ?? 0, i, 1) * 6.283, v: (p.speed ?? 10) * (.4 + .7 * rnd(p.seed ?? 0, i, 2)), i}; }));

  const passes = (pass) => { if (me && spec.post) me.material.blending = pass === 'single' ? T.CustomBlending : T.NormalBlending; scene.traverse(n => { if (n.isMesh || n.isPoints) { const on = pass === 'single' || n.userData.pass === pass; for (const x of [n.material].flat()) { x.colorWrite = on; x.depthWrite = on && x.userData.dw; } } }); };
  const val = (it, k, t, d) => it.trs[k] ? keyed(it.trs[k], t, lerp, d) : d;

  async function pose(t, f) {
    const wait = [], lit = keyed(power, t, lerp, 1); key.intensity = (L.power ?? 2) * lit; scene.environmentIntensity = (L.ambient ?? .42) * (.4 + .6 * lit);
    const wc = keyed(wallC, t, mixC); if (wall) wall.material.color.copy(wc); else scene.background = null; floors.forEach(m => m.material.color.copy(keyed(floorC, t, mixC)));
    if (st.fog) scene.fog = new T.Fog(wc, dist + (st.fog.near ?? 2), dist + (st.fog.far ?? 24));
    const shake = (spec.impacts || []).reduce((a, [h, k]) => a + (t > h && t < h + 1 ? k * Math.exp(-(t - h) * 9) * Math.sin((t - h) * 70) : 0), 0);
    const [cp, cl] = keyed(camKeys, t, (a, b, k) => [lerp3(a[0], b[0], k), lerp3(a[1], b[1], k)], [[0, 0, dist - .4], [0, 0, 0]]);
    camera.position.set(cp[0] + Math.sin(t * sway.speed) * sway.x, cp[1] + Math.sin(t * sway.speed * .73) * sway.y + shake, cp[2] - Math.sin(t * sway.speed * .56) * sway.z); camera.lookAt(cl[0], cl[1] + shake * .6, cl[2]);
    if (me) { const n = seq.files.length; me.visible = n > 0; if (n) { seq.texture.image = await loadImage(url(P.frames + '/' + seq.files[Math.min(f, n - 1)])); seq.texture.needsUpdate = true; } const [x, y, s, r] = keyed(poses, t, lerp3); const last = poses.filter(k => t >= k.at).at(-1) || poses[0], o = {x, y, z: 0, rx: 0, ry: 0, rz: r * RAD, sx: 1, sy: 1, sz: 1}; for (const a of P.actions || []) if (t >= a.at) registry.action[a.move](o, t - a.at, a, 0);
      // The slow push restarts with each pose; an eased pose also eases out of what the previous one had gained.
      const slow = k => (P.drift ?? 0) * Math.min(6, Math.max(0, t - k.at)), prev = poses[poses.indexOf(last) - 1];
      const z = s + slow(last) + (prev && last.ease ? slow(prev) * (1 - (ease[last.curve] || ease.out)(prog(t, last.at, last.ease))) : 0); me.position.set(o.x, o.y, 0); me.scale.set(z * o.sx, z * o.sy, 1); me.rotation.set(o.rx, o.ry, o.rz); }
    for (const {p, keys} of lamps) p.intensity = keyed(keys, t, lerp, 0);
    words.forEach(({m, at: s, until, ...page}) => { m.visible = t >= s - .03 && t < until - .03; const u = prog(t, s - .03, .18), b = ease.back(u), an = ws.anim ?? 'pop'; m.scale.setScalar(an === 'pop' ? .84 + .16 * b : 1); m.position.set((ws.x ?? 0) + (an === 'slide' ? (1 - ease.out(u)) * -2 : 0), (page.y ?? ws.y ?? 6.3) + (an === 'rise' ? (1 - ease.out(u)) * -1 : 0), ws.z ?? (ws.front ? 1 : -.05)); m.material.opacity = an === 'pop' || an === 'none' ? 1 : u; });
    for (const it of items) {
      const {o, q, holder, base} = it, e = o.enter || {at: -1e9, move: 'none'}, x = o.exit, lead = e.move === 'none' ? 0 : (e.dur ?? 1);
      holder.visible = t >= e.at - lead && (!x || t < x.at + (x.hold ?? 1.2)); if (it.hole) { const k = x ? ease.out(prog(t, x.at - .12, .14)) * (1 - prog(t, x.at + .45, .18)) : 0; it.hole.visible = k > .01; it.hole.position.set(o.pos[0], F.y + .012, o.pos[2]); it.hole.scale.set(1, k || .001, 1); }
      if (!holder.visible) continue;
      const s = (o.scale ?? 1) * val(it, 'scale', t, 1), pos = o.pos || [0, 0, 3], rot = o.rot || [0, 0, 0], ground = o.on === 'free' || !F ? 0 : F.y - base * s;
      const v = {x: val(it, 'x', t, pos[0]), y: ground + val(it, 'y', t, pos[1]), z: val(it, 'z', t, pos[2]), rx: val(it, 'rx', t, rot[0]) * RAD, ry: val(it, 'ry', t, rot[1]) * RAD, rz: val(it, 'rz', t, rot[2]) * RAD, sx: s, sy: s, sz: s, visible: true};
      if (o.idle) { const d = o.idle, w = d.speed ?? 1.3, h = d.phase ?? o.index ?? 0, q_ = d.hop ? Math.abs(Math.sin(t * w + h)) : Math.sin(t * w * 1.3 + h * 2); v.x += (d.x ?? 0) * Math.sin(t * w + h); v.y += (d.y ?? 0) * q_; v.ry += (d.ry ?? 0) * Math.sin(t * w + h); v.rz += (d.rz ?? 0) * Math.sin(t * w + h); }
      for (const n of it.timed) n.visible = t >= n.userData.from && t < n.userData.until;
      if (e.move !== 'none') registry.enter[e.move](v, t - e.at, e, o.index ?? 0); for (const a of o.actions || []) if (t >= a.at) registry.action[a.move](v, t - a.at, a, o.index ?? 0); if (x && t >= x.at) registry.exit[x.move](v, t - x.at, x, o.index ?? 0);
      holder.visible = v.visible; holder.position.set(v.x, v.y, v.z); holder.rotation.set(v.rx, v.ry, v.rz); holder.scale.set(v.sx, v.sy, v.sz);
      if (q.tick) wait.push(q.tick(t)); for (const [k, fn] of Object.entries(q.set || {})) if (it.trs[k]) fn(keyed(it.trs[k], t, lerp), t); else if (o.params?.[k] !== undefined) fn(o.params[k], t);
      const glow = val(it, 'glow', t, o.params?.glow ?? 0), tint = it.trs.color && keyed(it.trs.color, t, mixC); for (const a of it.mats) { if (tint && a.main) a.m.color.copy(tint); if (a.main) { a.m.emissive.copy(a.m.color); a.m.emissiveIntensity = glow; } }
    }
    for (const {m, p, a, v, i} of bits) {
      if (p.move === 'settle') { // falls slowly and stays lying there: dust, snow
        const land = p.at + rnd(p.seed ?? 0, i, 4) * (p.dur ?? 1), c = p.pos || [0, 0, 4]; m.visible = t > land - .3 && t < (p.until ?? 1e9); m.position.set(c[0] + (rnd(p.seed ?? 0, i, 5) - .5) * (p.width ?? 6), c[1] + Math.max(0, land - t) * 1.6, c[2] + (rnd(p.seed ?? 0, i, 6) - .5) * .8); continue;
      }
      const u = t - p.at, d = p.dur ?? 1.1, c = p.pos || [0, 0, 4]; m.visible = u > 0 && u < d; m.position.set(c[0] + Math.cos(a) * v * u, c[1] + Math.abs(Math.sin(a)) * v * u - (p.gravity ?? 9) * u * u, c[2] + Math.sin(a * 3) * u * 2); m.rotation.set(u * 5 + i, u * 7, 0); m.scale.setScalar(Math.max(.001, 1 - ease.in(prog(u, d * .6, d * .4)))); }
    for (const x of [...backs, ...swarms, ...beams]) x.pose(t);
    if (sim) sim.place(t);
    await Promise.all(wait);
  }
  return {scene, camera, pose, post: spec.post, show: pass => passes(pass), dispose() { sim?.dispose(); scene.traverse(n => { if (n.isMesh || n.isPoints) { n.geometry.dispose(); for (const x of [n.material].flat()) { x.map?.dispose(); x.dispose(); } n.customDepthMaterial?.dispose(); } }); key.shadow.map?.dispose(); textures.forEach(x => x.dispose()); }};
}

/** Repeating wall pattern: dots | grid | stripes. */
function pattern(st, z, textures) {
  const o = typeof st.pattern === 'string' ? {type: st.pattern} : st.pattern, c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'); x.fillStyle = x.strokeStyle = o.color || '#000000'; x.lineWidth = 5;
  if (o.type === 'dots') { x.beginPath(); x.arc(64, 64, 11, 0, 7); x.fill(); } else if (o.type === 'grid') x.strokeRect(0, 0, 128, 128); else x.fillRect(0, 0, 128, 44);
  const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(60 / (o.step ?? 1.6), 60 / (o.step ?? 1.6)); t.anisotropy = 8; textures.push(t);
  const m = mesh(new T.PlaneGeometry(60, 60), new T.MeshBasicMaterial({map: t, transparent: true, opacity: o.opacity ?? .12, depthWrite: false})); m.userData.flat = true; m.position.z = z + .02; m.rotation.z = (o.angle ?? 0) * RAD; m.renderOrder = 1; return m;
}
