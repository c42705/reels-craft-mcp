// Cinematic finish over the drawn frame: colour grade (ACES), depth of field, bloom, chromatic split, glitch, vignette, grain.
// spec.post = {tone, exposure, saturation, contrast, warmth, bloom: {strength, radius, threshold}, dof: {focus, aperture},
//              grain, vignette, chroma, keys: [{at, ease, curve, <any number above>}], hits: [{at, dur, chroma, bloom, glitch, exposure}]}
// In the flat preview the presenter keeps her own colours: her pixels are marked with alpha 0 and the grade skips them.
import * as T from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {Pass, FullScreenQuad} from 'three/addons/postprocessing/Pass.js';
import {keyed, lerp} from '/lib/util.js';

const VS = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';

const DOF = `
uniform sampler2D tColor, tDepth; uniform float focus, aperture, near, far, maxPx; uniform vec2 texel; varying vec2 vUv;
float dist(vec2 uv) { float d = texture2D(tDepth, uv).x; return near * far / (far - d * (far - near)); }
float coc(float z) { return clamp(aperture * abs(z - focus) / max(z, .001), 0., 1.) * maxPx; }
void main() {
  vec4 c0 = texture2D(tColor, vUv); float r0 = coc(dist(vUv));
  vec3 acc = c0.rgb; float w = 1.;
  for (int i = 1; i < 40; i++) {
    float k = float(i), r = sqrt(k / 40.) * maxPx, a = k * 2.39996;
    vec2 uv = vUv + vec2(cos(a), sin(a)) * r * texel;
    float rs = coc(dist(uv));
    // a sharp pixel only takes samples whose own blur reaches it: foreground never smears onto the subject
    float ww = smoothstep(r - 1.5, r + .5, min(r0, rs) + .001 * rs);
    acc += texture2D(tColor, uv).rgb * ww; w += ww;
  }
  gl_FragColor = vec4(acc / w, c0.a);
}`;

const GRADE = `
uniform sampler2D tDiffuse; uniform float exposure, saturation, contrast, warmth, tone, keepPresenter; varying vec2 vUv;
vec3 aces(vec3 x) { return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
void main() {
  vec4 c = texture2D(tDiffuse, vUv); c.a = min(c.a, 1.); vec3 g = c.rgb * exposure;
  if (tone > .5) g = aces(g);
  float l = dot(g, vec3(.2126, .7152, .0722)); g = mix(vec3(l), g, saturation);
  g = .18 * pow(max(g, 0.) / .18, vec3(contrast)); g *= vec3(1. + warmth * .07, 1., 1. - warmth * .07);
  float person = keepPresenter * (1. - c.a);
  gl_FragColor = vec4(mix(g, c.rgb, person), c.a);
}`;

const FINISH = `
uniform sampler2D tDiffuse; uniform float grain, vignette, chroma, glitch, frame, aspect; varying vec2 vUv;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
  vec2 uv = vUv;
  if (glitch > 0.) { // horizontal slices jump sideways for a few frames
    float band = floor(uv.y * 26.), on = step(1. - glitch * .55, h(vec2(band, floor(frame / 2.))));
    uv.x += on * (h(vec2(band, frame)) - .5) * .12 * glitch;
  }
  vec2 d = uv - .5; float r = length(d * vec2(aspect, 1.));
  vec2 s = d * chroma * (1. + 3. * r);
  vec3 c = vec3(texture2D(tDiffuse, uv + s).r, texture2D(tDiffuse, uv).g, texture2D(tDiffuse, uv - s).b);
  c *= 1. - vignette * smoothstep(.35, 1.05, r);
  c += (h(vUv * 917. + frame * .137) - .5) * grain;
  gl_FragColor = vec4(c, 1.);
}`;

class DofPass extends Pass {
  constructor(camera, scale) {
    super();
    this.camera = camera;
    this.u = {tColor: {value: null}, tDepth: {value: null}, focus: {value: 30}, aperture: {value: 0}, near: {value: camera.near}, far: {value: camera.far}, maxPx: {value: 18 * scale}, texel: {value: new T.Vector2()}};
    this.quad = new FullScreenQuad(new T.ShaderMaterial({uniforms: this.u, vertexShader: VS, fragmentShader: DOF}));
  }
  render(r, write, read) {
    this.u.tColor.value = read.texture; this.u.tDepth.value = read.depthTexture; this.u.texel.value.set(1 / read.width, 1 / read.height);
    r.setRenderTarget(this.renderToScreen ? null : write); this.quad.render(r);
  }
}

class ShaderStep extends Pass {
  constructor(fragmentShader, uniforms, swap = true) { super(); this.u = {tDiffuse: {value: null}, ...uniforms}; this.needsSwap = swap; this.quad = new FullScreenQuad(new T.ShaderMaterial({uniforms: this.u, vertexShader: VS, fragmentShader})); }
  render(r, write, read) { this.u.tDiffuse.value = read.texture; r.setRenderTarget(this.renderToScreen ? null : write); this.quad.render(r); }
}

