// Setup wizard: system, machine check, one step per settings section, and a final summary.
const OS_NAMES = { linux: "Linux", windows: "Windows", macos: "macOS" };
let schema = null, values = {}, step = 0, os = "linux", models = null, dirty = false;
const tests = {};

async function load() {
  schema = await api("/api/schema");
  const s = await api("/api/settings");
  values = s.values;
  os = (values.REELS_OS && values.REELS_OS.value) || schema.os;
  const paso = parseInt(new URLSearchParams(location.search).get("paso") || "", 10);  // ?paso=4 opens that step
  if (paso >= 1) step = Math.min(stepNames().length, paso) - 1;
  render();
}

function stepNames() {
  return ["Sistema", "Tu equipo", ...schema.sections.map((s) => s.title), "Listo"];
}

async function go(to) {
  if (dirty) await save(schema.sections[step - 2], false);  // never lose what was typed
  step = Math.max(0, Math.min(stepNames().length - 1, to));
  $("#next").disabled = false;
  render();
}

function render() {
  const names = stepNames();
  dirty = false;
  $("#steps").innerHTML = names.map((n, i) => `<button type="button" data-step="${i}" class="${i === step ? "on" : i < step ? "done" : ""}" ${i === step ? 'aria-current="step"' : ""}>${i + 1}. ${esc(n)}</button>`).join("");
  $("#steps").querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => go(+b.dataset.step)));
  $("#back").style.visibility = step === 0 ? "hidden" : "visible";
  $("#next").textContent = step === names.length - 1 ? "Abrir el estudio" : "Siguiente";
  const panel = $("#panel");
  if (step === 0) return renderOs(panel);
  if (step === 1) return renderMachine(panel);
  if (step === names.length - 1) return renderDone(panel);
  renderSection(panel, schema.sections[step - 2]);
}

function renderOs(panel) {
  panel.innerHTML = `<h2>¿Qué sistema usas?</h2>
    <p class="muted">Las instrucciones de instalación cambian según el sistema. Detectamos <b>${OS_NAMES[schema.os]}</b>; cámbialo si vas a instalar en otro equipo.</p>
    <div class="os-pick" role="radiogroup" aria-label="Sistema operativo">${Object.entries(OS_NAMES).map(([k, v]) => `<button type="button" role="radio" aria-checked="${k === os}" data-os="${k}" class="${k === os ? "on" : ""}">${v}</button>`).join("")}</div>
    <p class="small muted" id="os-saved" aria-live="polite"></p>`;
  panel.querySelectorAll("[data-os]").forEach((b) => (b.onclick = async () => {
    os = b.dataset.os;
    await api("/api/settings", { values: { REELS_OS: os } });
    render();
    $("#os-saved").textContent = `Guardado: ${OS_NAMES[os]}.`;
  }));
}

async function renderMachine(panel) {
  panel.innerHTML = `<h2>Tu equipo</h2><p class="muted">Revisando lo que necesita el motor…</p>`;
  const m = await api(`/api/machine?os=${os}`);
  const rows = m.items.map((i) => `<tr>
      <td style="width:2.6em">${i.ok ? '<span class="pill ok" aria-label="listo">✓</span>' : i.need ? '<span class="pill bad" aria-label="falta">✗</span>' : '<span class="pill warn">opcional</span>'}</td>
      <td><b>${esc(i.label)}</b>${i.ok && i.short ? ` <span class="muted small">${esc(i.short)}</span>` : ""}<div class="small muted">${esc(i.why)}</div>
      ${i.ok ? "" : i.command ? `<div class="small">Para instalarlo en ${OS_NAMES[m.os]}, copia esto en una terminal:</div><span class="cmd">${esc(i.how)}</span>` : `<div class="small">Qué hacer: ${esc(i.how)}</div>`}</td></tr>`).join("");
  panel.innerHTML = `<h2>Tu equipo</h2>
    <p class="muted">Esto es lo que necesita el motor para trabajar en ${OS_NAMES[m.os]}.</p>
    ${m.note ? `<p class="small" style="color:var(--amber)">${esc(m.note)}</p>` : ""}
    <table class="checks">${rows}</table>
    <div class="result ${m.ready ? "ok" : "bad"}">${m.ready ? "Todo lo necesario está listo." : "Completa lo que está marcado con ✗ y pulsa «Volver a revisar». Mientras tanto puedes seguir con los demás pasos."}</div>
    <div class="row" style="margin-top:1em"><button type="button" id="recheck">Volver a revisar</button></div>`;
  $("#recheck").onclick = () => renderMachine(panel);
}

