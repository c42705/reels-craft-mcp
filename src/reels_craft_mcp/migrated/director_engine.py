#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""director_engine — Fase 2: convierte un *brief* en un `SceneGraph` editable.

- Planner **offline** (determinista, sin claves): divide el brief en escenas.
- Planner **Gemini** (si hay API key configurada): planifica guion + escenas y
  cae al offline si falla.

El `SceneGraph` alimenta a `asset_resolver`, que produce un `ProjectPatch`.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from script_parser import (
    DEFAULT_LABELS, INTENTS, LANGUAGE_LABELS, PLATFORMS, WORDS_PER_SECOND,
    _FICTION_STRONG_RE, _GENERIC_TITLE_RE, _INFO_BIZ_TECH_RE, _LITERAL_ACCENTS,
    _ORPHAN_WORDS, _PREFIX_STRIP_RE, _STORY_CHAR_RE,
    _clean_search_query, _clean_visual_headline, _detect_narrative_fiction,
    _num, _scene_id, _smart_truncate, _strip_trailing_orphans,
    build_narrative_script_prompt, count_words, estimate_scene_duration,
    normalize_script_scenes, parse_script_to_scenes, scenes_to_script,
)


def _build_scene(
    index: int, start: float, end: float, intent: str, title: str, text: str, voice: str = "",
) -> Dict[str, Any]:
    kind = "generated_motion" if (index == 0 and intent == "hook") else "card"
    return {
        "id": _scene_id(index),
        "start": start,
        "end": end,
        "intent": intent,
        "copy": {"title": title, "text": text},
        "visual": {"kind": kind, "skill": "hyperframes.title", "prompt": f"título cinético: {title}"},
        "audio": {"voice": voice, "sfx": []},
    }


def _brand(brief: Dict[str, Any]) -> Dict[str, str]:
    brand = brief.get("brand") if isinstance(brief.get("brand"), dict) else {}
    return {
        "accent": str(brand.get("accent") or "#B2DD4C"),
        "primary": str(brand.get("primary") or "#FFFFFF"),
        "ground": str(brand.get("ground") or "#0B1120"),
    }


_STEPS_CUE_RE = re.compile(
    r"(?:^\s*\d+[\.\)\-]|"
    r"\b(?:paso|step|etapa|fase|regla|error|clave|punto|tip|consejo)\s*[#:\d]|"
    r"\b(?:primero|segundo|tercero|pasos|etapas)\b)",
    re.IGNORECASE,
)
_TERMINAL_CUE_RE = re.compile(
    r"\b(?:c[óo]digo|codigo|terminal|cli|bash|python|javascript|typescript|api|"
    r"ia|ai|automatiz\w*|script|prompt|deploy|npx|npm|git|docker|servidor|server|algoritmo|modelo|workflow)\b",
    re.IGNORECASE,
)
_BADGE_CUE_RE = re.compile(
    r"(?:\b\d+\s*%|\b(?:r[ée]cord|impacto|hito|logro|mill[óo]n|millones|resultado|"
    r"garant[ií]a|premium|top\s*\d+|ganador|ahorro|doble|triple)\b)",
    re.IGNORECASE,
)
_VISUAL_CUE_RE = re.compile(
    r"\b(?:gato|perro|persona|gente|hombre|mujer|ni[ñn]o|ni[ñn]a|ciudad|calle|"
    r"oficina|equipo|caf[ée]|mesa|pantalla|laptop|m[óo]vil|coche|carro|casa|"
    r"bosque|playa|mar|monta[ñn]a|noche|cielo|estrella|luna|sol|tejado|"
    r"ventana|lluvia|camino|viaje|robot|cohete|dise[ñn]ador|usuario|cliente)\b",
    re.IGNORECASE,
)


