#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""visual_query_builder — Titulares compuestos y queries B-Roll/IA semánticas.

Módulo desacoplado (solo stdlib) que:

- Completa/recorta titulares sin dejar colas rotas (`"MEDIR ... EN DOS"`) ni
  partir frases numéricas (`"dos mil veintiséis"`), corrigiendo tildes básicas.
- Construye consultas fotográficas ES→EN concretas ignorando títulos abstractos
  (`"Punto de giro"`, `"El cambio"`) y frases CTA, evitando fondos incoherentes.

Resuelve los hallazgos V-02 (titulares incompletos) y V-03 (B-Roll incoherente).

Ticket: RS-108.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, List, Optional, Set

# Títulos abstractos (normalizados sin tildes) que no aportan valor visual.
ABSTRACT_SPANISH_TITLES: Set[str] = {
    "la situacion", "el problema", "punto de giro", "el cambio", "la verdad",
    "el secreto", "la clave", "la solucion", "conclusion", "cierre",
}

# Palabras que no deben cerrar una línea/titular recortado.
_NO_BREAK = {
    "a", "al", "con", "de", "del", "el", "en", "la", "las", "los", "ni", "o",
    "para", "por", "que", "si", "sin", "su", "sus", "un", "una", "unos", "unas",
    "y", "e", "dos", "tres", "cuatro", "cinco",
}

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

# Corrección de tildes de palabras frecuentes (clave normalizada -> forma correcta).
_ACCENT_FIX = {
    "situacion": "situación", "solucion": "solución", "conclusion": "conclusión",
    "decision": "decisión", "version": "versión", "razon": "razón", "corazon": "corazón",
    "nacion": "nación", "estacion": "estación", "accion": "acción", "atencion": "atención",
    "inversion": "inversión", "gestion": "gestión", "educacion": "educación",
    "informacion": "información", "aplicacion": "aplicación", "generacion": "generación",
    "mayoria": "mayoría", "dia": "día", "pais": "país", "mas": "más", "trafico": "tráfico",
    "pagina": "página", "rapido": "rápido", "tambien": "también", "aqui": "aquí",
    "asi": "así", "cafe": "café", "metricas": "métricas", "metrica": "métrica",
    "graficos": "gráficos", "grafico": "gráfico", "automatico": "automático",
    "publico": "público", "practico": "práctico", "basico": "básico", "tecnico": "técnico",
    "unico": "único", "logico": "lógico", "fisico": "físico", "millon": "millón",
    "aplicaciones": "aplicaciones", "emocion": "emoción", "television": "televisión",
}

_CTA_PATTERNS = [
    r"guarda (este|el) video", r"s[ií]gueme", r"s[ií]gueme para m[aá]s", r"comenta",
    r"dale like", r"comparte", r"suscr[ií]bete", r"link en la bio", r"like y suscr[ií]bete",
]

# Concepto -> consulta fotográfica limpia en inglés.
_CONCEPT_MAP = [
    ({"gato", "gatos", "felino", "michi", "michis"}, "stray cat"),
    ({"lluvia", "lloviendo", "llueve", "lluvioso", "lluviosa"}, "rainy"),
    ({"noche", "nocturno", "nocturna", "nocturnas", "nocturnos"}, "night"),
    ({"nueva york", "new york", "nyc", "manhattan", "york"}, "neon city street night"),
    ({"ciudad", "urbano", "urbana", "urbe", "calle", "calles"}, "city street"),
    ({"ia", "ai", "inteligencia", "algoritmo", "algoritmos", "automatizacion",
      "robot", "chatgpt", "gemini", "modelo", "modelos"}, "modern tech office laptop data workspace"),
    ({"oficina", "trabajo", "trabajadas", "trabajar", "horas", "horario",
      "productividad", "empresa", "negocio", "rentabilidad"}, "modern tech office laptop data workspace"),
    ({"laptop", "portatil", "computadora", "ordenador", "pc", "teclado"}, "laptop keyboard"),
    ({"datos", "metricas", "metrica", "graficos", "grafico", "estadisticas",
      "dashboards", "dashboard"}, "data analytics charts"),
    ({"cafe", "cafeteria", "cafetera"}, "warm cozy coffee shop rain window"),
    ({"dinero", "finanzas", "inversion", "ingresos", "ganancias", "dolar", "dolares"},
     "finance money growth chart"),
    ({"marketing", "ventas", "clientes", "marca", "estrategia"}, "marketing business meeting"),
    ({"cerebro", "mente", "mentalidad", "idea", "ideas"}, "creative idea brainstorming"),
    ({"reloj", "cronometro", "deadline", "plazo"}, "clock time management"),
    ({"crecimiento", "crecer", "subir", "exito", "resultado", "resultados"}, "growth success upward"),
    ({"error", "errores", "fallo", "fallos", "fracaso", "peligro", "riesgo"},
     "problem failure frustration"),
    ({"sol", "atardecer", "amanecer", "dia soleado"}, "sunny golden hour"),
]

