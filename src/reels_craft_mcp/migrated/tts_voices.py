"""
TTS Voices — rutas, catálogo de voces, configuración y clonación/diseño con Gemini.

Extraído de `tts_engine.py` (RS-112) para mantener cada archivo < 600 líneas.
`tts_engine.py` re-exporta todos estos símbolos para compatibilidad total.
"""

import base64
import json
import logging
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple  # noqa: F401

logger = logging.getLogger("reels-studio.tts")

DATA_DIR = Path(__file__).resolve().parent / "data"
VOICE_CACHE_DIR = DATA_DIR / "tts_cache"
VOICE_CONFIG_FILE = DATA_DIR / "tts_config.json"
CLONED_VOICES_FILE = DATA_DIR / "cloned_voices.json"
GEMINI_CONFIG_FILE = DATA_DIR / "gemini_config.json"

DEFAULT_VOICES = [
    {
        "id": "es-ES-AlvaroNeural",
        "name": "Álvaro (España · Masculino · Profesional y Enérgico)",
        "lang": "es-ES",
        "gender": "Male",
        "provider": "edge",
        "default": True,
    },
    {
        "id": "es-MX-DaliaNeural",
        "name": "Dalia (México · Femenino · Claro y Dinámico)",
        "lang": "es-MX",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "es-ES-ElviraNeural",
        "name": "Elvira (España · Femenino · Natural y Cercano)",
        "lang": "es-ES",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "es-MX-JorgeNeural",
        "name": "Jorge (México · Masculino · Seguro y Corporativo)",
        "lang": "es-MX",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "es-AR-TomasNeural",
        "name": "Tomás (Argentina · Masculino · Creador de Contenido)",
        "lang": "es-AR",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "es-US-AlonsoNeural",
        "name": "Alonso (Latinoamérica · Masculino · Podcast y Reels)",
        "lang": "es-US",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "en-US-ChristopherNeural",
        "name": "Christopher (EE. UU. · Masculino · Storytelling)",
        "lang": "en-US",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "en-US-JennyNeural",
        "name": "Jenny (EE. UU. · Femenino · Viral Reels)",
        "lang": "en-US",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "pt-BR-FranciscaNeural",
        "name": "Francisca (Brasil · Feminino · Dinâmica)",
        "lang": "pt-BR",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "pt-BR-AntonioNeural",
        "name": "Antônio (Brasil · Masculino · Enérgico)",
        "lang": "pt-BR",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "fr-FR-DeniseNeural",
        "name": "Denise (France · Féminin · Naturelle)",
        "lang": "fr-FR",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "fr-FR-HenriNeural",
        "name": "Henri (France · Masculin · Clair)",
        "lang": "fr-FR",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "it-IT-ElsaNeural",
        "name": "Elsa (Italia · Femminile · Espressiva)",
        "lang": "it-IT",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "it-IT-DiegoNeural",
        "name": "Diego (Italia · Maschile · Dinamico)",
        "lang": "it-IT",
        "gender": "Male",
        "provider": "edge",
    },
    {
        "id": "de-DE-KatjaNeural",
        "name": "Katja (Deutschland · Weiblich · Klar)",
        "lang": "de-DE",
        "gender": "Female",
        "provider": "edge",
    },
    {
        "id": "de-DE-ConradNeural",
        "name": "Conrad (Deutschland · Männlich · Dynamisch)",
        "lang": "de-DE",
        "gender": "Male",
        "provider": "edge",
    },
]


