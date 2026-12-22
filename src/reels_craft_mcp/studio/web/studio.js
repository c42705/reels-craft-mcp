// Studio: projects, shared register, and the chat with the creative director (OpenCode).
let sessions = [], current = null, cheapModel = "", busy = {};
const msgs = {};          // messageID -> {role, parts: Map(partID -> part)}
const order = [];         // message ids in order for the open session
const asks = {};          // permission id -> request

const MEDIA = /(data\/(?:outputs|inbox)\/[^\s`'"<>)]+\.(mp4|webm|mov|png|jpe?g))/gi;
const STATE_PILL = { "final listo": "ok", "en construcción": "warn", "plan aprobado": "warn", "plan en borrador": "", "preparando": "" };
const TEAM_STATE = { en_proceso: "en proceso", borrador: "borrador", aprobado: "aprobado", subido: "subido" };

function md(text) {
  const lines = esc(text).split("\n");
  let html = "", list = false, table = [];
  const inline = (s) => s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");
  const flushTable = () => {
    if (!table.length) return;
    const rows = table.filter((r) => !/^\|\s*-/.test(r)).map((r) => r.replace(/^\||\|$/g, "").split("|").map((c) => `<td>${inline(c.trim())}</td>`).join(""));
    html += `<table>${rows.map((r) => `<tr>${r}</tr>`).join("")}</table>`;
    table = [];
  };
  for (const raw of lines) {
    const line = raw.trimEnd();
    if (line.startsWith("|")) { table.push(line); continue; }
    flushTable();
    const item = line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)/);
    if (item) { if (!list) { html += "<ul>"; list = true; } html += `<li>${inline(item[1])}</li>`; continue; }
    if (list) { html += "</ul>"; list = false; }
    const h = line.match(/^#{1,4}\s+(.*)/);
    if (h) { html += `<h3>${inline(h[1])}</h3>`; continue; }
    html += line ? `<p>${inline(line)}</p>` : "";
  }
  flushTable();
  if (list) html += "</ul>";
  return html;
}

function withMedia(html, text) {
  // Each project file the director mentions becomes a player (or a picture) where its path is written.
  const found = [...new Set((text.match(MEDIA) || []))];
  for (const p of found) {
    const src = `/media?path=${encodeURIComponent(p)}`;
    const el = /\.(png|jpe?g)$/i.test(p) ? `<img src="${src}" alt="">`
      : `<video controls preload="auto" src="${src}#t=0.1"></video>`;  // #t=0.1 paints the first frame instead of black
    const line = `<p>${esc(p)}</p>`;
    html = html.includes(line) ? html.replace(line, el) : html + el;
  }
  return html;
}

function toolLine(p) {
  const st = p.state || {};
  const name = (p.tool || "").replace(/^(reels-craft|filmcraft|effectcraft)_/, "");
  const cls = st.status === "completed" ? "done" : st.status === "error" ? "error" : "running";
  const label = st.title || name;
  return `<div class="tool ${cls}">${cls === "running" ? "⏳" : cls === "done" ? "✓" : "✗"} ${esc(label)}${st.status === "error" ? ` · ${esc(String(st.error || "").slice(0, 160))}` : ""}</div>`;
}

function renderChat() {
  const chat = $("#chat");
  if (!current) return;
  const atBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 80;
  let html = "";
  for (const id of order) {
    const m = msgs[id];
    if (!m) continue;
    const parts = [...m.parts.values()];
    if (m.role === "user") {
      const text = parts.filter((p) => p.type === "text" && !p.synthetic).map((p) => p.text).join("\n");
      if (text) html += `<div class="msg user">${md(text)}</div>`;
      continue;
    }
    let body = "";
    for (const p of parts) {
      if (p.type === "text" && p.text) body += withMedia(md(p.text), p.text);
      else if (p.type === "tool") body += toolLine(p);
    }
    if (m.error) body += `<div class="result bad">${esc(m.error)}</div>`;
    if (body) html += `<div class="msg assistant">${body}</div>`;
  }
  for (const a of Object.values(asks).filter((a) => a.sessionID === current.id)) {
    html += `<div class="ask"><b>El director pide permiso:</b> ${esc(a.title || a.permission || a.type || "una acción")}
      ${a.patterns ? `<div class="cmd">${esc([].concat(a.patterns).join("\n"))}</div>` : ""}
      <div class="row" style="margin-top:.5em"><button class="primary" data-allow="${a.id}">Permitir una vez</button><button data-deny="${a.id}">No</button></div></div>`;
  }
  if (busy[current.id]) html += `<div class="muted typing">Trabajando</div>`;
  chat.innerHTML = html || `<div class="empty"><p>Escribe para empezar.</p></div>`;
  chat.querySelectorAll("[data-allow],[data-deny]").forEach((b) => (b.onclick = async () => {
    const id = b.dataset.allow || b.dataset.deny;
    await api(`/api/chat/${current.id}/permission`, { id, allow: !!b.dataset.allow });
    delete asks[id]; renderChat();
  }));
  if (atBottom) chat.scrollTop = chat.scrollHeight;
  $("#stop").disabled = !busy[current.id];
  $("#status").textContent = busy[current.id] ? "trabajando" : "listo";
  $("#status").className = "pill " + (busy[current.id] ? "warn" : "ok");
}

function absorb(info, parts) {
  const id = info.id;
  if (!msgs[id]) { msgs[id] = { role: info.role, parts: new Map() }; order.push(id); }
  msgs[id].role = info.role;
  if (info.error) msgs[id].error = info.error.data?.message || info.error.name || "Error";
  for (const p of parts || []) msgs[id].parts.set(p.id, p);
}

async function openSession(s) {
  current = s;
  order.length = 0;
  for (const k of Object.keys(msgs)) delete msgs[k];
  $("#title").textContent = s.title;
  try {
    const r = await api(`/api/chat/${s.id}/messages`);
    for (const m of r.items) absorb(m.info, m.parts);
  } catch (e) { $("#chat").innerHTML = `<div class="result bad">${esc(e.message)}</div>`; return; }
  renderChat();
  renderProjects();
}

async function sessionFor(project) {
  let s = sessions.find((x) => x.project === project.dir);
  if (!s) {
    s = await api("/api/chat/new", { title: `${project.soc || project.name} ${project.variant || ""}`.trim(), project: project.dir });
    sessions.unshift(s);
  }
  return s;
}

let projectsCache = [];
function renderProjects() {
  const box = $("#projects");
  if (!projectsCache.length) { box.innerHTML = `<p class="small muted">Aún no tienes proyectos.</p>`; return; }
  box.innerHTML = projectsCache.map((p, i) => {
    const s = sessions.find((x) => x.project === p.dir);
    return `<div class="proj ${current && s && current.id === s.id ? "on" : ""}" data-i="${i}" tabindex="0" role="button" aria-label="Abrir el chat de ${esc(p.soc || p.name)} ${esc(p.variant || "")}">
      <div class="row"><span class="t">${esc(p.soc || p.name)} ${esc(p.variant || "")}</span><span class="spacer"></span><span class="pill ${STATE_PILL[p.state] || ""}">${esc(p.state)}</span></div>
      ${p.title ? `<div class="small muted">${esc(p.title)}</div>` : ""}
      <div class="actions">
        <button data-chat="${i}">Chat</button>
        ${p.draft ? `<button data-video="${esc(p.draft)}" data-what="borrador">Borrador</button>` : ""}
        ${p.preview ? `<button data-video="${esc(p.preview)}" data-what="vista previa">Vista previa</button>` : ""}
        ${p.final ? `<button data-video="${esc(p.final)}" data-what="final">Final</button><button data-upload="${i}">Subir a Seafile</button>` : ""}
      </div></div>`;
  }).join("");
  box.querySelectorAll(".proj").forEach((el) => {
    const open = async () => openSession(await sessionFor(projectsCache[el.dataset.i]));
    el.onclick = open;
    el.onkeydown = (e) => { if (e.key === "Enter" && e.target === el) open(); };
  });
  box.querySelectorAll("[data-chat]").forEach((b) => (b.onclick = async (e) => { e.stopPropagation(); openSession(await sessionFor(projectsCache[b.dataset.chat])); }));
  box.querySelectorAll("[data-video]").forEach((b) => (b.onclick = (e) => {
    e.stopPropagation();
    const p = projectsCache[b.closest(".proj").dataset.i];
    const m = modal(`<video controls style="width:100%;max-height:70vh;border-radius:10px;background:#000" src="/media?path=${encodeURIComponent(b.dataset.video)}"></video><div class="row" style="margin-top:.8em"><span class="small muted">${esc(p.soc || p.name)} ${esc(p.variant || "")} · ${esc(b.dataset.what)}</span><span class="spacer"></span><button>Cerrar</button></div>`);
    $("button", m.el).onclick = m.close;
  }));
  box.querySelectorAll("[data-upload]").forEach((b) => (b.onclick = async (e) => {
    e.stopPropagation();
    const p = projectsCache[b.dataset.upload];
    const m = modal(`<h3>¿Subir ${esc(p.soc)} ${esc(p.variant || "")} a Seafile?</h3><p class="small muted">Sube el proyecto editable y el final a su carpeta del registro, y borra allí los renders viejos que ya no usa. Hazlo solo con el final aprobado.</p><div class="row"><span class="spacer"></span><button class="no">Cancelar</button><button class="primary yes">Subir</button></div>`);
    $(".no", m.el).onclick = m.close;
    $(".yes", m.el).onclick = async () => {
      m.close();
      try { const r = await api("/api/soc/upload", { dir: p.dir }); followJob(r.job, () => { loadTeam(true); }); }
      catch (err) { alert(err.message); }
    };
  }));
}

async function loadProjects() {
  projectsCache = (await api("/api/projects")).items;
  sessions = (await api("/api/chat/sessions")).items;
  renderProjects();
}

async function loadTeam(fresh) {
  const box = $("#team");
  box.innerHTML = `<span class="muted">Cargando registro…</span>`;
  const r = await api(`/api/team${fresh ? "?fresh=1" : ""}`);
  if (r.error) { box.innerHTML = `<span class="muted">${esc(r.error)}</span>`; return; }
  if (!r.items.length) {
    box.innerHTML = `<p class="muted">El registro está vacío.</p><button id="backfill" class="small">Registrar los SOC que ya están en Seafile</button>`;
    $("#backfill").onclick = async () => { await api("/api/team/backfill", {}); loadTeam(true); };
    return;
  }
  box.innerHTML = r.items.slice(0, 40).map((e) => `<div style="padding:.35em 0;border-top:1px solid var(--line)"><b>${esc(e.soc)}</b> ` +
    Object.entries(e.variants).map(([k, v]) => `<span class="pill ${v.stale ? "warn" : v.state === "subido" ? "ok" : ""}" title="${esc(v.folder || "")}">${k} · ${esc(v.user || "—")} · ${esc(v.stale ? "¿abandonado?" : TEAM_STATE[v.state] || v.state)}</span>`).join(" ") + `</div>`).join("");
}

async function startSoc(asVariant) {
  const soc = $("#soc").value.trim();
  if (!soc) return;
  $("#start").disabled = true;
  try {
    const r = await api("/api/soc/start", { soc, variant: !!asVariant });
    if (r.conflict) {
      const v = Object.entries(r.entry.variants);
      const m = modal(`<h3>${esc(r.entry.soc)} ya está en el registro</h3>
        <p>Así está ahora:</p>
        <ul>${v.map(([k, x]) => `<li><b>Variante ${k}</b>: ${esc(x.user || "sin nombre")}, ${esc(x.stale ? "en proceso, sin cambios desde hace más de 7 días" : TEAM_STATE[x.state] || x.state)}<div class="small muted">${esc(x.folder || "")}</div></li>`).join("")}</ul>
        <p class="small muted">Para no duplicar trabajo puedes revisar lo que ya hay en esa carpeta de Seafile. Si quieres otra propuesta del mismo video, crea una variante nueva: se guarda aparte, como SOC_658 A y B.</p>
        <div class="row"><span class="spacer"></span><button class="no">Cancelar</button><button class="primary yes">Crear una variante nueva</button></div>`);
      $(".no", m.el).onclick = m.close;
      $(".yes", m.el).onclick = () => { m.close(); startSoc(true); };
      return;
    }
    followJob(r.job, async (j) => {
      await loadProjects(); loadTeam(true);
      if (j.result && j.result.session) openSession(j.result.session);
    });
    $("#soc").value = "";
  } catch (e) { alert(e.message); }
  finally { $("#start").disabled = false; }
}

async function send() {
  const text = $("#text").value.trim();
  if (!text) return;
  if (!current) {
    current = await api("/api/chat/new", { title: "Conversación" });
    sessions.unshift(current);
  }
  $("#text").value = "";
  $("#text").style.height = "auto";
  busy[current.id] = true; renderChat();
  try { await api(`/api/chat/${current.id}/send`, { text, model: $("#model").value === "cheap" ? cheapModel : "" }); }
  catch (e) { busy[current.id] = false; alert(e.message); renderChat(); }
}

function listen() {
  const es = new EventSource("/api/events");
  es.onmessage = (ev) => {
    const e = JSON.parse(ev.data), p = e.properties || {};
    const sid = p.sessionID || p.part?.sessionID || p.info?.sessionID;
    if (e.type === "message.updated" && p.info) { if (current && p.info.sessionID === current.id) absorb(p.info, []); }
    else if (e.type === "message.part.updated" && p.part) {
      if (current && p.part.sessionID === current.id) { if (!msgs[p.part.messageID]) absorb({ id: p.part.messageID, role: "assistant" }, []); msgs[p.part.messageID].parts.set(p.part.id, p.part); }
    } else if (e.type === "message.part.delta") {
      const m = msgs[p.messageID], part = m && m.parts.get(p.partID);
      if (part && p.field === "text") part.text = (part.text || "") + p.delta;
    } else if (e.type === "session.status") { busy[p.sessionID] = (p.status && p.status.type) !== "idle"; }
    else if (e.type === "session.idle") { busy[p.sessionID] = false; loadProjects(); }
    else if (e.type.startsWith("permission.") && p.id) { if (e.type.endsWith("replied")) delete asks[p.id]; else asks[p.id] = p; }
    else if (e.type === "studio.error") { if (p.sessionID) busy[p.sessionID] = false; alert("El director no pudo responder: " + (p.error || "")); }
    if (!sid || (current && sid === current.id)) renderChat();
  };
  es.onerror = () => { $("#status").textContent = "reconectando"; };
}

$("#start").onclick = () => startSoc(false);
$("#soc").addEventListener("keydown", (e) => { if (e.key === "Enter") startSoc(false); });
$("#send").onclick = send;
$("#stop").onclick = () => current && api(`/api/chat/${current.id}/abort`, {});
$("#refresh").onclick = () => { loadProjects(); loadTeam(true); };
$("#text").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
$("#text").addEventListener("input", (e) => { e.target.style.height = "auto"; e.target.style.height = Math.min(200, e.target.scrollHeight) + "px"; });

(async () => {
  const s = await api("/api/settings");
  cheapModel = s.values.REELS_MODEL_CHEAP?.value || "";
  await loadProjects();
  if (!new URLSearchParams(location.search).has("sinvivo")) listen();  // ?sinvivo: for screenshots, without the live stream
  loadTeam(false);
  $("#status").textContent = "listo"; $("#status").className = "pill ok";
  const chat = new URLSearchParams(location.search).get("chat");  // ?chat=<id> opens that conversation
  const s0 = chat && sessions.find((x) => x.id === chat);
  if (s0) openSession(s0);
})().catch((e) => alert(e.message));
