// Shared helpers for the studio pages.
const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Studio": "1" }, body: JSON.stringify(body) };
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Error ${res.status}`);
  return data;
}

function modal(html, opts = {}) {
  const before = document.activeElement;
  const back = document.createElement("div");
  back.className = "modal-back";
  back.innerHTML = `<div class="card modal" role="dialog" aria-modal="true" tabindex="-1">${html}</div>`;
  document.body.appendChild(back);
  const el = back.firstElementChild;
  const m = {
    el, locked: !!opts.locked,
    close: () => { back.remove(); document.removeEventListener("keydown", onKey); if (before && before.focus) before.focus(); },
  };
  const onKey = (e) => { if (e.key === "Escape" && !m.locked) m.close(); };
  document.addEventListener("keydown", onKey);
  back.addEventListener("click", (e) => { if (e.target === back && !m.locked) m.close(); });
  setTimeout(() => (el.querySelector("button:not([disabled]), video, input") || el).focus(), 0);
  return m;
}

// Follow a long job (download, upload) in a modal until it ends.
function followJob(id, onDone) {
  const m = modal(`<h3 class="jt">Trabajando…</h3><div class="log" aria-live="polite"></div><div class="row" style="margin-top:1em"><span class="spacer"></span><button class="close" disabled>Cerrar</button></div>`, { locked: true });
  $(".close", m.el).onclick = m.close;
  const tick = async () => {
    try {
      const j = await api(`/api/jobs/${id}`);
      $(".jt", m.el).textContent = j.title + (j.done ? (j.ok ? " · listo" : " · con error") : "…");
      const log = $(".log", m.el);
      log.textContent = j.lines.join("\n");
      log.scrollTop = log.scrollHeight;
      if (j.done) { m.locked = false; $(".close", m.el).disabled = false; $(".close", m.el).focus(); onDone && onDone(j); return; }
    } catch (e) { $(".log", m.el).textContent += "\n" + e.message; }
    setTimeout(tick, 1200);
  };
  tick();
}