_WS = re.compile(r"\s+")
_CLEAN = re.compile(r"[^0-9a-záéíóúüñ ]", re.IGNORECASE)
_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "a",
    "que", "y", "o", "en", "con", "por", "para", "es", "son", "tu", "tus", "su",
    "sus", "mi", "mis", "se", "lo", "como", "mas", "más", "pero", "si", "sin",
    "the", "a", "an", "of", "to", "in", "on", "and", "or", "for", "with",
}


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _clean(text: Any) -> str:
    return _WS.sub(" ", str(text or "").strip())


def _norm(text: Any) -> str:
    return _WS.sub(" ", _CLEAN.sub(" ", _strip_accents(str(text or "").lower()))).strip()


def _core(token: str) -> str:
    return _strip_accents(re.sub(r"[^0-9a-zA-Záéíóúüñ]", "", str(token or "").lower()))


def _is_numberish(token: str) -> bool:
    core = _core(token)
    if not core:
        return False
    return core.isdigit() or core in _NUMBER_WORDS


def _dangling_tail(text: str) -> bool:
    tokens = _clean(text).split()
    if not tokens:
        return False
    last = _core(tokens[-1])
    return last in _NO_BREAK or _is_numberish(last)


def _ok_cut(words: List[str], k: int) -> bool:
    if k <= 0 or k >= len(words):
        return True
    if _core(words[k - 1]) in _NO_BREAK:
        return False
    if _is_numberish(words[k - 1]) and _is_numberish(words[k]):
        return False
    return True


def _fix_accents(text: str) -> str:
    out: List[str] = []
    for word in _clean(text).split():
        core = _core(word)
        fix = _ACCENT_FIX.get(core)
        if fix:
            out.append(fix.upper() if word.isupper() and len(word) > 1 else fix)
        else:
            out.append(word)
    return " ".join(out)


def smart_headline(title: str, fallback_text: str = "", max_chars: int = 44) -> str:
    """Recorta/completa un titular sin dejar colas rotas ni cifras partidas."""
    base = _fix_accents(_clean(title))
    fallback = _fix_accents(_clean(fallback_text))

    if base and fallback and _dangling_tail(base):
        if _norm(fallback).startswith(_norm(base)):
            base = fallback  # completa desde el texto de origen

    src = base or fallback
    if not src:
        return ""
    if len(src) <= max_chars:
        return src

    words = src.split()
    n = len(words)
    full = " ".join(words)
    if len(full) <= max_chars + 8:
        return full  # cabe completo con holgura

    best: Optional[str] = None
    for k in range(1, n):
        candidate = " ".join(words[:k])
        if len(candidate) > max_chars:
            break
        if _ok_cut(words, k):
            best = candidate
    if best:
        return best

    relaxed: Optional[str] = None
    for k in range(1, n):
        candidate = " ".join(words[:k])
        if len(candidate) > max_chars + 8:
            break
        if _ok_cut(words, k):
            relaxed = candidate
    if relaxed:
        return relaxed

    acc = ""
    for word in words:
        trial = (acc + " " + word).strip()
        if len(trial) > max_chars:
            break
        acc = trial
    return acc or words[0]


def _strip_cta(text: str) -> str:
    out = str(text or "")
    for pattern in _CTA_PATTERNS:
        out = re.sub(pattern, " ", out, flags=re.IGNORECASE)
    return out


def _matches(norm_text: str, keywords: Set[str]) -> bool:
    for keyword in keywords:
        if " " in keyword:
            if keyword in norm_text:
                return True
        elif re.search(rf"\b{re.escape(keyword)}\b", norm_text):
            return True
    return False


def build_visual_query(
    topic: str,
    scene_title: str = "",
    scene_text: str = "",
    is_fiction: bool = False,
) -> str:
    """Construye una consulta B-Roll/IA concreta (4-7 tokens en inglés)."""
    parts = [str(topic or ""), str(scene_text or "")]
    if scene_title and _norm(scene_title) not in ABSTRACT_SPANISH_TITLES:
        parts.append(str(scene_title))

    cleaned = _strip_cta(" ".join(parts))
    norm_text = _norm(cleaned)

    phrases: List[str] = []
    for keywords, phrase in _CONCEPT_MAP:
        if phrase not in phrases and _matches(norm_text, keywords):
            phrases.append(phrase)

    tokens: List[str] = []
    for phrase in phrases:
        for token in phrase.split():
            if token not in tokens:
                tokens.append(token)

    if not tokens:
        tokens = [
            _strip_accents(t.lower())
            for t in cleaned.split()
            if _strip_accents(t.lower()) not in _STOPWORDS and len(t) > 3
        ][:4]

    if is_fiction and "cinematic" not in tokens:
        tokens.insert(0, "cinematic")

    # Garantiza entre 4 y 7 tokens concretos.
    for pad in ("modern", "cinematic", "background", "footage"):
        if len(tokens) >= 4:
            break
        if pad not in tokens:
            tokens.append(pad)

    tokens = tokens[:7]
    if not tokens:
        return "minimal abstract background motion"
    return " ".join(tokens)


__all__ = ["ABSTRACT_SPANISH_TITLES", "smart_headline", "build_visual_query"]