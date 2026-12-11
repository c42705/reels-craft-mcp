#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""script_parser — Parseo, normalización y prompts de guiones narrativos para `director_engine`."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import prompt_engine as prompts

try:
    from visual_query_builder import (
        ABSTRACT_SPANISH_TITLES as _ABSTRACT_SPANISH_TITLES,
        build_visual_query as _vqb_build_visual_query,
        smart_headline as _vqb_smart_headline,
    )
except Exception:  # pragma: no cover - fallback defensivo
    _ABSTRACT_SPANISH_TITLES = set()
    _vqb_build_visual_query = None
    _vqb_smart_headline = None

PLATFORMS = {
    "tiktok": {"name": "TikTok", "width": 1080, "height": 1920, "top": 108, "bottom": 500, "right": 120},
    "instagram": {"name": "Instagram Reels", "width": 1080, "height": 1920, "top": 108, "bottom": 320, "right": 120},
}

INTENTS = ("hook", "point", "cta")
WORDS_PER_SECOND = 2.2

LANGUAGE_LABELS = {
    "es": "Español",
    "en": "Inglés (English)",
    "pt": "Portugués",
    "fr": "Francés",
    "it": "Italiano",
    "de": "Alemán",
}

DEFAULT_LABELS = {
    "es": {"hook": "Gancho", "point": "Escena", "cta": "CTA"},
    "en": {"hook": "Hook", "point": "Scene", "cta": "CTA"},
    "pt": {"hook": "Gancho", "point": "Cena", "cta": "CTA"},
}

_GENERIC_TITLE_RE = re.compile(
    r"^(?:hook|gancho|cta|el\s+problema|problema|la\s+soluci[oó]n|soluci[oó]n|"
    r"desarrollo|cierre|intro|introducci[oó]n|conclusi[oó]n|"
    r"(?:escena|scene|cena|punto|point)\s*\d*)$",
    re.IGNORECASE,
)

_ORPHAN_WORDS = frozenset({
    "por", "para", "de", "del", "con", "sin", "si", "y", "o", "a", "en", "que",
    "la", "el", "los", "las", "un", "una", "al", "ni", "pero", "como", "su", "sus",
})

_LITERAL_ACCENTS = {
    "LA SITUACION": "LA SITUACIÓN",
    "ACCION": "ACCIÓN",
    "SIGUE PARA MAS": "SIGUE PARA MÁS",
}

_FICTION_STRONG_RE = re.compile(
    r"\b(cuento|f[áa]bula|gato|perro|personaje|sue[ñn]a|aventura|leyenda|"
    r"ficci[oó]n|narrativa|protagonista|[ée]rase\s+una\s+vez|hab[ií]a\s+una\s+vez|"
    r"fable|fairy\s*tale)\b",
    re.IGNORECASE,
)
_STORY_CHAR_RE = re.compile(
    r"\b(un\s+hombre|una\s+mujer|un\s+ni[ñn]o|una\s+ni[ñn]a|un\s+joven|caminaba|"
    r"so[ñn]aba|viv[ií]a|descubri[oó]|decidi[oó]|protagonista|personaje|bosque|drag[óo]n|m[áa]gico|magia)\b",
    re.IGNORECASE,
)
_INFO_BIZ_TECH_RE = re.compile(
    r"\b(empresa|negocio|ventas|marketing|ux|ui|latam|saas|api|cli|python|c[óo]digo|"
    r"codigo|datos|roi|kpi|automatiza\w*|productividad|estrategia|clientes|costo|precio|tutorial)\b",
    re.IGNORECASE,
)
_PREFIX_STRIP_RE = re.compile(
    r"^(?:t[íi]tulo\s+cin[ée]tico|hook|gancho|cta|escena\s*\d*|punto\s*\d*|clave\s*\d*)\s*[:\-—|]\s*",
    re.IGNORECASE,
)
_ABSTRACT_TITLE_RE = re.compile(
    r"^(?:el\s+cambio|la\s+verdad|el\s+secreto|la\s+clave|dime\s+en\s+los|sigue\s+para|comenta\s+)",
    re.IGNORECASE,
)
_STORY_TONES = (
    "storytelling", "narrativa", "narrativo", "ficción", "ficcion",
    "cuento", "fábula", "fabula", "emotivo", "épico", "epico",
)


