#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Configuración, modelos Pydantic y cliente de Google Gemini (Reels Studio).

Extraído de `gemini_engine.py` (RS-115). `gemini_engine.py` re-exporta todos
estos símbolos para mantener `import gemini_engine as ge` 100% compatible.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Optional

from google import genai
from pydantic import BaseModel, Field

import prompt_engine as prompts

ROOT = Path(os.environ.get("REELS_ROOT") or Path(__file__).resolve().parent).resolve()
DATA_DIR = ROOT / "data"
CONFIG_FILE = DATA_DIR / "gemini_config.json"

DEFAULT_TEXT_MODEL = "gemini-3.5-flash-lite"
FALLBACK_TEXT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
]

DEFAULT_TRANSCRIBE_MODEL = "gemini-3.5-transcribe"

DEFAULT_IMAGE_MODEL = "gemini-3.1-flash-lite-image"
FALLBACK_IMAGE_MODELS = [
    "gemini-3.1-flash-lite-image",
    "gemini-3.1-flash-image",
    "gemini-3-pro-image",
]

LANGUAGE_NAMES = {
    "es": "Español",
    "en": "Inglés (English)",
    "pt": "Portugués",
    "fr": "Francés",
    "it": "Italiano",
    "de": "Alemán",
    "auto": "el mismo idioma hablado en el video",
}


# ---------------------------------------------------------------------------
# Esquemas Pydantic para Structured Outputs (gemini-3.8-flash)
# ---------------------------------------------------------------------------

class CorrectedCueItem(BaseModel):
    index: int = Field(description="Índice original del subtítulo (0-based).")
    text: str = Field(description="Texto corregido, con ortografía, nombres técnicos y puntuación impecables.")


class CorrectedSrtResponse(BaseModel):
    cues: List[CorrectedCueItem] = Field(description="Lista de subtítulos corregidos manteniendo el mismo orden e índice.")


class TranscribedSegmentItem(BaseModel):
    start_sec: float = Field(description="Segundo exacto de inicio del fragmento hablado.")
    end_sec: float = Field(description="Segundo exacto de fin del fragmento hablado.")
    text: str = Field(description="Texto hablado en este fragmento (máximo 6 a 8 palabras por segmento).")


class TranscribedAudioResponse(BaseModel):
    language: str = Field(description="Código de idioma detectado (ej. es, en, pt).")
    segments: List[TranscribedSegmentItem] = Field(description="Segmentos cronológicos de subtítulos para el Reel.")


class CreativeCardItem(BaseModel):
    title: str = Field(description="Frase corta de alto impacto para la tarjeta visual (2 a 4 palabras, máx 24 caracteres).")
    badge: str = Field(description="Etiqueta corta lateral o número (ej. '01', 'CLAVE', 'TIP', 'PASO 1', 'IA', máx 8 caracteres).")
    icon: str = Field(description="Clave de icono del catálogo: ai, code, video, captions, fire, idea, rocket, chart, money, check, trophy, bolt, link, clock, warning, star, stargety_iso_white.")
    start: float = Field(description="Segundo de inicio en el que aparece la tarjeta sincronizada con el habla.")
    end: float = Field(description="Segundo de fin en el que desaparece la tarjeta.")
    visual_concept: str = Field(description="Breve descripción visual de 4 palabras por si se genera un icono a medida con IA.")


class ReelCreativePackResponse(BaseModel):
    hooks: List[str] = Field(description="5 ganchos virales A/B cortos y magnéticos (máx 48 caracteres cada uno) basados en el contenido.")
    hook_tag: str = Field(description="Etiqueta superior corta para el gancho (ej. 'ESTRATEGIA IA', 'PASO A PASO', 'REEL PRO').")
    hook_icon: str = Field(description="Icono recomendado para el gancho: fire, sparkles, bolt, rocket, robot, code, idea, trophy, chart, money, check, star, stargety_iso_white.")
    cta_text: str = Field(description="Llamado a la acción final corto y persuasivo (ej. 'SÍGUEME PARA MÁS IA APLICADA').")
    cta_tag: str = Field(description="Etiqueta superior para el CTA final (ej. 'ÚNETE AHORA', 'RECURSO GRATIS').")
    cards: List[CreativeCardItem] = Field(description="Entre 4 y 6 tarjetas visuales sincronizadas con los momentos clave del video.")


class GeneratedSvgResponse(BaseModel):
    name: str = Field(description="Nombre corto descriptivo del icono (2-3 palabras).")
    svg_code: str = Field(description="Código <svg viewBox='0 0 128 128' xmlns='http://www.w3.org/2000/svg'> completo, limpio, moderno, con fondo transparente y colores vibrantes.")


# ---------------------------------------------------------------------------
# Gestión de Configuración y API Key
# ---------------------------------------------------------------------------