const BASE = {tone: 'aces', exposure: 1.18, saturation: 1.06, contrast: 1.04, warmth: 0, grain: .028, vignette: .22, chroma: 0, glitch: 0, focus: null, aperture: 0, bloom: .5, bloomRadius: .45, bloomThreshold: .9};
const NUMBERS = ['exposure', 'saturation', 'contrast', 'warmth', 'grain', 'vignette', 'chroma', 'glitch', 'focus', 'aperture', 'bloom'];

/** Settings of spec.post at time t: base values, keyframed ones (each number blends on its own) and short hits on top. */
export function settings(post, t) {
  const b = {...BASE, ...post, ...(post.dof ? {focus: post.dof.focus ?? null, aperture: post.dof.aperture ?? .6} : {})};
  if (post.bloom && typeof post.bloom === 'object') Object.assign(b, {bloom: post.bloom.strength ?? BASE.bloom, bloomRadius: post.bloom.radius ?? BASE.bloomRadius, bloomThreshold: post.bloom.threshold ?? BASE.bloomThreshold});
  if (post.bloom === false) b.bloom = 0;
  for (const k of NUMBERS) {
    const rows = (post.keys || []).filter(r => r[k] !== undefined).map(r => ({at: r.at, ease: r.ease ?? .4, curve: r.curve, value: r[k]}));
    if (rows.length) b[k] = keyed([{at: -1e9, value: b[k] ?? 0}, ...rows], t, lerp);
  }
  for (const h of post.hits || []) {
    const u = t - h.at, d = h.dur ?? .35; if (u < 0 || u > d * 3) continue;
    const k = Math.exp(-u / d * 2.2);
    for (const n of ['chroma', 'glitch', 'bloom', 'exposure', 'vignette']) if (h[n] !== undefined) b[n] = (b[n] ?? 0) + h[n] * k;
  }
  return b;
}

export function createPost(r, job) {
  const w = job.width, h = job.height, make = () => {
    const rt = new T.WebGLRenderTarget(w * job.scale, h * job.scale, {type: T.HalfFloatType, samples: 4});
    rt.depthTexture = new T.DepthTexture(w * job.scale, h * job.scale); rt.depthTexture.type = T.UnsignedIntType;
    const c = new EffectComposer(r, rt); c.setPixelRatio(job.scale); c.setSize(w, h); return c;
  };
  let full = null, front = null, built = null;
  function build(scene, camera) {
    full = make(); front = make();
    const render = new RenderPass(scene, camera), dof = new DofPass(camera, job.scale);
    const grade = new ShaderStep(GRADE, {exposure: {value: 1}, saturation: {value: 1}, contrast: {value: 1}, warmth: {value: 0}, tone: {value: 1}, keepPresenter: {value: 1}});
    const bloom = new UnrealBloomPass(new T.Vector2(w * job.scale, h * job.scale), .5, .45, .82);
    const finish = new ShaderStep(FINISH, {grain: {value: 0}, vignette: {value: 0}, chroma: {value: 0}, glitch: {value: 0}, frame: {value: 0}, aspect: {value: w / h}});
    [render, dof, grade, bloom, finish, new OutputPass()].forEach(p => full.addPass(p));
    const render2 = new RenderPass(scene, camera), grade2 = new ShaderStep(GRADE, grade.u); // the alpha layer: grade only, so it matches the flat preview
    render2.clearAlpha = 0; [render2, grade2, new OutputPass()].forEach(p => front.addPass(p));
    built = {scene, camera, dof, grade, bloom, finish};
  }
  return {
    /** Draws the frame through the chain. pass: single | back | front. */
    render(scene, camera, post, t, f, pass) {
      if (!built || built.scene !== scene || built.camera !== camera) { full?.dispose(); front?.dispose(); build(scene, camera); }
      const s = settings(post, t), {dof, grade, bloom, finish} = built, toward = new T.Vector3();
      grade.u.exposure.value = s.exposure; grade.u.saturation.value = s.saturation; grade.u.contrast.value = s.contrast; grade.u.warmth.value = s.warmth;
      grade.u.tone.value = s.tone === 'none' ? 0 : 1; grade.u.keepPresenter.value = pass === 'single' ? 1 : 0;
      camera.getWorldDirection(toward); const plane = s.focus ?? 0; // focus: world z of the sharp plane (0 = the presenter)
      dof.u.focus.value = Math.max(1, (plane - camera.position.z) / toward.z); dof.u.aperture.value = s.aperture; dof.u.near.value = camera.near; dof.u.far.value = camera.far; dof.enabled = s.aperture > 0;
      bloom.strength = s.bloom; bloom.radius = s.bloomRadius; bloom.threshold = s.bloomThreshold; bloom.enabled = s.bloom > 0;
      finish.u.grain.value = s.grain; finish.u.vignette.value = s.vignette; finish.u.chroma.value = s.chroma; finish.u.glitch.value = Math.min(1, s.glitch); finish.u.frame.value = f;
      (pass === 'front' ? front : full).render();
    },
    dispose() { full?.dispose(); front?.dispose(); built = null; },
  };
}
