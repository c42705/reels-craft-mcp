"""Machine check per operating system, and a live test for each service the user configures.

Every message that goes back to the page has the user's keys removed.
"""

from __future__ import annotations

import importlib.util
import json
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from reels_craft_mcp.studio.settings import REPO, read_env

UA = {"User-Agent": "reels-craft-studio/1.0"}


def current_os() -> str:
    return {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")


# --- machine check ---------------------------------------------------------------------------------------------------

# What each piece is for, whether the engine needs it, and how to get it on each system.
PIECES: List[Dict[str, Any]] = [
    {"id": "python", "label": "Python 3.10 o superior", "need": True, "why": "Corre el motor y esta página.",
     "how": {"linux": "sudo apt install python3 python3-pip python3-venv", "windows": "winget install Python.Python.3.12",
             "macos": "brew install python@3.12"}},
    {"id": "ffmpeg", "label": "ffmpeg", "need": True, "why": "Corta, mezcla y exporta el video.",
     "how": {"linux": "sudo apt install ffmpeg", "windows": "winget install Gyan.FFmpeg", "macos": "brew install ffmpeg"}},
    {"id": "filmcraft", "label": "FilmCraft", "need": True, "why": "El editor donde queda el proyecto editable.",
     "how": {"linux": "flatpak install ai.storyteller.filmcraft", "windows": "Instala FilmCraft desde su web oficial y marca «añadir filmcraft-cli al PATH».",
             "macos": "Instala FilmCraft desde su web oficial y añade filmcraft-cli al PATH."}},
    {"id": "effectcraft", "label": "EffectCraft", "need": True, "why": "Los gráficos editables y las escenas 3D.",
     "how": {"linux": "flatpak install ai.storyteller.effectcraft", "windows": "Instala EffectCraft desde su web oficial y marca «añadir effectcraft-cli al PATH».",
             "macos": "Instala EffectCraft desde su web oficial y añade effectcraft-cli al PATH."}},
    {"id": "opencode", "label": "OpenCode", "need": True, "why": "El agente con el que hablas en el estudio.",
     "how": {"linux": "curl -fsSL https://opencode.ai/install | bash", "windows": "npm install -g opencode-ai",
             "macos": "brew install sst/tap/opencode"}},
    {"id": "python_ai", "label": "Librerías de IA local", "need": True, "why": "Transcripción, recorte de la persona y detección de caras en tu equipo.",
     "how": {"linux": "python3 -m pip install --user -e '.[ai]'", "windows": "py -m pip install -e .[ai]", "macos": "python3 -m pip install -e '.[ai]'"}},
    {"id": "node", "label": "Node 18 o superior", "need": False, "why": "Opcional: escenas 3D externas y Remotion.",
     "how": {"linux": "sudo apt install nodejs npm", "windows": "winget install OpenJS.NodeJS.LTS", "macos": "brew install node"}},
    {"id": "chrome", "label": "Google Chrome o Chromium", "need": False, "why": "Opcional: imágenes de interfaz de ejemplo y escenas 3D externas.",
     "how": {"linux": "sudo apt install chromium", "windows": "winget install Google.Chrome", "macos": "brew install --cask google-chrome"}},
    {"id": "context_mode", "label": "context-mode", "need": False,
     "why": "Recomendado: ahorra tokens (y dinero) porque filtra las salidas largas antes de que lleguen al modelo. Necesita Node 18 o superior.",
     "how": {"linux": "npm install -g context-mode", "windows": "npm install -g context-mode", "macos": "npm install -g context-mode"}},
    {"id": "agy", "label": "Antigravity (revisor)", "need": False,
     "why": "Recomendado: el revisor que mira fotogramas y renders con tu cuenta de Google. Alternativas en el paso «Revisor».",
     "how": {"linux": "Instala Antigravity desde antigravity.google/download, escribe agy en una terminal e inicia sesión con Google.",
             "windows": "Instala Antigravity desde antigravity.google/download, escribe agy en una terminal e inicia sesión con Google.",
             "macos": "Instala Antigravity desde antigravity.google/download, escribe agy en una terminal e inicia sesión con Google."}},
]


def _run(cmd: List[str], timeout: int = 15) -> Tuple[bool, str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.returncode == 0, (out.stdout or out.stderr).strip().splitlines()[0][:120] if (out.stdout or out.stderr).strip() else ""
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)[:120]


def _craft(app: str) -> Tuple[bool, str]:
    cli = shutil.which(f"{app}-cli")
    if cli:
        return True, cli
    if shutil.which("flatpak"):
        ok, _ = _run(["flatpak", "info", f"ai.storyteller.{app}"])
        if ok:
            return True, f"Flatpak ai.storyteller.{app}"
    return False, ""


def opencode_bin() -> Optional[str]:
    found = shutil.which("opencode")
    if found:
        return found
    for guess in (Path.home() / ".opencode" / "bin" / "opencode", Path.home() / ".opencode" / "bin" / "opencode.exe"):
        if guess.is_file():
            return str(guess)
    return None


def context_mode_bin() -> Optional[str]:
    """The token saver (context-mode), installed globally with npm."""
    return shutil.which("context-mode")


def agy_bin() -> Optional[str]:
    found = shutil.which("agy")
    if found:
        return found
    guess = Path.home() / ".local" / "bin" / "agy"
    return str(guess) if guess.is_file() else None


def agy_signed_in() -> bool:
    """Antigravity keeps the Google sign-in in ~/.gemini; its presence is enough to try."""
    home = Path.home() / ".gemini"
    return any((home / name).is_file() for name in ("oauth_creds.json", "google_accounts.json"))


def _chrome() -> Tuple[bool, str]:
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(name):
            return True, name
    for path in ("C:/Program Files/Google/Chrome/Application/chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if Path(path).is_file():
            return True, path
    return False, ""


def _probe(piece: str) -> Tuple[bool, str]:
    if piece == "python":
        return sys.version_info >= (3, 10), platform.python_version()
    if piece == "ffmpeg":
        return (_run(["ffmpeg", "-version"]) if shutil.which("ffmpeg") and shutil.which("ffprobe") else (False, ""))
    if piece in ("filmcraft", "effectcraft"):
        return _craft(piece)
    if piece == "opencode":
        exe = opencode_bin()
        return (_run([exe, "--version"]) if exe else (False, ""))
    if piece == "python_ai":
        missing = [m for m in ("numpy", "onnxruntime", "PIL", "faster_whisper") if importlib.util.find_spec(m) is None]
        return not missing, "falta: " + ", ".join(missing) if missing else "completas"
    if piece == "node":
        ok, out = _run(["node", "--version"]) if shutil.which("node") else (False, "")
        return ok and out.lstrip("v").split(".")[0].isdigit() and int(out.lstrip("v").split(".")[0]) >= 18, out
    if piece == "chrome":
        return _chrome()
    if piece == "context_mode":
        exe = context_mode_bin()
        return (True, exe) if exe else (False, "")
    if piece == "agy":
        exe = agy_bin()
        if not exe:
            return False, ""
        return (True, "con sesión de Google") if agy_signed_in() else (False, "instalado, falta iniciar sesión: escribe agy en una terminal")
    return False, ""


def _short(piece: str, detail: str) -> str:
    """A short, friendly version of what was found (the version number), without tool noise."""
    import re

    if piece in ("filmcraft", "effectcraft", "context_mode"):
        return "instalado"
    if piece == "agy":
        return detail
    m = re.search(r"\d+\.\d+(\.\d+)?", detail or "")
    return f"versión {m.group(0)}" if m and piece in ("python", "ffmpeg", "opencode", "node") else ""


def check_machine(os_name: Optional[str] = None) -> Dict[str, Any]:
    os_name = os_name or current_os()
    items = []
    for p in PIECES:
        ok, detail = _probe(p["id"])
        how = p["how"].get(os_name, "")
        items.append({"id": p["id"], "label": p["label"], "ok": bool(ok), "detail": detail, "short": _short(p["id"], detail), "need": p["need"],
                      "why": p["why"], "how": how, "command": not how[:1].isupper()})
    free = shutil.disk_usage(REPO).free / 1e9
    items.append({"id": "disk", "label": "Espacio libre", "ok": free >= 10, "detail": f"{free:.1f} GB", "short": f"{free:.1f} GB libres", "need": True,
                  "why": "Cada proyecto ocupa unos 250 MB y los renders temporales más.",
                  "how": f"Hay {free:.1f} GB libres; libera hasta tener al menos 10 GB.", "command": False})
    native = current_os()
    note = "" if os_name == native else f"Esta revisión se hizo en {native}; las instrucciones son para {os_name}."
    return {"os": os_name, "detectedOs": native, "items": items, "ready": all(i["ok"] for i in items if i["need"]), "note": note}


# --- services --------------------------------------------------------------------------------------------------------

def _scrub(text: str, secrets: List[str]) -> str:
    for s in secrets:
        if s and len(s) > 4:
            text = text.replace(s, "••••")
    return text


def _get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 15) -> Tuple[bool, Any, str]:
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return True, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw), f"{int((time.perf_counter() - t0) * 1000)} ms"
    except urllib.error.HTTPError as exc:
        return False, None, {401: "La clave no es válida", 403: "La clave no tiene permiso"}.get(exc.code, f"Error HTTP {exc.code}")
    except Exception as exc:
        return False, None, f"Sin conexión: {str(exc)[:100]}"


