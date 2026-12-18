"""Configuration and path resolution for the Reels Studio AI Sidecar."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

PKG_DIR = Path(__file__).resolve().parent
SIDECAR_ROOT = PKG_DIR.parent.parent
MIGRATED_DIR = PKG_DIR / "migrated"
PROMPTS_DIR = MIGRATED_DIR / "prompts"

_LOCAL_MODELS_DIR = Path(os.environ.get("REELS_CRAFT_MODELS_DIR") or (SIDECAR_ROOT / "models")).resolve()
_SIBLING_MODELS_DIR = SIDECAR_ROOT.parent / "reels-studio" / "ai-sidecar" / "models"
if not (_LOCAL_MODELS_DIR / "rvm_mobilenetv3_fp32.onnx").is_file() and (_SIBLING_MODELS_DIR / "rvm_mobilenetv3_fp32.onnx").is_file():
    MODELS_DIR = _SIBLING_MODELS_DIR.resolve()
else:
    MODELS_DIR = _LOCAL_MODELS_DIR

DATA_DIR = Path(os.environ.get("REELS_CRAFT_DATA_DIR") or (SIDECAR_ROOT / "data")).resolve()
MEDIA_DIR = DATA_DIR / "media"
OUTPUTS_DIR = DATA_DIR / "outputs"
USER_CONFIG_FILE = Path.home() / ".config" / "reels-craft-mcp" / "ai_config.json"
AI_CONFIG_FILE = DATA_DIR / "ai_config.json"

REF_DATA_DIR = SIDECAR_ROOT.parent / "reels" / "data"
REF_STUDIO_AI_CONFIG_FILE = SIDECAR_ROOT.parent / "reels-studio" / "ai-sidecar" / "data" / "ai_config.json"
REF_AI_CONFIG_FILE = REF_DATA_DIR / "ai_config.json"
REF_GEMINI_CONFIG_FILE = REF_DATA_DIR / "gemini_config.json"
REF_BROLL_CONFIG_FILE = REF_DATA_DIR / "broll_providers.json"

DEFAULT_TEXT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TRANSCRIBE_MODEL = "gemini-3.5-transcribe"
DEFAULT_IMAGE_MODEL = "gemini-3.1-flash-lite-image"

for _sys_p in (str(PKG_DIR), str(MIGRATED_DIR)):
    if _sys_p not in sys.path:
        sys.path.insert(0, _sys_p)

os.environ.setdefault("REELS_ROOT", str(SIDECAR_ROOT))
os.environ.setdefault("REELS_PROMPTS_DIR", str(PROMPTS_DIR))

SAVEABLE_CONFIG_KEYS = (
    "geminiApiKey",
    "elevenlabsApiKey",
    "deepgramApiKey",
    "pexelsApiKey",
    "pixabayApiKey",
    "unsplashAccessKey",
    "gpuProviderType",
    "gpuProviderUrl",
    "gpuProviderKey",
    "projectsDir",
    "brandKitsDir",
    "textModel",
    "transcribeModel",
    "imageModel",
)


def ensure_sidecar_dirs() -> None:
    """Ensure local data, media, outputs, and models directories exist."""
    for directory in (DATA_DIR, MEDIA_DIR, OUTPUTS_DIR, MODELS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def mask_secret(value: str) -> str:
    """Return a masked representation of an API key without leaking secrets."""
    cleaned = str(value or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "••••" + cleaned[-2:]
    return f"{cleaned[:4]}••••••••{cleaned[-4:]}"


def _read_json_safe(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _merge_config_dict(cfg: Dict[str, Any], raw: Dict[str, Any]) -> None:
    if not raw:
        return
    mapping = {
        "geminiApiKey": ("geminiApiKey", "gemini_api_key", "apiKey", "api_key"),
        "elevenlabsApiKey": ("elevenlabsApiKey", "elevenlabs_api_key"),
        "deepgramApiKey": ("deepgramApiKey", "deepgram_api_key"),
        "pexelsApiKey": ("pexelsApiKey", "pexels_api_key"),
        "pixabayApiKey": ("pixabayApiKey", "pixabay_api_key"),
        "unsplashAccessKey": ("unsplashAccessKey", "unsplash_access_key", "unsplashApiKey"),
        "gpuProviderType": ("gpuProviderType", "gpu_provider_type"),
        "gpuProviderUrl": ("gpuProviderUrl", "gpu_provider_url"),
        "gpuProviderKey": ("gpuProviderKey", "gpu_provider_key"),
        "projectsDir": ("projectsDir", "projects_dir"),
        "brandKitsDir": ("brandKitsDir", "brand_kits_dir"),
        "textModel": ("textModel", "text_model"),
        "transcribeModel": ("transcribeModel", "transcribe_model"),
        "imageModel": ("imageModel", "image_model"),
    }
    for target_key, aliases in mapping.items():
        for alias in aliases:
            val = raw.get(alias)
            if isinstance(val, str) and val.strip() and "••••" not in val:
                cfg[target_key] = val.strip()
                break

    providers = raw.get("providers")
    if isinstance(providers, dict):
        px = (providers.get("pexels") or {}).get("api_key")
        pb = (providers.get("pixabay") or {}).get("api_key")
        un = (providers.get("unsplash") or {}).get("api_key")
        if isinstance(px, str) and px.strip():
            cfg["pexelsApiKey"] = px.strip()
        if isinstance(pb, str) and pb.strip():
            cfg["pixabayApiKey"] = pb.strip()
        if isinstance(un, str) and un.strip():
            cfg["unsplashAccessKey"] = un.strip()


def load_ai_config(
    config_path: Optional[Path] = None,
    *,
    include_reference_fallback: bool = True,
) -> Dict[str, Any]:
    """Load sidecar config from local JSON, optional read-only ref repo, and env vars."""
    cfg: Dict[str, Any] = {
        "geminiApiKey": "",
        "elevenlabsApiKey": "",
        "deepgramApiKey": "",
        "pexelsApiKey": "",
        "pixabayApiKey": "",
        "unsplashAccessKey": "",
        "gpuProviderType": "",
        "gpuProviderUrl": "",
        "gpuProviderKey": "",
        "projectsDir": "",
        "brandKitsDir": "",
        "textModel": DEFAULT_TEXT_MODEL,
        "transcribeModel": DEFAULT_TRANSCRIBE_MODEL,
        "imageModel": DEFAULT_IMAGE_MODEL,
    }

    if config_path is None and include_reference_fallback:
        _merge_config_dict(cfg, _read_json_safe(REF_GEMINI_CONFIG_FILE))
        _merge_config_dict(cfg, _read_json_safe(REF_BROLL_CONFIG_FILE))
        _merge_config_dict(cfg, _read_json_safe(REF_AI_CONFIG_FILE))
        _merge_config_dict(cfg, _read_json_safe(REF_STUDIO_AI_CONFIG_FILE))
        _merge_config_dict(cfg, _read_json_safe(USER_CONFIG_FILE))

    target_file = Path(config_path) if config_path is not None else AI_CONFIG_FILE
    local_raw = _read_json_safe(target_file)
    _merge_config_dict(cfg, local_raw)
    for key in SAVEABLE_CONFIG_KEYS:
        if key in local_raw and local_raw[key] == "":
            cfg[key] = ""

    env_overrides = {
        "geminiApiKey": os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "",
        "elevenlabsApiKey": os.environ.get("ELEVENLABS_API_KEY") or "",
        "deepgramApiKey": os.environ.get("DEEPGRAM_API_KEY") or "",
        "pexelsApiKey": os.environ.get("PEXELS_API_KEY") or "",
        "pixabayApiKey": os.environ.get("PIXABAY_API_KEY") or "",
        "unsplashAccessKey": os.environ.get("UNSPLASH_ACCESS_KEY") or os.environ.get("UNSPLASH_API_KEY") or "",
        "gpuProviderType": os.environ.get("GPU_PROVIDER_TYPE") or "",
        "gpuProviderUrl": os.environ.get("GPU_PROVIDER_URL") or "",
        "gpuProviderKey": os.environ.get("GPU_PROVIDER_KEY") or "",
        "projectsDir": os.environ.get("REELS_CRAFT_PROJECTS_DIR") or "",
        "brandKitsDir": os.environ.get("REELS_CRAFT_BRAND_KITS_DIR") or "",
    }
    for key, env_val in env_overrides.items():
        if env_val.strip():
            cfg[key] = env_val.strip()

    cfg["gpuProviderType"] = cfg["gpuProviderType"].lower()
    return cfg


def sync_migrated_env(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Sync configured keys into os.environ and loaded migrated modules."""
    ensure_sidecar_dirs()
    resolved = cfg if cfg is not None else load_ai_config()

    env_map = {
        "GEMINI_API_KEY": resolved.get("geminiApiKey", ""),
        "ELEVENLABS_API_KEY": resolved.get("elevenlabsApiKey", ""),
        "DEEPGRAM_API_KEY": resolved.get("deepgramApiKey", ""),
        "PEXELS_API_KEY": resolved.get("pexelsApiKey", ""),
        "PIXABAY_API_KEY": resolved.get("pixabayApiKey", ""),
        "UNSPLASH_ACCESS_KEY": resolved.get("unsplashAccessKey", ""),
    }
    rev_map = {
        "GEMINI_API_KEY": "geminiApiKey",
        "ELEVENLABS_API_KEY": "elevenlabsApiKey",
        "DEEPGRAM_API_KEY": "deepgramApiKey",
        "PEXELS_API_KEY": "pexelsApiKey",
        "PIXABAY_API_KEY": "pixabayApiKey",
        "UNSPLASH_ACCESS_KEY": "unsplashAccessKey",
    }
    for env_key, val in env_map.items():
        if val:
            os.environ[env_key] = val
        elif env_key in os.environ and resolved.get(rev_map[env_key]) == "":
            os.environ.pop(env_key, None)

    if "prompt_engine" in sys.modules:
        pe = sys.modules["prompt_engine"]
        pe.ROOT = SIDECAR_ROOT
        pe.PROMPTS_DIR = PROMPTS_DIR

    if "gemini_config" in sys.modules:
        gc = sys.modules["gemini_config"]
        gc.ROOT = SIDECAR_ROOT
        gc.DATA_DIR = DATA_DIR
        gc.CONFIG_FILE = DATA_DIR / "gemini_config.json"

    if "broll.config" in sys.modules:
        bc = sys.modules["broll.config"]
        bc.DATA_DIR = DATA_DIR
        bc.BROLL_CACHE_DIR = DATA_DIR / "broll_cache"
        bc.SEARCH_CACHE_DIR = bc.BROLL_CACHE_DIR / "_search_cache"
        bc.PEXELS_CONFIG_FILE = DATA_DIR / "pexels_config.json"
        bc.BROLL_CONFIG_FILE = DATA_DIR / "broll_providers.json"

    if "person_matting" in sys.modules:
        pm = sys.modules["person_matting"]
        pm.MODELS_DIR = MODELS_DIR

    return resolved