def _num(value: Any, default: float, low: Optional[float] = None, high: Optional[float] = None) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        out = float(default)
    if low is not None:
        out = max(low, out)
    if high is not None:
        out = min(high, out)
    return out


def _scene_id(index: int) -> str:
    return f"sc{index + 1:02d}"


def count_words(text: str) -> int:
    return len([w for w in re.split(r"\s+", str(text or "").strip()) if w])


def estimate_scene_duration(text: str, default: float = 4.0) -> float:
    words = count_words(text)
    if words <= 0:
        return round(_num(default, 4.0, 1.5, 30.0), 1)
    est = max(2.0, min(30.0, words / WORDS_PER_SECOND))
    return round(est, 1)


def scenes_to_script(scenes: List[Dict[str, Any]]) -> str:
    """Une el texto hablado de cada escena con doble salto de línea (formato guion narrativo)."""
    parts: List[str] = []
    for sc in scenes or []:
        if not isinstance(sc, dict):
            continue
        copy = sc.get("copy") if isinstance(sc.get("copy"), dict) else {}
        text = str(sc.get("text") if sc.get("text") is not None else copy.get("text") or "").strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def parse_script_to_scenes(raw_text: str, language: str = "es", max_scenes: int = 16) -> List[Dict[str, Any]]:
    """Convierte un guion en párrafos (separados por líneas en blanco) en escenas editables."""
    cleaned = str(raw_text or "").replace("\r\n", "\n").strip()
    if not cleaned:
        return []

    lang = (language or "es").strip().lower()
    labels = DEFAULT_LABELS.get(lang, DEFAULT_LABELS["es"])

    blocks = [b.strip() for b in re.split(r"\n\s*\n+", cleaned) if b.strip()]
    if len(blocks) == 1:
        lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
        if len(lines) > 1:
            blocks = lines

    blocks = blocks[:max(1, min(int(max_scenes), 24))]
    total = len(blocks)
    out: List[Dict[str, Any]] = []
    cursor = 0.0

    for i, block in enumerate(blocks):
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        custom_title = ""
        text = block
        if len(lines) >= 2:
            m = re.match(r"^(?:scene|escena|cena)\s*\d+\s*[—\-:|]\s*(.+)$", lines[0], re.IGNORECASE)
            if m:
                custom_title = m.group(1).strip()[:48]
                text = " ".join(lines[1:]).strip()
            else:
                text = " ".join(lines).strip()

        if i == 0:
            intent = "hook"
            title = custom_title or labels["hook"]
        elif total >= 3 and i == total - 1:
            intent = "cta"
            title = custom_title or labels["cta"]
        else:
            intent = "point"
            title = custom_title or f"{labels['point']} {i + 1}"

        dur = estimate_scene_duration(text)
        start = round(cursor, 3)
        end = round(cursor + dur, 3)
        cursor = end
        out.append({
            "id": _scene_id(i),
            "title": title,
            "intent": intent,
            "text": text,
            "duration": dur,
            "start": start,
            "end": end,
        })
    return out