def test_openrouter(env: Dict[str, str]) -> Dict[str, Any]:
    key = env.get("OPENROUTER_API_KEY", "")
    if not key:
        return {"ok": False, "detail": "Falta la clave de OpenRouter."}
    ok, data, info = _get("https://openrouter.ai/api/v1/key", {"Authorization": f"Bearer {key}"})
    if not ok:
        return {"ok": False, "detail": info}
    d = (data or {}).get("data") or {}
    left = d.get("limit_remaining")
    return {"ok": True, "detail": "Clave correcta" + (f"; saldo restante {left:.2f} USD" if isinstance(left, (int, float)) else "") + f" ({info})."}


_models_cache: Dict[str, Any] = {}


def list_models() -> Dict[str, Any]:
    """Models that can use tools (the director needs them), cheapest first, in OpenCode's provider/model form."""
    if _models_cache.get("t", 0) > time.time() - 3600:
        return _models_cache["data"]
    ok, data, info = _get("https://openrouter.ai/api/v1/models", timeout=30)
    if not ok:
        return {"ok": False, "detail": info, "models": []}
    models = []
    for m in (data or {}).get("data") or []:
        if "tools" not in (m.get("supported_parameters") or []) or m["id"].endswith((":batch", ":tee")):
            continue  # the director needs tools; batch variants answer later, not in a chat
        price = (m.get("pricing") or {})
        try:
            cost = (float(price.get("prompt") or 0) + float(price.get("completion") or 0)) * 1e6 / 2
        except ValueError:
            cost = 0.0
        vision = "image" in ((m.get("architecture") or {}).get("input_modalities") or [])
        models.append({"id": f"openrouter/{m['id']}", "name": m.get("name") or m["id"], "usdPerMillion": round(cost, 3), "vision": vision})
    models.sort(key=lambda m: (m["usdPerMillion"], m["name"]))
    result = {"ok": True, "models": models}
    _models_cache.update(t=time.time(), data=result)
    return result


