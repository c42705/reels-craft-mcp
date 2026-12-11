#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Motor IA Google Gemini para Reels Studio 2.0 (Stargety) — fachada (RS-115).

`gemini_config.py` contiene configuración/modelos Pydantic/cliente; este módulo
añade las tareas IA y re-exporta todo `gemini_config` para mantener
`import gemini_engine as ge` 100% compatible.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import time
from pathlib import Path
from typing import List  # noqa: F401

import illustrations_engine as ie
import prompt_engine as prompts
from gemini_config import (  # noqa: F401  (re-export intencional)
    ROOT,
    DATA_DIR,
    CONFIG_FILE,
    DEFAULT_TEXT_MODEL,
    FALLBACK_TEXT_MODELS,
    DEFAULT_TRANSCRIBE_MODEL,
    DEFAULT_IMAGE_MODEL,
    FALLBACK_IMAGE_MODELS,
    LANGUAGE_NAMES,
    CorrectedCueItem,
    CorrectedSrtResponse,
    TranscribedSegmentItem,
    TranscribedAudioResponse,
    CreativeCardItem,
    ReelCreativePackResponse,
    GeneratedSvgResponse,
    mask_api_key,
    load_raw_config,
    get_public_config,
    is_configured,
    save_gemini_config,
    get_client,
    get_text_model_cascade,
    run_interaction_with_fallback,
    generate_text_with_fallback,
    test_connection,
)


def refine_srt_cues_with_gemini(
    cues: List[dict],
    language: str = "es",
    context_hint: str = "",
) -> List[dict]:
    """Corrige/traduce subtítulos al `language` objetivo con Structured Output,
    preservando los tiempos `start`/`end` intactos."""
    if not cues:
        return cues
    client = get_client()
    cfg = load_raw_config()
    model_name = cfg.get("textModel") or DEFAULT_TEXT_MODEL

    payload_items = [
        {"index": i, "text": str(c.get("text") or "").strip()}
        for i, c in enumerate(cues)
    ]

    target_lang = (language or "es").strip().lower()
    lang_label = LANGUAGE_NAMES.get(target_lang, target_lang)

    if target_lang == "auto":
        lang_rule = prompts.render("srt_refine_lang_auto")
    else:
        lang_rule = prompts.render("srt_refine_lang_target", lang_label=lang_label, target_lang=target_lang)

    prompt = prompts.render(
        "srt_refine",
        lang_rule=lang_rule,
        last_index=len(cues) - 1,
        context_line=(f"Contexto adicional del video: {context_hint}" if context_hint else ""),
        cues_json=json.dumps(payload_items, ensure_ascii=False),
    )

    interaction, active_model = run_interaction_with_fallback(
        client=client,
        input_payload=prompt,
        preferred_model=model_name,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": CorrectedSrtResponse.model_json_schema(),
        },
    )

    parsed = CorrectedSrtResponse.model_validate_json(interaction.output_text)
    text_by_idx = {item.index: item.text.strip() for item in parsed.cues if item.text.strip()}

    refined = []
    for i, c in enumerate(cues):
        new_c = dict(c)
        if i in text_by_idx:
            new_c["text"] = text_by_idx[i]
        refined.append(new_c)
    return refined