def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _get_gemini_config() -> dict:
    if GEMINI_CONFIG_FILE.is_file():
        try:
            return json.loads(GEMINI_CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def list_cloned_voices() -> List[dict]:
    ensure_dirs()
    if CLONED_VOICES_FILE.is_file():
        try:
            return json.loads(CLONED_VOICES_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def save_cloned_voice(voice_entry: dict) -> dict:
    ensure_dirs()
    voices = list_cloned_voices()
    vid = voice_entry.get("voice_id")
    voices = [v for v in voices if v.get("voice_id") != vid]
    voices.insert(0, voice_entry)
    CLONED_VOICES_FILE.write_text(json.dumps(voices, indent=2, ensure_ascii=False), encoding="utf-8")
    return voice_entry


def delete_cloned_voice(voice_id: str) -> bool:
    ensure_dirs()
    voices = list_cloned_voices()
    filtered = [v for v in voices if v.get("voice_id") != voice_id and v.get("id") != voice_id]
    if len(filtered) != len(voices):
        CLONED_VOICES_FILE.write_text(json.dumps(filtered, indent=2, ensure_ascii=False), encoding="utf-8")
        clean_id = voice_id.replace("gemini:", "")
        try:
            cfg = _get_gemini_config()
            api_key = cfg.get("apiKey")
            if api_key and clean_id.startswith("voice_"):
                url = f"https://generativelanguage.googleapis.com/v1beta/voices/{clean_id}?key={api_key}"
                req = urllib.request.Request(url, method="DELETE", headers={"User-Agent": "ReelsStudio/1.0"})
                urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            logger.warning("No se pudo eliminar voz de la nube Gemini: %s", e)
        return True
    return False


def _normalize_audio_for_gemini(audio_bytes: bytes) -> bytes:
    """Convierte cualquier formato de audio recibido (WebM, MP3, WAV, etc.) a WAV 24kHz mono PCM 16-bit."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg no está disponible en el servidor.")
    with tempfile.NamedTemporaryFile(suffix=".raw_in", delete=False) as f_in, \
         tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f_out:
        in_path = Path(f_in.name)
        out_path = Path(f_out.name)
    try:
        in_path.write_bytes(audio_bytes)
        cmd = [
            ffmpeg, "-y", "-i", str(in_path),
            "-vn", "-acodec", "pcm_s16le", "-ac", "1", "-ar", "24000",
            str(out_path)
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=35)
        if res.returncode != 0:
            err = res.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"Error procesando audio con ffmpeg: {err[:200]}")
        return out_path.read_bytes()
    finally:
        for p in (in_path, out_path):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass


def clone_voice_with_gemini(
    name: str,
    source_audio_bytes: bytes,
    consent_audio_bytes: bytes,
    lang: str = "es-ES",
) -> dict:
    """
    Crea un modelo de voz replicado con Gemini 3.8 Flash TTS Voices API.
    Requiere clip de referencia (10-30s) y consentimiento verbal del locutor.
    """
    cfg = _get_gemini_config()
    api_key = cfg.get("apiKey")
    if not api_key:
        raise RuntimeError("No hay API Key de Google Gemini configurada en el servidor.")

    name = (name or "").strip() or "Mi Voz Clonada"

    if not source_audio_bytes or len(source_audio_bytes) < 1000:
        raise RuntimeError("El audio de muestra de voz es demasiado corto o está vacío.")
    if not consent_audio_bytes or len(consent_audio_bytes) < 1000:
        raise RuntimeError("El audio de consentimiento es obligatorio según las políticas de Google.")

    norm_source = _normalize_audio_for_gemini(source_audio_bytes)
    norm_consent = _normalize_audio_for_gemini(consent_audio_bytes)

    source_b64 = base64.b64encode(norm_source).decode("utf-8")
    consent_b64 = base64.b64encode(norm_consent).decode("utf-8")

    url = f"https://generativelanguage.googleapis.com/v1beta/voices?key={api_key}"
    payload = {
        "store": True,
        "voice": {
            "model": "gemini-3.8-flash-tts",
            "type": "replicated",
            "display_name": name,
            "replicated": {
                "source_audio": {
                    "mime_type": "audio/wav",
                    "data": source_b64,
                },
                "consent_audio": {
                    "mime_type": "audio/wav",
                    "data": consent_b64,
                },
            },
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "ReelsStudio/1.0"},
    )

    try:
        with urllib.request.urlopen(req, timeout=75) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_raw = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_raw)
            msg = err_json.get("error", {}).get("message") or err_raw
        except Exception:
            msg = err_raw
        if "Paid Quota Tier 1" in msg or "Free Quota Tier" in msg:
            raise RuntimeError(
                "Google Gemini requiere activar la facturación (Pay-As-You-Go / Tier 1) en tu cuenta de Google AI Studio "
                "para clonación biométrica por audio (https://aistudio.google.com/app/billing). "
                "Mientras tanto, puedes usar la pestaña 'Diseñar Voz con IA' que funciona sin costo."
            )
        raise RuntimeError(f"Error de Gemini al replicar voz: {msg}")
    except Exception as e:
        raise RuntimeError(f"Error de conexión con Gemini: {str(e)}")

    voice_id = data.get("id") or data.get("voice", {}).get("id") or data.get("key")
    if not voice_id:
        raise RuntimeError(f"Gemini no devolvió un ID de voz. Respuesta: {data}")

    entry = {
        "id": f"gemini:{voice_id}",
        "voice_id": voice_id,
        "name": name,
        "lang": lang,
        "gender": "Custom",
        "provider": "gemini_replicated",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    save_cloned_voice(entry)
    return {"ok": True, "voice": entry}


def design_voice_with_gemini(
    name: str,
    prompt_description: str,
    lang: str = "es-ES",
) -> dict:
    """
    Crea una voz personalizada por descripción con Gemini Voice Design (funciona en Free Tier).
    """
    cfg = _get_gemini_config()
    api_key = cfg.get("apiKey")
    if not api_key:
        raise RuntimeError("No hay API Key de Gemini configurada.")

    name = (name or "").strip() or "Voz Diseñada IA"
    prompt_description = (prompt_description or "").strip()
    if not prompt_description:
        raise RuntimeError("Escribe una descripción de cómo quieres que suene la voz.")

    url = f"https://generativelanguage.googleapis.com/v1beta/voices?key={api_key}"
    payload = {
        "store": True,
        "voice": {
            "model": "gemini-3.8-flash-tts",
            "type": "prompted",
            "display_name": name,
            "prompted": {
                "input": prompt_description,
            },
        },
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "ReelsStudio/1.0"},
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_raw = e.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_raw)
            msg = err_json.get("error", {}).get("message") or err_raw
        except Exception:
            msg = err_raw
        raise RuntimeError(f"Error de Gemini al diseñar voz: {msg}")
    except Exception as e:
        raise RuntimeError(f"Error de conexión con Gemini: {str(e)}")

    voice_id = data.get("id") or data.get("voice", {}).get("id")
    if not voice_id:
        raise RuntimeError(f"Gemini no devolvió un ID de voz. Respuesta: {data}")

    sample_b64 = None
    sample_audio = data.get("sample_audio") or {}
    if sample_audio.get("data"):
        sample_b64 = sample_audio["data"]

    entry = {
        "id": f"gemini:{voice_id}",
        "voice_id": voice_id,
        "name": name,
        "lang": lang,
        "gender": "Custom",
        "provider": "gemini_prompted",
        "prompt": prompt_description,
        "sample_audio": sample_b64,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    save_cloned_voice(entry)
    return {"ok": True, "voice": entry}


def load_tts_config() -> dict:
    ensure_dirs()
    if VOICE_CONFIG_FILE.is_file():
        try:
            return json.loads(VOICE_CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "provider": "edge",  # edge, voicestudio, gemini
        "default_voice": "es-ES-AlvaroNeural",
        "voicestudio_url": "http://127.0.0.1:3900/v1",
        "voicestudio_api_key": "local",
        "rate": "+0%",
        "pitch": "+0Hz",
    }


def save_tts_config(cfg: dict) -> dict:
    ensure_dirs()
    current = load_tts_config()
    current.update(cfg or {})
    VOICE_CONFIG_FILE.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def check_voicestudio_status(base_url: str = "http://127.0.0.1:3900/v1") -> dict:
    """Check if local VoiceStudio is active and running."""
    url = f"{base_url.rstrip('/')}/audio/voices"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ReelsStudio/1.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            voices = data.get("voices", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            return {"active": True, "voices": voices, "count": len(voices)}
    except Exception as e:
        return {"active": False, "error": str(e), "voices": []}


def get_available_voices() -> List[dict]:
    """Retorna las voces disponibles: Voces Personalizadas con Gemini + Gemini Prebuilt + Edge-TTS + VoiceStudio."""
    voices = []

    # 1. Voces Personalizadas / Diseñadas por el usuario (en primer lugar para fácil selección)
    for cv in list_cloned_voices():
        vid = cv.get("voice_id") or cv.get("id", "")
        clean_id = vid if vid.startswith("gemini:") else f"gemini:{vid}"
        voices.append({
            "id": clean_id,
            "name": f"🪄 {cv.get('name', 'Voz Personalizada')} (Gemini IA)",
            "lang": cv.get("lang", "es"),
            "gender": "Custom",
            "provider": "gemini_custom",
            "voice_id": cv.get("voice_id"),
        })

    # 2. Voces Oficiales Gemini Neural HD
    voices.append({
        "id": "gemini:Kore",
        "name": "✨ Gemini Kore (Neural HD · Expresiva y Clara)",
        "lang": "es-US",
        "gender": "Female",
        "provider": "gemini_prebuilt",
    })
    voices.append({
        "id": "gemini:Puck",
        "name": "✨ Gemini Puck (Neural HD · Dinámico y Enérgico)",
        "lang": "es-US",
        "gender": "Male",
        "provider": "gemini_prebuilt",
    })

    # 3. Voces de Edge-TTS estándar
    voices.extend(DEFAULT_VOICES)

    # 4. VoiceStudio local si está activo
    cfg = load_tts_config()
    vs_status = check_voicestudio_status(cfg.get("voicestudio_url", "http://127.0.0.1:3900/v1"))
    if vs_status.get("active"):
        for v in vs_status.get("voices", []):
            vid = v.get("id") or v.get("voice_id") or v.get("name")
            vname = v.get("name") or vid
            voices.append({
                "id": f"vs:{vid}",
                "name": f"🎙️ VoiceStudio: {vname} (Local)",
                "lang": v.get("language", "es"),
                "gender": v.get("gender", "Custom"),
                "provider": "voicestudio",
            })
    return voices


list_available_voices = get_available_voices
