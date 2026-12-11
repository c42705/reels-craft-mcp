#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prompt_engine — Carga y renderiza prompts externos (no hardcodeados).

Los prompts viven como archivos de texto en `prompts/` (uno por prompt) y se
leen en tiempo de ejecución. Las variables se escriben con la sintaxis
`{{nombre}}` y se sustituyen con `render("nombre", nombre=valor)`.

- Lectura con caché invalidada por `mtime`: editar un prompt no exige reiniciar.
- Sin dependencias externas.
- Si falta un archivo o una variable, lanza `PromptError` con un mensaje claro.

La carpeta se puede reubicar con la variable de entorno `REELS_PROMPTS_DIR`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(os.environ.get("REELS_ROOT") or Path(__file__).resolve().parent).resolve()
PROMPTS_DIR = Path(os.environ.get("REELS_PROMPTS_DIR") or (ROOT / "prompts")).resolve()

_PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_\-]+$")

_cache: Dict[str, Tuple[int, str]] = {}


class PromptError(RuntimeError):
    """Error al cargar o renderizar un prompt externo."""


def _resolve_path(name: str) -> Path:
    clean = str(name or "").strip()
    if clean.endswith(".txt"):
        clean = clean[:-4]
    if not _SAFE_NAME.match(clean):
        raise PromptError(f"Nombre de prompt inválido: {name!r}")
    return PROMPTS_DIR / f"{clean}.txt"


def load(name: str) -> str:
    """Devuelve el texto crudo de un prompt (con caché invalidada por mtime)."""
    path = _resolve_path(name)
    try:
        mtime = path.stat().st_mtime_ns
    except FileNotFoundError:
        raise PromptError(f"No existe el prompt '{name}' (esperado en {path}).")
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PromptError(f"No se pudo leer el prompt '{name}': {exc}")
    _cache[str(path)] = (mtime, text)
    return text


def render(name: str, **values: object) -> str:
    """Carga el prompt `name` y sustituye las variables `{{clave}}`.

    A diferencia de `str.format`, los `{` y `}` literales (por ejemplo en
    ejemplos JSON) se dejan intactos: solo se sustituyen los `{{clave}}`.
    """
    text = load(name)
    missing: List[str] = []

    def _sub(match: "re.Match[str]") -> str:
        key = match.group(1)
        if key not in values:
            missing.append(key)
            return match.group(0)
        return str(values[key])

    out = _PLACEHOLDER.sub(_sub, text)
    if missing:
        unique = ", ".join(sorted(set(missing)))
        raise PromptError(f"Faltan variables para el prompt '{name}': {unique}")
    return out


def exists(name: str) -> bool:
    """Indica si el prompt existe en disco."""
    try:
        return _resolve_path(name).is_file()
    except PromptError:
        return False


def list_prompts() -> List[str]:
    """Lista los nombres de prompt disponibles en el directorio."""
    if not PROMPTS_DIR.is_dir():
        return []
    return sorted(p.stem for p in PROMPTS_DIR.glob("*.txt"))


def clear_cache() -> None:
    """Vacía la caché de prompts en memoria."""
    _cache.clear()