def transcribe_audio_with_gemini(
    wav_path: Path,
    duration: float,
    language: str = "es",
) -> List[dict]:
    """Transcribe audio multimodal (WAV/MP3) y devuelve segmentos con timestamps."""
    client = get_client()
    cfg = load_raw_config()
    model_name = cfg.get("textModel") or DEFAULT_TEXT_MODEL

    audio_bytes = wav_path.read_bytes()
    b64_audio = base64.b64encode(audio_bytes).decode("utf-8")

    target_lang = (language or "es").strip().lower()
    lang_label = LANGUAGE_NAMES.get(target_lang, target_lang)

    if target_lang == "auto":
        lang_hint = prompts.render("transcribe_lang_auto")
    else:
        lang_hint = prompts.render("transcribe_lang_target", lang_label=lang_label, target_lang=target_lang)

    prompt = prompts.render(
        "transcribe",
        duration=f"{duration:.2f}",
        lang_hint=lang_hint,
        lang_label=lang_label,
    )

    interaction = client.interactions.create(
        model=model_name,
        input=[
            {"type": "text", "text": prompt},
            {"type": "audio", "data": b64_audio, "mime_type": "audio/wav"},
        ],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": TranscribedAudioResponse.model_json_schema(),
        },
        store=False,
    )

    parsed = TranscribedAudioResponse.model_validate_json(interaction.output_text)
    cues = []
    for seg in parsed.segments:
        txt = (seg.text or "").strip()
        if not txt:
            continue
        st = max(0.0, min(duration, float(seg.start_sec)))
        en = max(st + 0.35, min(duration, float(seg.end_sec)))
        cues.append({"start": round(st, 3), "end": round(en, 3), "text": txt})
    return cues


def generate_creative_pack_with_gemini(
    cues: List[dict],
    duration: float = 15.0,
    topic_prompt: str = "",
    language: str = "es",
) -> dict:
    """Genera ganchos A/B, etiqueta, CTA y tarjetas visuales sincronizadas."""
    client = get_client()
    cfg = load_raw_config()
    model_name = cfg.get("textModel") or DEFAULT_TEXT_MODEL

    transcript_lines = []
    for c in (cues or []):
        st = float(c.get("start", 0.0))
        en = float(c.get("end", st + 1.5))
        txt = str(c.get("text") or "").strip()
        if txt:
            transcript_lines.append(f"[{st:.1f}s - {en:.1f}s] {txt}")

    transcript_block = "\n".join(transcript_lines) if transcript_lines else "(Sin transcripción previa; genera a partir de la temática indicada)"
    available_icons = list(ie.ILLUSTRATION_CATALOG.keys()) + ["stargety_iso_white", "stargety_iso_dark"]

    target_lang = (language or "es").strip().lower()
    lang_label = LANGUAGE_NAMES.get(target_lang, target_lang)

    if target_lang == "auto":
        lang_instruction = prompts.render("creative_pack_lang_auto")
    else:
        lang_instruction = prompts.render("creative_pack_lang_target", lang_label=lang_label, target_lang=target_lang)

    prompt = prompts.render(
        "creative_pack",
        duration=f"{duration:.1f}",
        lang_instruction=lang_instruction,
        available_icons=", ".join(available_icons),
        topic_line=(f"Indicación o temática específica del usuario: {topic_prompt}" if topic_prompt else ""),
        transcript_block=transcript_block,
        lang_label=lang_label,
        max_card_end=f"{max(3.0, duration - 0.5):.1f}",
    )

    interaction, active_model = run_interaction_with_fallback(
        client=client,
        input_payload=prompt,
        preferred_model=model_name,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": ReelCreativePackResponse.model_json_schema(),
        },
    )

    pack = ReelCreativePackResponse.model_validate_json(interaction.output_text)
    cards_out = []
    for idx, c in enumerate(pack.cards, start=1):
        icon_k = c.icon if (c.icon in ie.ILLUSTRATION_CATALOG or c.icon in ie.STARGETY_BRAND_ASSETS) else "sparkles"
        cards_out.append({
            "icon": icon_k,
            "title": c.title.strip(),
            "badge": (c.badge or f"{idx:02d}").strip(),
            "start": round(float(c.start), 2),
            "end": round(float(c.end), 2),
            "visual_concept": c.visual_concept.strip(),
        })

    return {
        "hooks": [h.strip() for h in pack.hooks if h.strip()],
        "hookTag": (pack.hook_tag or "").strip(),
        "hookIcon": pack.hook_icon if (pack.hook_icon in ie.ILLUSTRATION_CATALOG or pack.hook_icon in ie.STARGETY_BRAND_ASSETS) else "sparkles",
        "ctaText": (pack.cta_text or "").strip(),
        "ctaTag": (pack.cta_tag or "").strip(),
        "cards": cards_out,
        "model": model_name,
    }


