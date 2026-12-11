#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""subtitle_layout — Segmentador inteligente de subtítulos/karaoke (anti-huérfanas).

Módulo desacoplado (solo stdlib) que evita el corte mecánico por caracteres
fijo: equilibra líneas, agrupa palabras en cues legibles sin cerrar en
preposiciones/artículos/números, y calcula el `MarginV` seguro por plataforma.

Resuelve los hallazgos V-01 (palabras huérfanas) y V-06 (posición TikTok).

Ticket: RS-107.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

# Preposiciones, artículos, conjunciones, posesivos/pronombres cortos y
# cuantificadores numéricos que nunca deben cerrar una línea o un cue.
NO_BREAK_AFTER = {
    "a", "al", "con", "de", "del", "el", "en", "la", "las", "los", "ni", "o",
    "para", "por", "que", "si", "sin", "su", "sus", "un", "una", "unos", "unas",
    "y", "e", "dos", "tres", "cuatro", "cinco",
    "tu", "tus", "mi", "mis", "me", "te", "se", "lo", "le", "nos",
}

# Palabras numéricas (sin tildes) para no partir cifras compuestas ("dos mil").
_NUMBER_WORDS = {
    "un", "uno", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho",
    "nueve", "diez", "once", "doce", "trece", "catorce", "quince", "dieciseis",
    "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidos",
    "veintitres", "veinticuatro", "veinticinco", "veintiseis", "veintisiete",
    "veintiocho", "veintinueve", "treinta", "cuarenta", "cincuenta", "sesenta",
    "setenta", "ochenta", "noventa", "cien", "ciento", "doscientos", "trescientos",
    "cuatrocientos", "quinientos", "seiscientos", "setecientos", "ochocientos",
    "novecientos", "mil", "millon", "millones",
}

_WORD_CLEAN = re.compile(r"[^0-9a-záéíóúüñ]", re.IGNORECASE)
_WS = re.compile(r"\s+")


def _normalize(text: Any) -> str:
    return _WS.sub(" ", str(text or "").strip())


def _core(token: str) -> str:
    return _WORD_CLEAN.sub("", str(token or "")).lower()


def _is_numberish(token: str) -> bool:
    core = _core(token)
    if not core:
        return False
    if core.isdigit():
        return True
    return core in _NUMBER_WORDS


def _would_orphan(words: List[str], split_index: int) -> bool:
    """¿Cortar tras `words[split_index-1]` deja una cola colgante?"""
    if split_index <= 0 or split_index >= len(words):
        return False
    tail = _core(words[split_index - 1])
    if tail in NO_BREAK_AFTER:
        return True
    if _is_numberish(words[split_index - 1]) and _is_numberish(words[split_index]):
        return True
    return False


def balance_subtitle_lines(
    text: str, max_chars_per_line: int = 24, max_lines: int = 2
) -> List[str]:
    """Divide `text` en líneas equilibradas sin partir palabras ni dejar huérfanas."""
    words = _normalize(text).split()
    if not words:
        return []
    if max_lines <= 1 or len(words) == 1:
        return [" ".join(words)]

    full = " ".join(words)
    if len(full) <= max_chars_per_line:
        return [full]

    n = len(words)
    soft = max_chars_per_line + 4
    best = None  # (score, split_index)
    for i in range(1, n):
        line1 = " ".join(words[:i])
        line2 = " ".join(words[i:])
        score = abs(len(line1) - len(line2))
        if len(line1) > soft:
            score += (len(line1) - soft) * 6
        if len(line2) > soft:
            score += (len(line2) - soft) * 6
        if _would_orphan(words, i):
            score += 1000
        if best is None or score < best[0]:
            best = (score, i)

    if best is None:
        return [" ".join(words[:1]), " ".join(words[1:])]
    i = best[1]
    return [" ".join(words[:i]), " ".join(words[i:])]


def _emit_cue(chunk: List[Dict[str, Any]], max_chars: int) -> Dict[str, Any]:
    tokens = [str(w.get("w")).strip() for w in chunk]
    text = " ".join(tokens)
    start = float(chunk[0].get("start") or 0.0)
    end = float(chunk[-1].get("end") or start)
    lines = balance_subtitle_lines(
        text, max_chars_per_line=max(12, max_chars // 2 + 2), max_lines=2
    )
    words = []
    for w in chunk:
        ws = float(w.get("start") or 0.0)
        we = float(w.get("end") or ws)
        words.append({"w": str(w.get("w")).strip(), "start": round(ws, 3), "end": round(we, 3)})
    return {
        "start": round(start, 3),
        "end": round(max(start + 0.05, end), 3),
        "text": text,
        "lines": lines,
        "words": words,
    }


def group_word_cues(
    words: List[Dict[str, Any]],
    max_chars: int = 34,
    max_words: int = 6,
    max_dur: float = 2.6,
) -> List[Dict[str, Any]]:
    """Agrupa palabras en cues de subtítulo evitando cerrar en NO_BREAK_AFTER."""
    clean = [
        w for w in (words or [])
        if isinstance(w, dict) and str(w.get("w") or "").strip()
    ]
    clean.sort(key=lambda w: float(w.get("start") or 0.0))

    cues: List[Dict[str, Any]] = []
    i = 0
    n = len(clean)
    while i < n:
        j = i
        while j < n:
            trial = clean[i:j + 1]
            text = " ".join(str(x.get("w")).strip() for x in trial)
            dur = float(trial[-1].get("end") or 0.0) - float(trial[0].get("start") or 0.0)
            if len(trial) > max_words or len(text) > max_chars or dur > max_dur:
                break
            j += 1
        if j == i:
            j = i + 1  # garantiza avance
        # No cerrar el cue sobre una palabra que no puede quedar al final.
        while j - 1 > i and _core(clean[j - 1].get("w")) in NO_BREAK_AFTER:
            j -= 1
        cues.append(_emit_cue(clean[i:j], max_chars))
        i = j
    return cues


_BASE_MARGIN_V = {"tiktok": 430, "instagram_reels": 340, "youtube_shorts": 380}


def recommended_margin_v(platform: str = "tiktok", canvas_h: int = 1920) -> int:
    """`MarginV` seguro (px) para subtítulos según plataforma, escalado a `canvas_h`."""
    key = str(platform or "tiktok").strip().lower()
    base = _BASE_MARGIN_V.get(key, _BASE_MARGIN_V["tiktok"])
    height = int(canvas_h or 1920)
    return int(round(base * (height / 1920.0)))


__all__ = [
    "NO_BREAK_AFTER",
    "balance_subtitle_lines",
    "group_word_cues",
    "recommended_margin_v",
]