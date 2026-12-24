// node render.js job.json : draws the listed segments with several browsers. Prints one JSON line per finished segment.
// job: {root, out, width, height, fps, scale, media, module, fonts, chrome, gl, workers, passes: [...], segments: [{key, from, to, spec}]}
const fs = require('fs'), path = require('path'), http = require('http'), puppeteer = require('puppeteer-core');
const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), root = fs.realpathSync(job.root);
const TYPES = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.html': 'text/html', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.ttf': 'font/ttf', '.otf': 'font/otf', '.woff2': 'font/woff2', '.woff': 'font/woff', '.wasm': 'application/wasm'};
const GL = {software: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'], gpu: ['--use-angle=gl'], vulkan: ['--use-angle=vulkan', '--enable-features=Vulkan', '--ignore-gpu-blocklist', '--disable-gpu-compositing']};
const inside = (base, rel) => { const f = path.resolve(base, rel); return f === base || f.startsWith(base + path.sep) ? f : null; };
function locate(u) {
  if (u === '/') return path.join(__dirname, 'page.html');
  if (u.startsWith('/three/')) return inside(path.join(__dirname, 'node_modules', 'three'), u.slice(7));
  if (u.startsWith('/lib/')) return inside(path.join(__dirname, 'lib'), u.slice(5));
  if (u.startsWith('/fontsource/')) return inside(path.join(__dirname, 'node_modules', '@fontsource'), u.slice(12));
  if (u.startsWith('/rapier/')) return inside(path.join(__dirname, 'node_modules', '@dimforge', 'rapier3d-compat'), u.slice(8));
  if (u.startsWith('/project/')) { const f = inside(root, u.slice(9)); return f && fs.existsSync(f) && inside(root, path.relative(root, fs.realpathSync(f))); }
  return null;
}
const {segments, root: _r, out, chrome, ...shared} = job, page = JSON.stringify(shared);
const server = http.createServer((q, s) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/job.json') { s.writeHead(200, {'content-type': TYPES['.json']}); return s.end(page); }
  const f = locate(u); if (!f) { s.writeHead(404); return s.end(); }
  fs.readFile(f, (e, d) => { s.writeHead(e ? 404 : 200, {'content-type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream'}); s.end(d); });
});
const say = o => process.stdout.write(JSON.stringify(o) + '\n'), queue = [...segments];
const LOST = 'context lost', RETRIES = 6;
async function open(port) {
  const args = [...(GL[job.gl] || GL.software), '--hide-scrollbars']; if (process.env.REELS_CHROME_NO_SANDBOX === '1') args.push('--no-sandbox');
  const b = await puppeteer.launch({executablePath: chrome, headless: true, args, protocolTimeout: 600000});
  try {
    const g = await b.newPage(), errors = []; g.on('pageerror', e => errors.push(e.message)); g.on('console', m => { const x = m.text(); if (/Shader Error|program not valid/.test(x)) errors.push(x.slice(0, 600)); if (process.env.REELS_SCENE_CONSOLE === '1') console.error('page:', x.slice(0, 400)); }); // a broken shader draws nothing: fail instead
    await g.goto(`http://127.0.0.1:${port}/`); await g.waitForFunction('window.loaded || window.failed', {timeout: 120000});
    const bad = await g.evaluate('window.failed'); if (bad) throw new Error(bad);
    return {b, g, errors};
  } catch (e) { await b.close(); throw e; }
}
async function draw({g, errors}, s) {
  const dir = path.join(out, s.key); fs.rmSync(dir, {recursive: true, force: true}); fs.mkdirSync(dir, {recursive: true});
  await g.evaluate(x => window.stage.load(x), s.spec);
  for (const f of s.frames || Array.from({length: s.to - s.from}, (_, i) => s.from + i)) for (const p of job.passes) {
    const d = await g.evaluate(async (f, p) => { const d = await window.stage.frame(f, p); return document.querySelector('canvas').getContext('webgl2').isContextLost() ? null : d; }, f, p);
    if (!d) throw new Error(LOST);
    const ext = d.startsWith('data:image/png') ? 'png' : 'jpg';
    fs.writeFileSync(path.join(dir, `${p}_${String(f - s.from).padStart(5, '0')}.${ext}`), Buffer.from(d.slice(d.indexOf(',') + 1), 'base64'));
  }
  if (errors.length) throw new Error(errors.join(' | '));
}
// A graphics card can drop the context at any moment; from then on every picture is empty. Start a new browser and repeat the segment.
async function worker(port) {
  let tab = null;
  try {
    for (let s; (s = queue.shift());) {
      const t0 = Date.now();
      for (let n = 0; ; n++) {
        try { tab = tab || await open(port); await draw(tab, s); break; }
        catch (e) {
          const lost = job.gl !== 'software' && (e.message === LOST || /context/i.test(e.message));
          if (tab) { await tab.b.close().catch(() => {}); tab = null; }
          if (!lost || n >= RETRIES) throw e;
          console.error(`segment ${s.key}: graphics context lost, retry ${n + 1}`);
        }
      }
      say({segment: s.key, seconds: (Date.now() - t0) / 1000});
    }
  } finally { if (tab) await tab.b.close().catch(() => {}); }
}
server.listen(0, '127.0.0.1', async () => {
  let code = 0;
  try { await Promise.all(Array.from({length: Math.max(1, Math.min(job.workers || 1, segments.length))}, () => worker(server.address().port))); }
  catch (e) { say({error: String(e && e.message || e)}); code = 1; }
  server.close(); process.exit(code);
});
