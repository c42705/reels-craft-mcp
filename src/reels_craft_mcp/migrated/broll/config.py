"""
Configuration and facade resolution helpers for B-Roll Engine.
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger("reels-studio.broll")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
BROLL_CACHE_DIR = DATA_DIR / "broll_cache"
SEARCH_CACHE_DIR = BROLL_CACHE_DIR / "_search_cache"
PEXELS_CONFIG_FILE = DATA_DIR / "pexels_config.json"
BROLL_CONFIG_FILE = DATA_DIR / "broll_providers.json"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
PROVIDER_ORDER = ("pixabay", "unsplash", "pexels", "openverse", "gemini")

PROVIDER_META = {
    "pixabay": {
        "label": "Pixabay",
        "requiresKey": True,
        "supportsVideo": True,
        "supportsPhoto": True,
        "docsUrl": "https://pixabay.com/api/docs/",
        "hint": "Fotos y videos gratis con clave instantánea (100 req/min).",
    },
    "unsplash": {
        "label": "Unsplash",
        "requiresKey": True,
        "supportsVideo": False,
        "supportsPhoto": True,
        "docsUrl": "https://unsplash.com/developers",
        "hint": "Fotografía editorial vertical de alta calidad (Demo 50 req/h).",
    },
    "pexels": {
        "label": "Pexels (Legacy)",
        "requiresKey": True,
        "supportsVideo": True,
        "supportsPhoto": True,
        "docsUrl": "https://www.pexels.com/api/",
        "hint": "Opcional si ya cuentas con una clave previa de Pexels.",
    },
    "openverse": {
        "label": "Openverse (Sin clave)",
        "requiresKey": False,
        "supportsVideo": False,
        "supportsPhoto": True,
        "docsUrl": "https://api.openverse.org/v1/",
        "hint": "Fotos Creative Commons públicas sin necesidad de API key.",
    },
    "gemini": {
        "label": "Google Gemini IA",
        "requiresKey": False,
        "supportsVideo": False,
        "supportsPhoto": True,
        "docsUrl": "https://aistudio.google.com/",
        "hint": "Genera fotos 9:16 a medida usando tu API Key de Google ya configurada.",
    },
}


def _facade():
    """Return the broll_engine facade module if loaded, so monkeypatches resolve dynamically."""
    return sys.modules.get("broll_engine")


def _resolve_attr(name: str, default):
    f = _facade()
    if f is not None and hasattr(f, name):
        return getattr(f, name)
    return default


def _call(name: str, local_fn, *args, **kwargs):
    return _resolve_attr(name, local_fn)(*args, **kwargs)


def ensure_dirs():
    Path(_resolve_attr("DATA_DIR", DATA_DIR)).mkdir(parents=True, exist_ok=True)
    Path(_resolve_attr("BROLL_CACHE_DIR", BROLL_CACHE_DIR)).mkdir(parents=True, exist_ok=True)
    Path(_resolve_attr("SEARCH_CACHE_DIR", SEARCH_CACHE_DIR)).mkdir(parents=True, exist_ok=True)


def is_image_path(path: Path) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXTS


def mask_key(key: str) -> str:
    k = (key or "").strip()
    if not k:
        return ""
    if len(k) >= 12:
        return f"{k[:4]}••••••••{k[-4:]}"
    return "Configurada"


def _is_masked_value(value: str) -> bool:
    s = (value or "").strip()
    return ("••••" in s) or (s == "Configurada")


def _default_broll_config() -> dict:
    return {
        "preferred_provider": "auto",
        "media_type": "all",
        "default_query": "lifestyle business technology",
        "gemini_fallback": True,
        "providers": {
            "pixabay": {"api_key": "", "enabled": False},
            "unsplash": {"api_key": "", "enabled": False},
            "pexels": {"api_key": "", "enabled": False},
            "openverse": {"enabled": True},
            "gemini": {"enabled": True},
        },
    }


def _gemini_is_configured() -> bool:
    try:
        import gemini_engine as ge
        return bool(ge.is_configured())
    except Exception:
        return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def _env_key_for(provider: str) -> str:
    if provider == "pixabay":
        return (os.environ.get("PIXABAY_API_KEY") or "").strip()
    if provider == "unsplash":
        return (os.environ.get("UNSPLASH_ACCESS_KEY") or os.environ.get("UNSPLASH_API_KEY") or "").strip()
    if provider == "pexels":
        return (os.environ.get("PEXELS_API_KEY") or "").strip()
    return ""


def _count_cached_assets() -> int:
    cache_dir = Path(_resolve_attr("BROLL_CACHE_DIR", BROLL_CACHE_DIR))
    if not cache_dir.exists():
        return 0
    total = 0
    for ext in ("*.mp4", "*.jpg", ".jpeg", "*.png", "*.webp"):
        pattern = ext if ext.startswith("*") else f"*{ext}"
        total += len(list(cache_dir.glob(pattern)))
    return total


def load_broll_config() -> dict:
    _call("ensure_dirs", ensure_dirs)
    cfg = _default_broll_config()
    broll_cfg_file = Path(_resolve_attr("BROLL_CONFIG_FILE", BROLL_CONFIG_FILE))
    pexels_cfg_file = Path(_resolve_attr("PEXELS_CONFIG_FILE", PEXELS_CONFIG_FILE))
    prov_order = _resolve_attr("PROVIDER_ORDER", PROVIDER_ORDER)

    if broll_cfg_file.is_file():
        try:
            saved = json.loads(broll_cfg_file.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if saved.get("preferred_provider") in ("auto",) + prov_order:
                    cfg["preferred_provider"] = saved["preferred_provider"]
                if saved.get("media_type") in ("all", "photo", "video"):
                    cfg["media_type"] = saved["media_type"]
                if isinstance(saved.get("default_query"), str) and saved["default_query"].strip():
                    cfg["default_query"] = saved["default_query"].strip()
                if "gemini_fallback" in saved:
                    cfg["gemini_fallback"] = bool(saved["gemini_fallback"])
                raw_provs = saved.get("providers") or {}
                if isinstance(raw_provs, dict):
                    for pname in prov_order:
                        p_saved = raw_provs.get(pname)
                        if isinstance(p_saved, dict):
                            if "api_key" in p_saved and isinstance(p_saved["api_key"], str):
                                cfg["providers"][pname]["api_key"] = p_saved["api_key"].strip()
                            if "enabled" in p_saved:
                                cfg["providers"][pname]["enabled"] = bool(p_saved["enabled"])
        except Exception:
            pass

    # Migrate legacy pexels_config.json if needed
    if not cfg["providers"]["pexels"].get("api_key") and pexels_cfg_file.is_file():
        try:
            legacy = json.loads(pexels_cfg_file.read_text(encoding="utf-8"))
            if isinstance(legacy, dict):
                lkey = str(legacy.get("api_key") or "").strip()
                if lkey:
                    cfg["providers"]["pexels"]["api_key"] = lkey
                    cfg["providers"]["pexels"]["enabled"] = True
                if not broll_cfg_file.is_file() and str(legacy.get("default_query") or "").strip():
                    cfg["default_query"] = str(legacy["default_query"]).strip()
        except Exception:
            pass

    # Merge env vars if file value is empty
    for pname in ("pixabay", "unsplash", "pexels"):
        if not cfg["providers"][pname].get("api_key"):
            env_k = _call("_env_key_for", _env_key_for, pname)
            if env_k:
                cfg["providers"][pname]["api_key"] = env_k
                cfg["providers"][pname]["enabled"] = True
        elif "enabled" not in cfg["providers"][pname]:
            cfg["providers"][pname]["enabled"] = True

    cfg["providers"]["gemini"]["enabled"] = bool(cfg.get("gemini_fallback", True))
    return cfg


def _mirror_pexels_legacy(cfg: dict):
    try:
        pexels_cfg_file = Path(_resolve_attr("PEXELS_CONFIG_FILE", PEXELS_CONFIG_FILE))
        px_key = str((cfg.get("providers", {}).get("pexels") or {}).get("api_key") or "").strip()
        legacy_payload = {
            "api_key": px_key,
            "enabled": bool(px_key),
            "default_query": cfg.get("default_query", "lifestyle business technology"),
            "cached_clips_count": _call("_count_cached_assets", _count_cached_assets),
        }
        pexels_cfg_file.write_text(json.dumps(legacy_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def save_broll_config(body: Optional[dict]) -> dict:
    _call("ensure_dirs", ensure_dirs)
    cfg = _call("load_broll_config", load_broll_config)
    data = body or {}
    prov_order = _resolve_attr("PROVIDER_ORDER", PROVIDER_ORDER)
    broll_cfg_file = Path(_resolve_attr("BROLL_CONFIG_FILE", BROLL_CONFIG_FILE))

    pref = data.get("preferred_provider") or data.get("preferredProvider")
    if pref in ("auto",) + prov_order:
        cfg["preferred_provider"] = pref

    mtype = data.get("media_type") or data.get("mediaType")
    if mtype in ("all", "photo", "video"):
        cfg["media_type"] = mtype

    dquery = data.get("default_query") if "default_query" in data else data.get("defaultQuery")
    if isinstance(dquery, str) and dquery.strip():
        cfg["default_query"] = dquery.strip()

    if "gemini_fallback" in data or "geminiFallback" in data:
        gfb = bool(data.get("gemini_fallback") if "gemini_fallback" in data else data.get("geminiFallback"))
        cfg["gemini_fallback"] = gfb
        cfg["providers"]["gemini"]["enabled"] = gfb

    if "openverse_enabled" in data or "openverseEnabled" in data:
        ov = bool(data.get("openverse_enabled") if "openverse_enabled" in data else data.get("openverseEnabled"))
        cfg["providers"]["openverse"]["enabled"] = ov

    def _apply_key_update(pname: str, raw_key: Optional[str], explicit_clear: bool = False):
        if raw_key is None and not explicit_clear:
            return
        cleaned = str(raw_key or "").strip()
        if explicit_clear:
            cfg["providers"][pname]["api_key"] = ""
            cfg["providers"][pname]["enabled"] = False
            return
        if not cleaned or _is_masked_value(cleaned):
            return
        cfg["providers"][pname]["api_key"] = cleaned
        cfg["providers"][pname]["enabled"] = True

    clear_target = str(data.get("clear_provider") or data.get("clearProvider") or "").strip().lower()
    if clear_target in ("pixabay", "unsplash", "pexels"):
        _apply_key_update(clear_target, "", explicit_clear=True)

    if isinstance(data.get("providers"), dict):
        for pname, pval in data["providers"].items():
            if pname not in prov_order or not isinstance(pval, dict):
                continue
            if pname in ("pixabay", "unsplash", "pexels"):
                exp_clear = bool(pval.get("clearKey") or pval.get("clear_key") or pval.get("explicit_clear"))
                raw_k = pval.get("api_key") if "api_key" in pval else pval.get("apiKey")
                if exp_clear or (isinstance(raw_k, str) and raw_k.strip() == "" and pval.get("clear")):
                    _apply_key_update(pname, "", explicit_clear=True)
                elif isinstance(raw_k, str) and raw_k.strip():
                    _apply_key_update(pname, raw_k)
                if "enabled" in pval and cfg["providers"][pname].get("api_key"):
                    cfg["providers"][pname]["enabled"] = bool(pval["enabled"])
            elif "enabled" in pval:
                cfg["providers"][pname]["enabled"] = bool(pval["enabled"])
                if pname == "gemini":
                    cfg["gemini_fallback"] = bool(pval["enabled"])

    for flat_key, pname in (
        ("pixabay_key", "pixabay"),
        ("pixabayKey", "pixabay"),
        ("unsplash_key", "unsplash"),
        ("unsplashKey", "unsplash"),
        ("pexels_key", "pexels"),
        ("pexelsKey", "pexels"),
    ):
        if flat_key in data:
            val = data.get(flat_key)
            if bool(data.get("explicit_clear")) and str(val or "").strip() == "":
                _apply_key_update(pname, "", explicit_clear=True)
            else:
                _apply_key_update(pname, val)

    target_prov = str(data.get("provider") or "").strip().lower()
    if target_prov in ("pixabay", "unsplash", "pexels") and ("api_key" in data or "apiKey" in data):
        raw_k = data.get("api_key") if "api_key" in data else data.get("apiKey")
        exp_clear = bool(data.get("clearKey") or data.get("clear_key") or data.get("explicit_clear"))
        if exp_clear and str(raw_k or "").strip() == "":
            _apply_key_update(target_prov, "", explicit_clear=True)
        else:
            _apply_key_update(target_prov, raw_k)

    broll_cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(broll_cfg_file, 0o600)
    except Exception:
        pass
    _call("_mirror_pexels_legacy", _mirror_pexels_legacy, cfg)
    return cfg


def get_public_broll_config() -> dict:
    cfg = _call("load_broll_config", load_broll_config)
    gemini_ready = _call("_gemini_is_configured", _gemini_is_configured)
    prov_order = _resolve_attr("PROVIDER_ORDER", PROVIDER_ORDER)
    prov_meta = _resolve_attr("PROVIDER_META", PROVIDER_META)
    providers_out = {}
    active_providers = []

    for pname in prov_order:
        meta = prov_meta[pname]
        p_cfg = cfg["providers"].get(pname) or {}
        if pname == "gemini":
            configured, enabled = gemini_ready, bool(cfg.get("gemini_fallback", True)) and gemini_ready
            masked, has_key = ("Google IA" if configured else ""), configured
        elif pname == "openverse":
            configured, enabled = True, bool(p_cfg.get("enabled", True))
            masked, has_key = "Sin clave", False
        else:
            raw_key = str(p_cfg.get("api_key") or "").strip()
            configured = bool(raw_key)
            enabled = bool(p_cfg.get("enabled", configured)) and configured
            masked, has_key = _call("mask_key", mask_key, raw_key), configured

        if enabled:
            active_providers.append(pname)

        providers_out[pname] = {
            "id": pname,
            "label": meta["label"],
            "requiresKey": meta["requiresKey"],
            "supportsVideo": meta["supportsVideo"],
            "supportsPhoto": meta["supportsPhoto"],
            "docsUrl": meta["docsUrl"],
            "hint": meta["hint"],
            "configured": configured,
            "enabled": enabled,
            "hasKey": has_key,
            "maskedKey": masked,
        }

    cached_count = _call("_count_cached_assets", _count_cached_assets)
    return {
        "ok": True,
        "configured": bool(active_providers),
        "enabled": bool(active_providers),
        "preferredProvider": cfg.get("preferred_provider", "auto"),
        "preferred_provider": cfg.get("preferred_provider", "auto"),
        "mediaType": cfg.get("media_type", "all"),
        "media_type": cfg.get("media_type", "all"),
        "defaultQuery": cfg.get("default_query", "lifestyle business technology"),
        "default_query": cfg.get("default_query", "lifestyle business technology"),
        "geminiFallback": bool(cfg.get("gemini_fallback", True)),
        "gemini_fallback": bool(cfg.get("gemini_fallback", True)),
        "providers": providers_out,
        "activeProviders": active_providers,
        "cachedClipsCount": cached_count,
        "cached_clips_count": cached_count,
    }


def load_pexels_config() -> dict:
    _call("ensure_dirs", ensure_dirs)
    cfg = _call("load_broll_config", load_broll_config)
    px = cfg["providers"].get("pexels") or {}
    key = str(px.get("api_key") or "").strip()
    return {
        "api_key": key,
        "enabled": bool(key),
        "default_query": cfg.get("default_query", "lifestyle business technology"),
        "cached_clips_count": _call("_count_cached_assets", _count_cached_assets),
    }


def save_pexels_config(cfg: dict) -> dict:
    _call("ensure_dirs", ensure_dirs)
    data = cfg or {}
    payload = {}
    if "api_key" in data or "apiKey" in data:
        raw_k = data.get("api_key") if "api_key" in data else data.get("apiKey")
        if str(raw_k or "").strip() == "":
            payload["clear_provider"] = "pexels"
        else:
            payload["pexels_key"] = str(raw_k).strip()
    if "default_query" in data or "defaultQuery" in data:
        payload["default_query"] = data.get("default_query") or data.get("defaultQuery")
    _call("save_broll_config", save_broll_config, payload)
    return _call("load_pexels_config", load_pexels_config)


def get_public_pexels_config() -> dict:
    pub = _call("get_public_broll_config", get_public_broll_config)
    px = pub["providers"]["pexels"]
    return {
        "ok": True,
        "configured": px["configured"],
        "enabled": px["enabled"],
        "hasKey": px["hasKey"],
        "maskedKey": px["maskedKey"],
        "masked_key": px["maskedKey"],
        "defaultQuery": pub["defaultQuery"],
        "cachedClipsCount": pub["cachedClipsCount"],
        "cached_clips_count": pub["cachedClipsCount"],
        "providers": pub["providers"],
        "activeProviders": pub["activeProviders"],
        "preferredProvider": pub["preferredProvider"],
    }


def _provider_key(provider: str, override_key: Optional[str] = None) -> str:
    k = str(override_key or "").strip()
    if k and not _is_masked_value(k):
        return k
    cfg = _call("load_broll_config", load_broll_config)
    return str((cfg["providers"].get(provider) or {}).get("api_key") or "").strip()