def normalize_script_scenes(
    raw_scenes: Any,
    fallback_script: str = "",
    language: str = "es",
    max_scenes: int = 16,
) -> Dict[str, Any]:
    """Normaliza una lista de escenas de guion y devuelve escenas + texto completo + métricas."""
    lang = (language or "es").strip().lower()
    labels = DEFAULT_LABELS.get(lang, DEFAULT_LABELS["es"])

    scenes_out: List[Dict[str, Any]] = []
    cursor = 0.0

    if isinstance(raw_scenes, list) and raw_scenes:
        cap = max(1, min(int(max_scenes), 24))
        total = min(len(raw_scenes), cap)
        for i, raw in enumerate(raw_scenes[:cap]):
            if isinstance(raw, str):
                text = raw.strip()
                if not text:
                    continue
                intent = "hook" if i == 0 else ("cta" if total >= 3 and i == total - 1 else "point")
                title = labels["hook"] if intent == "hook" else (labels["cta"] if intent == "cta" else f"{labels['point']} {i + 1}")
                dur = estimate_scene_duration(text)
            elif isinstance(raw, dict):
                copy = raw.get("copy") if isinstance(raw.get("copy"), dict) else {}
                text = str(raw.get("text") if raw.get("text") is not None else copy.get("text") or "").strip()
                if not text:
                    continue
                raw_intent = str(raw.get("intent") or "").strip().lower()
                if raw_intent in INTENTS:
                    intent = raw_intent
                elif i == 0:
                    intent = "hook"
                elif total >= 3 and i == total - 1:
                    intent = "cta"
                else:
                    intent = "point"
                raw_title = str(raw.get("title") or copy.get("title") or "").strip()
                if raw_title:
                    title = raw_title[:48]
                elif intent == "hook":
                    title = labels["hook"]
                elif intent == "cta":
                    title = labels["cta"]
                else:
                    title = f"{labels['point']} {i + 1}"
                if raw.get("duration") is not None:
                    dur = round(_num(raw.get("duration"), estimate_scene_duration(text), 1.5, 30.0), 1)
                elif raw.get("start") is not None and raw.get("end") is not None:
                    span = _num(raw.get("end"), 0) - _num(raw.get("start"), 0)
                    dur = round(span if span >= 1.0 else estimate_scene_duration(text), 1)
                else:
                    dur = estimate_scene_duration(text)
            else:
                continue

            start = round(cursor, 3)
            end = round(cursor + dur, 3)
            cursor = end
            scenes_out.append({
                "id": _scene_id(len(scenes_out)),
                "title": title,
                "intent": intent,
                "text": text,
                "duration": dur,
                "start": start,
                "end": end,
            })

    if not scenes_out and fallback_script:
        scenes_out = parse_script_to_scenes(fallback_script, language=lang, max_scenes=max_scenes)

    full_script = scenes_to_script(scenes_out) or str(fallback_script or "").strip()
    total_words = count_words(full_script)
    total_dur = round(sum(float(s.get("duration") or 0) for s in scenes_out), 1) if scenes_out else estimate_scene_duration(full_script)
    hook_text = scenes_out[0]["text"] if scenes_out else ""
    cta_text = scenes_out[-1]["text"] if len(scenes_out) >= 2 and scenes_out[-1]["intent"] == "cta" else ""

    return {
        "scenes": scenes_out,
        "script": full_script,
        "wordCount": total_words,
        "estimatedDurationSec": int(round(total_dur)),
        "hook": hook_text,
        "cta": cta_text,
    }


def build_narrative_script_prompt(
    topic: str,
    tone: str = "storytelling",
    language: str = "es",
    target_scenes: int = 9,
    target_duration: float = 60.0,
) -> str:
    """Construye un prompt para generar guiones narrativos de micro-storytelling por escenas."""
    lang = (language or "es").strip().lower()
    lang_label = LANGUAGE_LABELS.get(lang, lang)
    n_scenes = int(_num(target_scenes, 9, 3, 14))
    dur = _num(target_duration, 60.0, 12.0, 120.0)
    tone_clean = str(tone or "storytelling").strip()

    return prompts.render(
        "narrative_script",
        topic=topic,
        tone_clean=tone_clean,
        dur=f"{dur:.0f}",
        n_scenes=n_scenes,
        lang_label=lang_label,
        lang=lang,
        dur_int=int(round(dur)),
    )


def _strip_trailing_orphans(text: str) -> str:
    """Elimina palabras huérfanas españolas al final de un titular recortado."""
    words = [w for w in str(text or "").split() if w]
    while len(words) > 1 and words[-1].rstrip(".,;:!?—-\"'“”").lower() in _ORPHAN_WORDS:
        words.pop()
    return " ".join(words)


def _smart_truncate(text: str, max_len: int = 38) -> str:
    """Recorta por límite de palabra completo sin truncar palabras ni dejar huérfanas."""
    s = re.sub(r"\s+", " ", str(text or "").strip())
    if len(s) <= max_len:
        return s
    cut = s[:max_len]
    if not s[max_len].isspace():
        sp = cut.rfind(" ")
        if sp >= int(max_len * 0.45):
            cut = cut[:sp]
    cut = cut.rstrip(" ,.;:-—\"'“”")
    return _strip_trailing_orphans(cut).rstrip(" ,.;:-—\"'“”")