def save_ai_config(
    updates: Dict[str, Any],
    config_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Persist non-masked AI provider keys/settings to local JSON and refresh env."""
    target_file = Path(config_path) if config_path is not None else AI_CONFIG_FILE
    target_file.parent.mkdir(parents=True, exist_ok=True)
    current = _read_json_safe(target_file)

    for key in SAVEABLE_CONFIG_KEYS:
        if key not in updates:
            continue
        raw_val = updates.get(key)
        if raw_val is None:
            continue
        val = str(raw_val).strip()
        if "••••" in val:
            continue
        if key == "gpuProviderType":
            val = val.lower()
        current[key] = val

    target_file.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if config_path is None:
        return sync_migrated_env()
    return load_ai_config(config_path=target_file, include_reference_fallback=False)


def public_config(cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Return non-secret public configuration and masked provider status."""
    raw = cfg if cfg is not None else load_ai_config()
    g_key = raw.get("geminiApiKey", "")
    el_key = raw.get("elevenlabsApiKey", "")
    dg_key = raw.get("deepgramApiKey", "")
    p_key = raw.get("pexelsApiKey", "")
    px_key = raw.get("pixabayApiKey", "")
    un_key = raw.get("unsplashAccessKey", "")
    gpu_type = raw.get("gpuProviderType", "")
    gpu_url = raw.get("gpuProviderUrl", "")
    gpu_key = raw.get("gpuProviderKey", "")
    gpu_configured = bool(gpu_type in {"custom_http", "replicate", "fal"} and (gpu_url or gpu_key))

    return {
        "geminiConfigured": bool(g_key),
        "elevenlabsConfigured": bool(el_key),
        "elevenlabsMaskedKey": mask_secret(el_key),
        "deepgramConfigured": bool(dg_key),
        "deepgramMaskedKey": mask_secret(dg_key),
        "projectsDir": raw.get("projectsDir") or "",
        "brandKitsDir": raw.get("brandKitsDir") or "",
        "geminiMaskedKey": mask_secret(g_key),
        "pexelsConfigured": bool(p_key),
        "pexelsMaskedKey": mask_secret(p_key),
        "pixabayConfigured": bool(px_key),
        "pixabayMaskedKey": mask_secret(px_key),
        "unsplashConfigured": bool(un_key),
        "unsplashMaskedKey": mask_secret(un_key),
        "gpuProviderConfigured": gpu_configured,
        "gpuProviderType": gpu_type or None,
        "gpuProviderUrl": gpu_url or None,
        "gpuProviderMaskedKey": mask_secret(gpu_key),
        "textModel": raw.get("textModel") or DEFAULT_TEXT_MODEL,
        "transcribeModel": raw.get("transcribeModel") or DEFAULT_TRANSCRIBE_MODEL,
        "imageModel": raw.get("imageModel") or DEFAULT_IMAGE_MODEL,
    }


def resolve_media_path(src_or_rel: str) -> Path:
    """Resolve an /api/media/... URL, relative DATA_DIR path, or existing absolute path."""
    raw = str(src_or_rel or "").strip()
    if not raw:
        raise ValueError("Empty media path.")
    if raw.startswith("/api/media/"):
        raw = raw[len("/api/media/"):]
    raw = raw.split("?", 1)[0].lstrip("/") if src_or_rel.startswith("/api/media/") else raw

    cand = Path(raw).expanduser()
    if cand.is_absolute():
        return cand.resolve()

    data_root = DATA_DIR.resolve()
    for base in (data_root, MEDIA_DIR.resolve(), OUTPUTS_DIR.resolve()):
        joined = (base / raw).resolve()
        if joined.is_relative_to(data_root) and joined.is_file():
            return joined

    target = (data_root / raw).resolve()
    if not target.is_relative_to(data_root):
        raise ValueError(f"Unsafe media path outside data directory: {src_or_rel}")
    return target


def media_url_for(path: Path) -> str:
    """Convert a file path under DATA_DIR into a sidecar /api/media/ URL."""
    resolved = Path(path).resolve()
    data_root = DATA_DIR.resolve()
    if resolved.is_relative_to(data_root):
        rel = resolved.relative_to(data_root).as_posix()
        return f"/api/media/{rel}"
    return f"/api/media/{resolved.name}"


# Voice clean-up: rumble cut + loudness only. No afftdn: on quiet recordings it took the
# treble of the voice for noise (-10 dB above 4 kHz on SOC_666) and the result sounded muffled.
VOICE_FILTER = "highpass=f=80,loudnorm=I=-14:TP=-1.5:LRA=11"