def _sanitize_svg(svg_raw: str) -> str:
    s = (svg_raw or "").strip()
    m = re.search(r"<svg[\s\S]*?</svg>", s, re.IGNORECASE)
    if m:
        s = m.group(0)
    s = re.sub(r"<script[\s\S]*?</script>", "", s, flags=re.IGNORECASE)  # seguridad
    if "xmlns=" not in s:
        s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return s


def generate_visual_element_with_gemini(
    prompt_concept: str,
    visual_type: str = "svg_icon",
    accent_hex: str = "#B2DD4C",
) -> dict:
    """Genera un icono SVG (rasterizado a PNG 512x512) o una ilustración PNG con IA."""
    concept = (prompt_concept or "").strip()
    if not concept:
        raise RuntimeError("Escribe una descripción del icono o elemento visual que deseas generar.")

    ie.ensure_dirs()
    client = get_client()
    cfg = load_raw_config()
    slug = re.sub(r"[^\w\-]", "_", concept.lower())[:24].strip("_") or "ai_icon"
    stamp = int(time.time() % 100000)

    if visual_type == "raster_image":
        img_model = cfg.get("imageModel") or DEFAULT_IMAGE_MODEL
        img_prompt = prompts.render("visual_image", concept=concept, accent_hex=accent_hex)
        img_models = [cfg.get("imageModel") or DEFAULT_IMAGE_MODEL]
        for im in FALLBACK_IMAGE_MODELS:
            if im not in img_models:
                img_models.append(im)
        interaction = None
        used_img_model = img_models[0]
        for im in img_models:
            try:
                interaction = client.interactions.create(
                    model=im,
                    input=img_prompt,
                    store=False,
                )
                if interaction and interaction.output_image and interaction.output_image.data:
                    used_img_model = im
                    break
            except Exception as e:
                print(f"[Gemini Fallback Image] Model '{im}' failed: {e}")
                continue
        if not interaction or not interaction.output_image or not interaction.output_image.data:
            raise RuntimeError("Los modelos de imagen no devolvieron datos gráficos. Prueba en modo 'Icono Vectorial SVG IA'.")
        raw_bytes = base64.b64decode(interaction.output_image.data)
        dest = ie.CUSTOM_ILLUST_DIR / f"ai_img_{slug}_{stamp}.png"
        dest.write_bytes(raw_bytes)
        return {
            "ok": True,
            "id": f"custom:{dest.name}",
            "name": f"IA: {concept[:22]}",
            "preview": str(dest),
            "model": used_img_model,
            "type": "raster_image",
        }

    # Modo por defecto: Icono Vectorial SVG Transparente de alta precisión
    text_model = cfg.get("textModel") or DEFAULT_TEXT_MODEL
    svg_prompt = prompts.render("visual_svg", concept=concept, accent_hex=accent_hex)

    interaction, used_text_model = run_interaction_with_fallback(
        client=client,
        input_payload=svg_prompt,
        preferred_model=text_model,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": GeneratedSvgResponse.model_json_schema(),
        },
    )

    parsed = GeneratedSvgResponse.model_validate_json(interaction.output_text)
    svg_clean = _sanitize_svg(parsed.svg_code)
    dest_png = ie.CUSTOM_ILLUST_DIR / f"ai_svg_{slug}_{stamp}.png"

    if ie.RSVG:
        proc = subprocess.run(
            [ie.RSVG, "-w", "512", "-h", "512"],
            input=svg_clean.encode("utf-8"),
            capture_output=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout:
            dest_png.write_bytes(proc.stdout)
        else:
            raise RuntimeError("No se pudo rasterizar el SVG generado por IA.")
    else:
        raise RuntimeError("rsvg-convert no está disponible en el servidor.")

    return {
        "ok": True,
        "id": f"custom:{dest_png.name}",
        "name": parsed.name.strip() or f"IA: {concept[:20]}",
        "preview": str(dest_png),
        "model": text_model,
        "type": "svg_icon",
    }
