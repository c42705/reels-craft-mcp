"""What the studio asks each user, and where it keeps it: the user's own `.env`, never shared.

A secret is written to the file but never sent back to the page: the page only learns whether it is set.
"""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[3]
ENV_FILE = Path(os.environ.get("REELS_ENV_FILE") or (REPO / ".env"))
CHEAP_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"

# Each section is one step of the wizard. `test` names the check in services.py.
SECTIONS: List[Dict[str, Any]] = [
    {
        "id": "usuario", "title": "Tú", "intro": "Tu nombre aparece en el registro común cuando trabajas un SOC, para que el equipo sepa quién lo lleva.",
        "fields": [
            {"key": "REELS_USER_NAME", "label": "Tu nombre", "required": True, "placeholder": "Ana"},
            {"key": "REELS_OS", "label": "Sistema operativo", "choices": ["linux", "windows", "macos"], "choiceLabels": {"linux": "Linux", "windows": "Windows", "macos": "macOS"}},
        ],
    },
    {
        "id": "modelo", "title": "Modelo de lenguaje", "test": "openrouter",
        "intro": "El director creativo es una inteligencia artificial que trabaja dentro de OpenCode, un programa que ya revisamos en «Tu equipo». Necesitas una clave de OpenRouter: con una sola cuenta das acceso a muchos modelos y pagas solo lo que usas.",
        "fields": [
            {"key": "OPENROUTER_API_KEY", "label": "Clave de OpenRouter", "secret": True, "required": True,
             "how": "Entra en openrouter.ai, crea una cuenta, añade saldo en Credits y crea una clave en Keys.", "link": "https://openrouter.ai/keys"},
            {"key": "REELS_MODEL_MAIN", "label": "Modelo principal (director creativo)", "default": CHEAP_MODEL, "models": True,
             "help": "Decide el plan creativo. Uno más capaz da mejores ideas y cuesta más."},
            {"key": "REELS_MODEL_CHEAP", "label": "Modelo económico (tareas sencillas)", "default": CHEAP_MODEL, "models": True},
        ],
    },
    {
        "id": "ayudantes", "title": "Visión e imágenes", "test": "gemini",
        "intro": "La detección de caras y manos funciona en tu equipo, sin clave. Gemini es opcional: revisa fotogramas y, con Nano Banana, genera imágenes. El audio del cliente nunca se envía.",
        "fields": [
            {"key": "GEMINI_API_KEY", "label": "Clave de Gemini (opcional)", "secret": True,
             "how": "Entra en Google AI Studio con tu cuenta de Google y pulsa «Create API key».", "link": "https://aistudio.google.com/apikey"},
            {"key": "REELS_IMAGE_MODEL", "label": "Generador de imágenes", "default": "gemini-2.5-flash-image",
             "choices": ["gemini-2.5-flash-image", "ninguno"],
             "choiceLabels": {"gemini-2.5-flash-image": "Nano Banana (de Google)", "ninguno": "Ninguno"},
             "help": "Nano Banana usa la misma clave de Gemini."},
        ],
    },
    {
        "id": "revisor", "title": "Revisor", "test": "reviewer",
        "intro": "Un segundo agente mira los fotogramas y los renders antes de que tú apruebes: encuentra cortes bruscos, subtítulos "
                 "desfasados y cosas fuera de cuadro que el control automático no ve. Lo mejor es Antigravity con tu cuenta de Google "
                 "(no gasta saldo de OpenRouter). Si no lo tienes, un agente de OpenCode con un modelo que ve imágenes hace lo mismo con "
                 "tu clave de OpenRouter. Sin revisor solo queda el control automático del motor.",
        "fields": [
            {"key": "REELS_REVIEWER", "label": "Quién revisa", "default": "antigravity", "choices": ["antigravity", "opencode", "ninguno"],
             "choiceLabels": {"antigravity": "Antigravity con tu cuenta de Google (recomendado)",
                              "opencode": "Agente de OpenCode con un modelo que ve imágenes",
                              "ninguno": "Nadie: solo el control automático"},
             "how": "Para Antigravity: instala Antigravity desde su web, abre una terminal, escribe agy e inicia sesión con tu cuenta de Google. "
                    "Necesita también Node 18 o superior.",
             "link": "https://antigravity.google/download", "howLabel": "Cómo instalar Antigravity"},
            {"key": "REELS_REVIEW_MODEL", "label": "Modelo del revisor (solo para el agente de OpenCode)", "default": "openrouter/google/gemini-2.5-flash",
             "models": True, "showWhen": {"key": "REELS_REVIEWER", "value": "opencode"},
             "help": "Tiene que ver imágenes (por ejemplo «gemini»). Uno barato basta: solo mira y comenta."},
        ],
    },
    {
        "id": "stock", "title": "Videos de stock", "test": "stock",
        "intro": "Para el B-roll, los videos de apoyo que se intercalan con la persona. Basta con una clave; con más hay más opciones. Las tres son gratuitas.",
        "fields": [
            {"key": "PEXELS_API_KEY", "label": "Clave de Pexels", "secret": True, "link": "https://www.pexels.com/api/new/",
             "how": "Crea una cuenta en Pexels y pide la clave en «Your API Key»."},
            {"key": "PIXABAY_API_KEY", "label": "Clave de Pixabay", "secret": True, "link": "https://pixabay.com/api/docs/",
             "how": "Con la sesión iniciada, la clave aparece en la documentación de la API."},
            {"key": "UNSPLASH_ACCESS_KEY", "label": "Clave de Unsplash (fotos)", "secret": True, "link": "https://unsplash.com/oauth/applications",
             "how": "Crea una aplicación y copia la «Access Key»."},
        ],
    },
    {
        "id": "seafile", "title": "Seafile", "test": "seafile",
        "intro": "De aquí salen los videos grabados y aquí se suben los proyectos aprobados. También guarda el registro común para no trabajar dos veces el mismo SOC.",
        "fields": [
            {"key": "SEAFILE_URL", "label": "Dirección del servidor", "placeholder": "https://…", "required": True},
            {"key": "SEAFILE_TOKEN", "label": "Clave de acceso de Seafile (token)", "secret": True, "required": True,
             "how": "En Seafile: tu avatar → Ajustes → «Web API Auth Token» → Generar. Copia el token."},
            {"key": "SEAFILE_RAW_LIBRARY", "label": "Biblioteca de los videos grabados", "default": "Public"},
            {"key": "SEAFILE_RAW_PATH", "label": "Carpeta de los videos grabados", "placeholder": "/Carpeta/Videos Grabados"},
            {"key": "SEAFILE_EXPORT_LIBRARY", "label": "Biblioteca de destino", "default": "Public"},
            {"key": "SEAFILE_EXPORT_ROOT", "label": "Carpeta de destino", "default": "/REEL-IA-CRAFT"},
        ],
    },
]

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
FIELDS = {f["key"]: f for s in SECTIONS for f in s["fields"]}