def test_gemini(env: Dict[str, str]) -> Dict[str, Any]:
    key = env.get("GEMINI_API_KEY", "")
    if not key:
        return {"ok": True, "skipped": True, "detail": "Sin clave: se trabaja solo con la visión local."}
    ok, data, info = _get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", {"x-goog-api-key": key})
    if not ok:
        return {"ok": False, "detail": info}
    names = {m.get("name", "").split("/")[-1] for m in (data or {}).get("models") or []}
    image = env.get("REELS_IMAGE_MODEL") or "gemini-2.5-flash-image"
    extra = "" if image == "ninguno" else (f"; Nano Banana ({image}) disponible" if image in names else f"; {image} no aparece en tu cuenta")
    return {"ok": True, "detail": f"Clave correcta{extra} ({info})."}


def test_reviewer(env: Dict[str, str]) -> Dict[str, Any]:
    """Each choice checked on this machine; when it can't work, say what is missing and offer the next option."""
    choice = env.get("REELS_REVIEWER") or "antigravity"
    if choice == "ninguno":
        return {"ok": True, "skipped": True, "detail": "Sin revisor: solo el control automático del motor. Puedes elegir Antigravity "
                                                         "(gratis con tu cuenta de Google) o el agente de OpenCode cuando quieras."}
    if choice == "antigravity":
        if not agy_bin():
            return {"ok": False, "detail": "Antigravity no está instalado. Instálalo desde antigravity.google/download, o elige "
                                           "«Agente de OpenCode» (usa tu clave de OpenRouter) o «Nadie»."}
        if not agy_signed_in():
            return {"ok": False, "detail": "Antigravity está instalado pero falta tu cuenta: abre una terminal, escribe agy e inicia sesión con Google."}
        if not shutil.which("npx"):
            return {"ok": False, "detail": "Antigravity necesita Node 18 o superior para conectarse al estudio (paso «Tu equipo»). "
                                           "Mientras tanto puedes elegir el agente de OpenCode."}
        return {"ok": True, "detail": "Antigravity listo con tu cuenta de Google: revisará fotogramas y renders."}
    if choice == "opencode":
        model = env.get("REELS_REVIEW_MODEL") or "openrouter/google/gemini-2.5-flash"
        if not env.get("OPENROUTER_API_KEY"):
            return {"ok": False, "detail": "El agente de OpenCode usa tu clave de OpenRouter: complétala en «Modelo de lenguaje»."}
        found = {m["id"]: m for m in list_models().get("models") or []}
        if found and model not in found:
            return {"ok": False, "detail": f"{model} no aparece en OpenRouter (o no usa herramientas). Prueba openrouter/google/gemini-2.5-flash."}
        if found and not found[model].get("vision"):
            return {"ok": False, "detail": f"{model} no ve imágenes; el revisor las necesita. Prueba openrouter/google/gemini-2.5-flash."}
        return {"ok": True, "detail": f"El agente revisor de OpenCode usará {model}."}
    return {"ok": False, "detail": "Opción de revisor desconocida."}