function fieldHtml(f) {
  if (f.key === "REELS_OS") return "";
  const v = values[f.key] || {};
  const id = `f-${f.key}`;
  const optional = f.required ? "" : ' <span class="muted small">(opcional)</span>';
  const help = `${f.help ? `<div class="small muted" id="${id}-help">${esc(f.help)}</div>` : ""}
    ${f.how ? `<details><summary>${esc(f.howLabel || "Cómo obtenerla")}</summary><p class="small">${esc(f.how)}${f.link ? ` <a href="${esc(f.link)}" target="_blank" rel="noopener">Abrir la página</a>` : ""}</p></details>` : ""}`;
  const described = f.help ? ` aria-describedby="${id}-help"` : "";
  if (f.secret) {
    return `<label for="${id}">${esc(f.label)}${optional} ${v.set ? '<span class="pill ok">✓ ya está guardada</span>' : ""}</label>
      <input id="${id}" type="password" autocomplete="off" data-key="${f.key}"${described} placeholder="${v.set ? "Ya guardada. Escribe aquí solo si quieres cambiarla" : "Pega aquí la clave"}">
      ${v.set ? `<div><button type="button" class="linkbtn" data-clear="${f.key}" data-label="${esc(f.label)}">Borrar esta clave</button></div>` : ""}${help}`;
  }
  if (f.models) {
    return `<label for="${id}">${esc(f.label)}</label>
      <input id="${id}" data-key="${f.key}" list="models-list" value="${esc(v.value || "")}"${described} placeholder="Escribe para buscar un modelo">
      <div class="small muted">Empieza a escribir (por ejemplo «deepseek», «claude», «gemini») para ver los modelos y su precio.</div>${help}`;
  }
  if (f.choices) {
    const names = f.choiceLabels || {};
    return `<label for="${id}">${esc(f.label)}</label><select id="${id}" data-key="${f.key}"${described}>${f.choices.map((c) => `<option value="${esc(c)}" ${c === v.value ? "selected" : ""}>${esc(names[c] || c)}</option>`).join("")}</select>${help}`;
  }
  return `<label for="${id}">${esc(f.label)}${optional}</label>
    <input id="${id}" data-key="${f.key}" value="${esc(v.value || "")}" placeholder="${esc(f.placeholder || "")}"${described}>${help}`;
}

async function loadModels(panel) {
  if (!models) {
    try { models = await api("/api/models"); } catch (e) { models = { models: [] }; }
  }
  const price = (m) => (m.usdPerMillion >= 0 && isFinite(m.usdPerMillion) ? `${m.usdPerMillion} USD por millón de tokens` : "precio variable");
  const list = document.createElement("datalist");
  list.id = "models-list";
  list.innerHTML = (models.models || []).map((m) => `<option value="${esc(m.id)}">${esc(m.name)} · ${price(m)}</option>`).join("");
  panel.appendChild(list);
}