def mask_api_key(key: str) -> str:
    k = (key or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "••••" + k[-2:]
    return k[:4] + "••••••••" + k[-4:]


def load_raw_config() -> dict:
    cfg = {
        "apiKey": os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "",
        "textModel": DEFAULT_TEXT_MODEL,
        "transcribeModel": DEFAULT_TRANSCRIBE_MODEL,
        "imageModel": DEFAULT_IMAGE_MODEL,
        "autoRefineSubs": True,
    }
    if CONFIG_FILE.is_file():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if saved.get("apiKey") or saved.get("api_key"):
                    cfg["apiKey"] = str(saved.get("apiKey") or saved.get("api_key")).strip()
                if saved.get("textModel") or saved.get("text_model"):
                    cfg["textModel"] = str(saved.get("textModel") or saved.get("text_model")).strip()
                if saved.get("transcribeModel") or saved.get("transcribe_model"):
                    cfg["transcribeModel"] = str(saved.get("transcribeModel") or saved.get("transcribe_model")).strip()
                if saved.get("imageModel") or saved.get("image_model"):
                    cfg["imageModel"] = str(saved.get("imageModel") or saved.get("image_model")).strip()
                if "autoRefineSubs" in saved or "auto_refine_subs" in saved:
                    cfg["autoRefineSubs"] = bool(saved.get("autoRefineSubs", saved.get("auto_refine_subs")))
        except Exception:
            pass
    cfg["text_model"] = cfg["textModel"]
    cfg["image_model"] = cfg["imageModel"]
    cfg["transcribe_model"] = cfg["transcribeModel"]
    cfg["api_key"] = cfg["apiKey"]
    return cfg


def get_public_config() -> dict:
    raw = load_raw_config()
    key = raw.get("apiKey") or ""
    return {
        "ok": True,
        "configured": bool(key),
        "maskedKey": mask_api_key(key),
        "textModel": raw.get("textModel") or DEFAULT_TEXT_MODEL,
        "transcribeModel": raw.get("transcribeModel") or DEFAULT_TRANSCRIBE_MODEL,
        "imageModel": raw.get("imageModel") or DEFAULT_IMAGE_MODEL,
        "autoRefineSubs": bool(raw.get("autoRefineSubs", True)),
    }


def is_configured() -> bool:
    return bool(get_public_config().get("configured"))


def save_gemini_config(body: dict) -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    current = load_raw_config()
    new_key = body.get("apiKey")
    if new_key is not None:
        cleaned = str(new_key).strip()
        # Si envía vacío explícitamente con clearKey=True, borrar; si no, actualizar solo si no contiene máscara '••••'
        if body.get("clearKey"):
            current["apiKey"] = ""
        elif cleaned and "••••" not in cleaned:
            current["apiKey"] = cleaned

    if body.get("textModel"):
        current["textModel"] = str(body["textModel"]).strip()
    if body.get("transcribeModel"):
        current["transcribeModel"] = str(body["transcribeModel"]).strip()
    if body.get("imageModel"):
        current["imageModel"] = str(body["imageModel"]).strip()
    if "autoRefineSubs" in body:
        current["autoRefineSubs"] = bool(body["autoRefineSubs"])

    CONFIG_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except Exception:
        pass
    return get_public_config()


def get_client(override_key: Optional[str] = None) -> genai.Client:
    cfg = load_raw_config()
    key = (override_key or "").strip()
    if not key or "••••" in key:
        key = cfg.get("apiKey") or ""
    if not key:
        raise RuntimeError(
            "No hay una API Key de Google Gemini configurada. "
            "Haz clic en el botón '🤖 Google IA' arriba a la derecha para pegar tu clave de Google AI Studio."
        )
    return genai.Client(api_key=key)


def get_text_model_cascade(preferred: Optional[str] = None) -> List[str]:
    cfg = load_raw_config()
    pref = (preferred or cfg.get("textModel") or cfg.get("text_model") or DEFAULT_TEXT_MODEL).strip()
    cascade = [pref]
    for m in FALLBACK_TEXT_MODELS:
        if m not in cascade:
            cascade.append(m)
    return cascade


def run_interaction_with_fallback(
    client: genai.Client,
    input_payload: str | list,
    preferred_model: Optional[str] = None,
    response_format: Optional[dict] = None,
    system_instruction: Optional[str] = None,
) -> tuple:
    """
    Ejecuta una llamada a la API de Gemini Interactions intentando en cascada:
    1. El modelo preferido/configurado (por defecto gemini-3.5-flash-lite).
    2. Fallbacks automáticos (gemini-3.1-flash-lite, gemini-3.8-flash) en caso de
       error 503 (alta demanda), 429 (rate limit) o caída temporal del modelo.
    """
    models = get_text_model_cascade(preferred_model)
    last_err = None
    for m in models:
        try:
            kwargs = {
                "model": m,
                "input": input_payload,
                "store": False,
            }
            if response_format:
                kwargs["response_format"] = response_format
            if system_instruction:
                kwargs["system_instruction"] = system_instruction
            interaction = client.interactions.create(**kwargs)
            if interaction:
                return interaction, m
        except Exception as e:
            err_str = str(e)
            print(f"[Gemini Fallback] Modelo '{m}' falló: {err_str[:120]}... Intentando siguiente modelo.")
            last_err = e
            continue
    raise RuntimeError(f"Todos los modelos de Gemini en cascada fallaron ({models}). Último error: {last_err}")


def generate_text_with_fallback(
    prompt: str,
    preferred_model: Optional[str] = None,
    system_instruction: Optional[str] = None,
) -> str:
    """
    Helper universal para obtener texto plano de Gemini con fallback automático entre modelos.
    """
    client = get_client()
    interaction, used_model = run_interaction_with_fallback(
        client=client,
        input_payload=prompt,
        preferred_model=preferred_model,
        system_instruction=system_instruction,
    )
    return (interaction.output_text or "").strip()


def test_connection(override_key: Optional[str] = None) -> dict:
    cfg = load_raw_config()
    model_name = cfg.get("textModel") or DEFAULT_TEXT_MODEL
    client = get_client(override_key)
    interaction, active_model = run_interaction_with_fallback(
        client=client,
        input_payload=prompts.render("test_connection"),
        preferred_model=model_name,
    )
    reply = (interaction.output_text or "").strip()
    return {
        "ok": True,
        "model": active_model,
        "reply": reply or "CONECTADO",
        "config": get_public_config(),
    }