def _assign_scene_visuals(
    scenes: List[Dict[str, Any]],
    topic: str,
    tone: str,
    data_rows: Any,
    brief: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Asigna plantillas visuales diversas, datos y metadatos híbridos a cada escena."""
    if not scenes:
        return scenes
    brief = brief if isinstance(brief, dict) else {}
    full_script = scenes_to_script(scenes)
    if "preferAiImage" in brief and isinstance(brief.get("preferAiImage"), bool):
        prefer_ai = bool(brief["preferAiImage"])
    else:
        prefer_ai = _detect_narrative_fiction(topic, tone, full_script)

    has_data = isinstance(data_rows, list) and len(data_rows) > 0 and len(scenes) > 1
    data_idx = 1 if has_data else None
    cta_idx = (len(scenes) - 1) if (len(scenes) >= 2 and data_idx != len(scenes) - 1) else None

    # 1) Escena 0 (hook)
    sc0 = scenes[0]
    t0 = str((sc0.get("copy") or {}).get("title") or topic or "GANCHO").strip()
    x0 = str((sc0.get("copy") or {}).get("text") or "").strip()
    sq0 = _clean_search_query(t0, x0, topic, is_fiction=prefer_ai)
    sc0["visual"] = {
        "kind": "generated_motion",
        "skill": "hyperframes.title",
        "prompt": f"título cinético: {t0}",
        "searchQuery": sq0,
        "preferAiImage": prefer_ai,
    }

    # 2) Escena de datos (solo si el brief aporta datos)
    if data_idx is not None:
        sd = scenes[data_idx]
        if brief.get("dataTitle"):
            sd["copy"]["title"] = _smart_truncate(str(brief["dataTitle"]), 34)
        td = str((sd.get("copy") or {}).get("title") or "DATOS").strip()
        sd["visual"] = {
            "kind": "data_viz",
            "skill": "hyperframes.chart",
            "data": data_rows,
            "prompt": f"gráfico de datos: {td}",
        }

    # 3) Escena final (CTA)
    if cta_idx is not None:
        sc_last = scenes[cta_idx]
        tl = str((sc_last.get("copy") or {}).get("title") or "SIGUE PARA MÁS").strip()
        xl = str((sc_last.get("copy") or {}).get("text") or tl).strip()
        sc_last["visual"] = {
            "kind": "motion_scene",
            "skill": "motion.scene",
            "primitive": "cta",
            "title": tl,
            "prompt": xl or tl,
            "searchQuery": _clean_search_query(tl, xl, topic, is_fiction=prefer_ai),
            "preferAiImage": prefer_ai,
        }

    # 4) Escenas intermedias con alternancia activa y cuotas estrictas
    inter_indices = [i for i in range(1, len(scenes)) if i != data_idx and i != cta_idx]
    prev_sig: Optional[tuple] = None
    card_count = 0
    consec_cards = 0
    max_cards = (len(scenes) // 2) if len(scenes) >= 4 else len(scenes)

    for pos, idx in enumerate(inter_indices):
        sc = scenes[idx]
        existing_vis = sc.get("visual") if isinstance(sc.get("visual"), dict) else {}
        if existing_vis.get("kind") == "user_footage":
            prev_sig = ("user_footage", None)
            consec_cards = 0
            continue

        copy = sc.get("copy") or {}
        title = str(copy.get("title") or f"CLAVE {idx + 1}").strip()
        text = str(copy.get("text") or title).strip()
        combined = f"{title} {text}"
        sq = _clean_search_query(title, text, topic, is_fiction=prefer_ai)

        # Detectar primitiva idónea de motion_scene si aplica
        if _TERMINAL_CUE_RE.search(combined):
            cue_prim = "terminal"
        elif _STEPS_CUE_RE.search(combined):
            cue_prim = "steps"
        elif _BADGE_CUE_RE.search(combined):
            cue_prim = "badge3d"
        elif _VISUAL_CUE_RE.search(combined) or prefer_ai:
            cue_prim = "visual"
        else:
            cue_prim = ("badge3d", "steps", "visual")[pos % 3]

        can_card = (card_count < max_cards) and (consec_cards < 2)

        # Orden de preferencia contextual + alternancia por posición
        if pos % 3 == 0:
            candidates = [("broll_clean", None), ("motion_scene", cue_prim)]
            if can_card:
                candidates.append(("card", None))
        elif pos % 3 == 1:
            candidates = [("motion_scene", cue_prim), ("broll_clean", None)]
            if can_card:
                candidates.append(("card", None))
        else:
            candidates = []
            if can_card:
                candidates.append(("card", None))
            candidates.extend([("broll_clean", None), ("motion_scene", cue_prim)])

        # Si hay una señal muy fuerte (terminal/steps) y no repite el mismo template anterior, priorízala
        if cue_prim in ("terminal", "steps") and prev_sig != ("motion_scene", cue_prim):
            candidates = [("motion_scene", cue_prim), ("broll_clean", None)] + ([("card", None)] if can_card else [])

        chosen_kind, chosen_prim = candidates[0]
        for cand_kind, cand_prim in candidates:
            if cand_kind == "card" and not can_card:
                continue
            if (cand_kind, cand_prim) != prev_sig:
                chosen_kind, chosen_prim = cand_kind, cand_prim
                break

        # Guardarraíl estricto para >=4 escenas
        if len(scenes) >= 4 and chosen_kind == "card" and (consec_cards >= 2 or card_count >= max_cards):
            chosen_kind = "broll_clean" if prev_sig != ("broll_clean", None) else "motion_scene"
            chosen_prim = cue_prim if chosen_kind == "motion_scene" else None

        if chosen_kind == "card":
            card_count += 1
            consec_cards += 1
            sc["visual"] = {
                "kind": "card",
                "skill": "hyperframes.title",
                "prompt": f"título cinético: {title}",
                "searchQuery": sq,
                "preferAiImage": prefer_ai,
            }
        elif chosen_kind == "motion_scene":
            consec_cards = 0
            prim = chosen_prim or cue_prim
            sc["visual"] = {
                "kind": "motion_scene",
                "skill": "motion.scene",
                "primitive": prim,
                "title": title,
                "prompt": sq if prim == "visual" else f"{title}: {text}"[:120],
                "searchQuery": sq,
                "preferAiImage": prefer_ai,
            }
        else:
            consec_cards = 0
            sc["visual"] = {
                "kind": "broll_clean",
                "prompt": sq,
                "searchQuery": sq,
                "preferAiImage": prefer_ai,
            }
        prev_sig = (chosen_kind, chosen_prim)

    return scenes


def _titles_from_topic(topic: str, count: int) -> List[str]:
    words = [w for w in re.split(r"\s+", topic.strip()) if w]
    chunks: List[str] = []
    if words:
        size = max(1, len(words) // max(1, count))
        for i in range(count):
            part = " ".join(words[i * size:(i + 1) * size]).strip()
            if part:
                chunks.append(_strip_trailing_orphans(_smart_truncate(part.upper(), 34)))
    while len(chunks) < count:
        chunks.append(f"PUNTO CLAVE {len(chunks) + 1}")
    return chunks[:count]


def offline_plan(brief: Dict[str, Any], options: Dict[str, Any]) -> Dict[str, Any]:
    """Planner determinista sin dependencias externas."""
    platform = str(brief.get("platform") or "tiktok").lower()
    fmt = PLATFORMS.get(platform, PLATFORMS["tiktok"])
    duration = _num(brief.get("duration"), 20.0, 6.0, 120.0)
    max_scenes = int(_num(options.get("maxScenes"), 12, 1, 16))

    topic = str(brief.get("topic") or brief.get("title") or "Tu idea").strip()
    language = str(brief.get("language") or "es")
    tone = str(brief.get("tone") or "storytelling")
    voice = str(brief.get("voice") or "")

    # Si el brief incluye un guion explícito o párrafos separados por línea en blanco,
    # conviértelo directamente en escenas narrativas editables.
    raw_script = str(brief.get("script") or "").strip()
    if not raw_script and "\n\n" in topic:
        raw_script = topic

    scenes: List[Dict[str, Any]] = []
    if raw_script:
        parsed_scenes = parse_script_to_scenes(raw_script, language=language, max_scenes=max_scenes)
        if parsed_scenes:
            for i, psc in enumerate(parsed_scenes):
                intent = psc["intent"]
                text = psc["text"]
                title = _clean_visual_headline(psc["title"], text, intent, i)
                scenes.append(_build_scene(i, psc["start"], psc["end"], intent, title, text, voice))
            duration = round(scenes[-1]["end"], 3)

    if not scenes:
        count = int(_num(brief.get("scenes"), round(duration / 4.0), 2, max_scenes))
        count = max(2, min(count, max_scenes))
        seg = duration / count
        titles = _titles_from_topic(topic, max(0, count - 2))

        for i in range(count):
            start = round(i * seg, 3)
            end = round((i + 1) * seg, 3)
            if i == 0:
                intent = "hook"
                title = _clean_visual_headline(str(brief.get("hook") or topic).upper(), str(brief.get("hookText") or topic), intent, i)
                text = str(brief.get("hookText") or f"{topic}. Quédate a verlo.")
            elif i == count - 1:
                intent = "cta"
                title = _clean_visual_headline(str(brief.get("cta") or "SIGUE PARA MÁS").upper(), str(brief.get("ctaText") or ""), intent, i)
                text = str(brief.get("ctaText") or "Sígueme para más contenido como este.")
            else:
                intent = "point"
                raw_pt = titles[i - 1] if (i - 1) < len(titles) else f"PUNTO {i}"
                title = _smart_truncate(raw_pt, 38)
                text = f"{title.title()}."
            scenes.append(_build_scene(i, start, end, intent, title, text, voice))

    # Copy explícito por escena (opcional; no requiere Gemini).
    points = brief.get("points")
    if isinstance(points, list) and points:
        pi = 0
        for sc in scenes:
            if sc["intent"] != "point":
                continue
            item = points[pi] if pi < len(points) else None
            pi += 1
            if isinstance(item, dict):
                sc["copy"]["title"] = _smart_truncate(str(item.get("title") or sc["copy"]["title"]), 38)
                sc["copy"]["text"] = str(item.get("text") or sc["copy"]["text"])
            elif isinstance(item, str):
                sc["copy"]["title"] = _smart_truncate(item, 38)
                sc["copy"]["text"] = item

    # Asigna plantillas visuales diversas, datos y metadatos híbridos (nunca inventa datos).
    data_rows = brief.get("data")
    _assign_scene_visuals(scenes, topic, tone, data_rows, brief)

    full_script = scenes_to_script(scenes)
    return {
        "version": 1,
        "planner": "offline",
        "platform": platform,
        "script": full_script,
        "wordCount": count_words(full_script),
        "canvas": {"width": fmt["width"], "height": fmt["height"], "fps": int(_num(brief.get("fps"), 30, 12, 60))},
        "safeAreas": {"top": fmt["top"], "bottom": fmt["bottom"], "right": fmt["right"]},
        "brief": {
            "topic": topic, "tone": tone, "language": language,
            "duration": duration, "brand": _brand(brief),
        },
        "scenes": scenes,
    }


def _gemini_plan(brief: Dict[str, Any], options: Dict[str, Any]) -> Dict[str, Any]:
    """Planner con Gemini (requiere API key). Lanza excepción si no se puede."""
    import gemini_engine as ge  # import perezoso (evita ciclos)

    if not ge.is_configured():
        raise RuntimeError("Gemini no está configurado.")

    platform = str(brief.get("platform") or "tiktok").lower()
    fmt = PLATFORMS.get(platform, PLATFORMS["tiktok"])
    duration = _num(brief.get("duration"), 45.0, 6.0, 120.0)
    max_scenes = int(_num(options.get("maxScenes"), 12, 1, 16))
    requested_scenes = int(_num(brief.get("scenes"), min(9, max_scenes), 3, max_scenes))
    language = str(brief.get("language") or "es").strip().lower()
    tone = str(brief.get("tone") or "storytelling").strip()
    topic = str(brief.get("topic") or brief.get("title") or "").strip()
    brand = _brand(brief)

    prompt = build_narrative_script_prompt(
        topic=topic,
        tone=tone,
        language=language,
        target_scenes=requested_scenes,
        target_duration=duration,
    )

    raw = ge.generate_text_with_fallback(prompt)
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw)
    parsed = json.loads(raw)

    raw_scenes = parsed.get("scenes") if isinstance(parsed, dict) else None
    fallback_script = str(parsed.get("script") or "") if isinstance(parsed, dict) else ""
    norm = normalize_script_scenes(raw_scenes, fallback_script=fallback_script, language=language, max_scenes=max_scenes)
    if not norm["scenes"]:
        raise RuntimeError("Gemini no devolvió escenas válidas.")

    voice = str(brief.get("voice") or "")
    scenes: List[Dict[str, Any]] = []
    for i, sc in enumerate(norm["scenes"]):
        intent = sc["intent"]
        text = sc["text"]
        title = _clean_visual_headline(sc["title"], text, intent, i)
        scenes.append(_build_scene(i, sc["start"], sc["end"], intent, title, text, voice))

    _assign_scene_visuals(scenes, topic, tone, brief.get("data"), brief)
    total_dur = round(scenes[-1]["end"], 3) if scenes else duration
    return {
        "version": 1,
        "planner": "gemini",
        "title": str(parsed.get("title") or topic or "Reel")[:80],
        "hook": str(parsed.get("hook") or norm["hook"] or ""),
        "cta": str(parsed.get("cta") or norm["cta"] or ""),
        "script": norm["script"],
        "wordCount": norm["wordCount"],
        "platform": platform,
        "canvas": {"width": fmt["width"], "height": fmt["height"], "fps": int(_num(brief.get("fps"), 30, 12, 60))},
        "safeAreas": {"top": fmt["top"], "bottom": fmt["bottom"], "right": fmt["right"]},
        "brief": {
            "topic": topic,
            "tone": tone,
            "language": language,
            "duration": total_dur, "brand": brand,
        },
        "scenes": scenes,
    }


def plan(brief: Dict[str, Any], options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """brief → SceneGraph. Usa Gemini si está disponible y no se desactiva."""
    brief = brief or {}
    options = options or {}
    use_gemini = options.get("useGemini")
    if use_gemini is None:
        try:
            import gemini_engine as ge
            use_gemini = ge.is_configured()
        except Exception:
            use_gemini = False
    if use_gemini:
        try:
            return _gemini_plan(brief, options)
        except Exception:
            graph = offline_plan(brief, options)
            graph["planner"] = "offline-fallback"
            return graph
    return offline_plan(brief, options)


def validate_scene_graph(graph: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not isinstance(graph, dict):
        return ["El SceneGraph no es un objeto"]
    scenes = graph.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("Faltan escenas")
        return errors
    for sc in scenes:
        if not isinstance(sc, dict):
            errors.append("Escena inválida")
            continue
        if _num(sc.get("end"), 0) <= _num(sc.get("start"), 0):
            errors.append(f"Escena {sc.get('id')} con tiempos inválidos")
    return errors