def _clean_visual_headline(title: str, text: str, intent: str, index: int) -> str:
    """Reemplaza etiquetas genéricas/abstractas y evita colas rotas en titulares compuestos."""
    raw_in = re.sub(r"\s+", " ", str(title or "").strip())
    norm_in = raw_in.lower().translate(str.maketrans("áéíóúü", "aeiouu")) if raw_in else ""
    if raw_in and (_GENERIC_TITLE_RE.match(raw_in) or norm_in in _ABSTRACT_SPANISH_TITLES):
        raw_in = ""
    if _vqb_smart_headline is not None:
        candidate = _vqb_smart_headline(raw_in, fallback_text=str(text or ""), max_chars=44)
        if candidate and not _GENERIC_TITLE_RE.match(candidate):
            if intent == "cta" and not raw_in and len(candidate.split()) > 6:
                return "SIGUE PARA MÁS"
            return candidate

    raw_t = _smart_truncate(raw_in, 38)
    if raw_t:
        fixed = _LITERAL_ACCENTS.get(raw_t.upper())
        if fixed:
            if raw_t.isupper():
                raw_t = fixed
            elif raw_t[0].isupper():
                raw_t = fixed[0] + fixed[1:].lower()
            else:
                raw_t = fixed.lower()
    if raw_t and not _GENERIC_TITLE_RE.match(raw_t):
        return raw_t
    cleaned_text = re.sub(r"^[\"'“—\-\s]+", "", str(text or "").strip())
    words = [w for w in cleaned_text.split() if w]
    if len(words) >= 2:
        snippet = _smart_truncate(" ".join(words[:6]), 44)
        snippet = _strip_trailing_orphans(snippet.rstrip(".!?"))
        if snippet:
            return snippet
    if intent == "cta":
        return "SIGUE PARA MÁS"
    return raw_t or f"CLAVE {index + 1}"


def _detect_narrative_fiction(topic: str, tone: str, script: str) -> bool:
    """Detecta si el reel es narrativa/ficción (preferAiImage=True) frente a info/negocio/tech."""
    combined = f"{topic or ''} {script or ''}".strip()
    tone_l = str(tone or "").strip().lower()
    if _FICTION_STRONG_RE.search(combined):
        return True
    has_historia = bool(re.search(r"\bhistoria\b", combined, re.IGNORECASE))
    has_story_ctx = bool(_STORY_CHAR_RE.search(combined))
    if has_story_ctx and (tone_l in _STORY_TONES or "storytelling" in combined.lower()):
        return True
    if has_historia and not _INFO_BIZ_TECH_RE.search(combined):
        if has_story_ctx or tone_l in _STORY_TONES:
            return True
    return False


def _clean_search_query(title: str, text: str, topic: str, is_fiction: bool = False) -> str:
    """Genera una consulta visual concreta para B-roll/IA sin prefijos de plantilla ni frases abstractas."""
    if _vqb_build_visual_query is not None:
        semantic_q = _vqb_build_visual_query(
            topic=topic,
            scene_title=title,
            scene_text=text,
            is_fiction=is_fiction,
        )
        if semantic_q:
            return semantic_q[:80]

    def _strip_prefixes(val: str) -> str:
        cur = re.sub(r"\s+", " ", str(val or "").strip())
        for _ in range(3):
            nxt = _PREFIX_STRIP_RE.sub("", cur).strip()
            if nxt == cur:
                break
            cur = nxt
        return cur.strip(" \"'“”—-:;,.")

    t_clean = _strip_prefixes(title)
    if t_clean and not _GENERIC_TITLE_RE.match(t_clean) and not _ABSTRACT_TITLE_RE.match(t_clean) and len(t_clean.split()) >= 2:
        cand = t_clean
    else:
        t_topic = _strip_prefixes(topic)
        if t_topic and len(t_topic.split()) >= 2:
            cand = t_topic
        else:
            txt_clean = _strip_prefixes(text)
            words = [w for w in txt_clean.split() if w]
            cand = " ".join(words[:8]) if words else "modern minimal lifestyle"
    cand = _smart_truncate(cand, 64)
    cand = _strip_trailing_orphans(cand).strip(" .,:;!?\"'“”—-")
    return cand or _smart_truncate(_strip_prefixes(topic) or "modern minimal lifestyle", 64)