function renderSection(panel, s) {
  panel.innerHTML = `<h2>${esc(s.title)}</h2><p class="muted">${esc(s.intro || "")}</p>
    ${s.fields.map((f) => (f.showWhen ? `<div data-show-key="${esc(f.showWhen.key)}" data-show-value="${esc(f.showWhen.value)}">${fieldHtml(f)}</div>` : fieldHtml(f))).join("")}
    <div class="row" style="margin-top:1.2em"><button type="button" class="primary" id="save">${s.test ? "Guardar y probar" : "Guardar"}</button><span class="muted small" id="saved" aria-live="polite"></span></div>
    <div id="test" aria-live="polite"></div>`;
  if (s.fields.some((f) => f.models)) loadModels(panel);
  // A field that only matters for one choice of another field (e.g. the reviewer's model) shows only with that choice.
  const syncShown = () => panel.querySelectorAll("[data-show-key]").forEach((box) => {
    const ctl = panel.querySelector(`[data-key="${box.dataset.showKey}"]`);
    box.hidden = !!ctl && ctl.value !== box.dataset.showValue;
  });
  panel.querySelectorAll("select[data-key]").forEach((el) => el.addEventListener("change", syncShown));
  syncShown();
  panel.querySelectorAll("[data-key]").forEach((el) => el.addEventListener("input", () => (dirty = true)));
  panel.querySelectorAll("[data-clear]").forEach((b) => (b.onclick = () => {
    const m = modal(`<h3>¿Borrar «${esc(b.dataset.label)}»?</h3><p class="small muted">Se quita de tu archivo de configuración. Tendrás que pegarla de nuevo para usar ese servicio.</p>
      <div class="row"><span class="spacer"></span><button type="button" class="no">Cancelar</button><button type="button" class="danger yes">Borrar</button></div>`);
    $(".no", m.el).onclick = m.close;
    $(".yes", m.el).onclick = async () => { m.close(); const r = await api("/api/settings", { clear: [b.dataset.clear] }); values = r.values; delete tests[s.id]; render(); };
  }));
  $("#save").onclick = () => save(s, true);
  if (tests[s.id]) showTest(tests[s.id]);
}

async function save(s, withTest) {
  if (!s) return;
  const out = {};
  document.querySelectorAll("[data-key]").forEach((el) => (out[el.dataset.key] = el.value));
  try {
    const r = await api("/api/settings", { values: out });
    values = r.values;
    dirty = false;
    if (!withTest) return;
    if (s.test) {
      $("#test").innerHTML = `<div class="result">Probando…</div>`;
      tests[s.id] = await api(`/api/test/${s.test}`, {});
    }
    render();
    $("#saved").textContent = "Guardado.";
  } catch (e) {
    $("#test").innerHTML = `<div class="result bad">${esc(e.message)}</div>`;
  }
}

function showTest(t) {
  $("#test").innerHTML = `<div class="result ${t.ok ? "ok" : "bad"}">${t.ok ? "✓ " : "✗ "}${esc(t.detail)}</div>`;
}

async function renderDone(panel) {
  const s = await api("/api/settings");
  const where = (k) => schema.sections.findIndex((x) => x.fields.some((f) => f.key === k)) + 2;
  const label = (k) => schema.sections.flatMap((x) => x.fields).find((f) => f.key === k)?.label || k;
  panel.innerHTML = `<h2>${s.missing.length ? "Casi listo" : "Todo listo"}</h2>
    ${s.missing.length ? `<div class="result bad">Falta completar:<ul>${s.missing.map((k) => `<li><button type="button" class="linkbtn" data-go="${where(k)}">${esc(label(k))}</button></li>`).join("")}</ul></div>` : ""}
    <h3 style="margin-top:1em">Tu privacidad</h3>
    <ul class="small">
      <li>Tus claves se quedan en un archivo de configuración privado de este equipo (<code>.env</code>), que solo tu usuario puede leer. Esta página no las vuelve a mostrar.</li>
      <li>El audio y el video del cliente no salen de tu equipo para transcribir: se hace aquí.</li>
      <li>Si pusiste la clave de Gemini, solo se le envían fotogramas sueltos para revisarlos.</li>
      <li>En el registro común de Seafile solo aparece tu nombre, el SOC y en qué estado está.</li>
    </ul>
    <p class="muted">En el estudio hablas con el director creativo como en un chat: le das el número de SOC, te enseña el borrador y, cuando lo apruebas, construye el proyecto editable y lo sube a Seafile.</p>`;
  panel.querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => go(+b.dataset.go)));
  $("#next").disabled = s.missing.length > 0;
}

$("#back").onclick = () => go(step - 1);
$("#next").onclick = () => {
  if (step === stepNames().length - 1) { location.href = "/studio"; return; }
  go(step + 1);
};
load().catch((e) => ($("#panel").innerHTML = `<div class="result bad">${esc(e.message)}</div>`));