def test_stock(env: Dict[str, str]) -> Dict[str, Any]:
    probes = {
        "Pexels": ("PEXELS_API_KEY", lambda k: _get("https://api.pexels.com/videos/search?query=laptop&per_page=1", {"Authorization": k})),
        "Pixabay": ("PIXABAY_API_KEY", lambda k: _get(f"https://pixabay.com/api/videos/?key={urllib.parse.quote(k)}&q=laptop&per_page=3")),
        "Unsplash": ("UNSPLASH_ACCESS_KEY", lambda k: _get("https://api.unsplash.com/search/photos?query=laptop&per_page=1", {"Authorization": f"Client-ID {k}"})),
    }
    parts, good, secrets = [], 0, []
    for name, (key_name, call) in probes.items():
        key = env.get(key_name, "")
        if not key:
            parts.append(f"{name}: sin clave")
            continue
        secrets.append(key)
        ok, _, info = call(key)
        good += ok
        parts.append(f"{name}: {'bien' if ok else info}")
    return {"ok": good > 0, "detail": _scrub("; ".join(parts), secrets) + ("" if good else ". Hace falta al menos una.")}


def test_seafile(env: Dict[str, str]) -> Dict[str, Any]:
    url, token = env.get("SEAFILE_URL", ""), env.get("SEAFILE_TOKEN", "")
    if not url or not token:
        return {"ok": False, "detail": "Faltan la dirección o el token."}
    if not url.startswith("https://"):
        return {"ok": False, "detail": "La dirección debe empezar por https:// para que el token viaje cifrado."}
    sys.path.insert(0, str(REPO / "scripts"))
    from seafile_upload import SeafileClient, SeafileError

    client = SeafileClient(url, token)
    try:
        notes = []
        for label, lib_key, path_key in (("grabados", "SEAFILE_RAW_LIBRARY", "SEAFILE_RAW_PATH"), ("destino", "SEAFILE_EXPORT_LIBRARY", "SEAFILE_EXPORT_ROOT")):
            repo = client.library_id(env.get(lib_key) or "Public")
            path = env.get(path_key) or ""
            if path:
                listing = client._request("GET", f"{client.base}/api2/repos/{repo}/dir/?p={urllib.parse.quote(path)}")
                notes.append(f"{label}: {len(listing or [])} elementos en {path}")
            else:
                notes.append(f"{label}: biblioteca encontrada")
        return {"ok": True, "detail": "Conectado. " + "; ".join(notes) + "."}
    except SeafileError as exc:
        return {"ok": False, "detail": _scrub(str(exc), [token])[:200]}


TESTS: Dict[str, Callable[[Dict[str, str]], Dict[str, Any]]] = {
    "openrouter": test_openrouter, "gemini": test_gemini, "reviewer": test_reviewer, "stock": test_stock, "seafile": test_seafile,
}


def run_test(name: str) -> Dict[str, Any]:
    if name not in TESTS:
        return {"ok": False, "detail": "Prueba desconocida"}
    env = read_env()
    result = TESTS[name](env)
    result["detail"] = _scrub(str(result.get("detail", "")), [v for k, v in env.items() if "KEY" in k or "TOKEN" in k])
    return result