def read_env(path: Optional[Path] = None) -> Dict[str, str]:
    path = path or ENV_FILE
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def _quote(v: str) -> str:
    return f'"{v}"' if re.search(r"[\s#\"']", v) else v


def write_env(values: Dict[str, str], path: Optional[Path] = None) -> None:
    """Set keys in the .env, keeping every other line and comment. An empty value removes the key."""
    path = path or ENV_FILE
    for k, v in values.items():
        if not KEY_RE.match(k) or "\n" in str(v) or "\r" in str(v):
            raise ValueError(f"Valor no válido para {k}")
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    pending = dict(values)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in pending:
            v = pending.pop(key)
            if v != "":
                out.append(f"{key}={_quote(v)}")
            continue
        out.append(line)
    out += [f"{k}={_quote(v)}" for k, v in pending.items() if v != ""]
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)  # only this user can read the keys
    except OSError:
        pass
    tmp.replace(path)


def public_view(path: Optional[Path] = None) -> Dict[str, Any]:
    """The settings as the page may see them: values of plain fields, and only `set` for secrets."""
    env = read_env(path)
    view = {}
    for key, f in FIELDS.items():
        value = env.get(key, "")
        view[key] = {"set": bool(value)} if f.get("secret") else {"value": value or f.get("default", ""), "set": bool(value)}
    return view


def save_from_page(data: Dict[str, Any], path: Optional[Path] = None) -> Dict[str, Any]:
    """Only known keys. A secret left empty on the page keeps its stored value; `clear` lists keys to remove."""
    updates: Dict[str, str] = {}
    for key, value in (data.get("values") or {}).items():
        f = FIELDS.get(key)
        if not f:
            continue
        value = str(value or "").strip()
        if f.get("secret") and not value:
            continue
        if f.get("choices") and value and value not in f["choices"]:
            raise ValueError(f"{f['label']}: elige una de las opciones")
        updates[key] = value
    for key in data.get("clear") or []:
        if key in FIELDS:
            updates[key] = ""
    write_env(updates, path)
    return public_view(path)


def missing_required(path: Optional[Path] = None) -> List[str]:
    env = read_env(path)
    return [k for k, f in FIELDS.items() if f.get("required") and not env.get(k)]


def environment(path: Optional[Path] = None) -> Dict[str, str]:
    """os.environ plus the user's .env, for the processes the studio starts."""
    env = dict(os.environ)
    env.update({k: v for k, v in read_env(path).items() if v})
    return env
