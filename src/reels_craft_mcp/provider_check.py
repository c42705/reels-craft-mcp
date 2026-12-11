"""Live connectivity verification for Reels Studio AI Sidecar providers."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from config import SAVEABLE_CONFIG_KEYS, load_ai_config, sync_migrated_env
import gemini_engine as ge
from gpu_providers import validate_provider_config

_TARGETS = ("gemini", "pexels", "pixabay", "unsplash", "gpu")


def _effective_config(overrides: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    cfg = load_ai_config()
    if isinstance(overrides, dict):
        for key in SAVEABLE_CONFIG_KEYS:
            val = overrides.get(key)
            if isinstance(val, str) and "••••" not in val:
                cleaned = val.strip()
                if cleaned or key in overrides:
                    cfg[key] = cleaned.lower() if key == "gpuProviderType" else cleaned
    return cfg


def _http_get_probe(url: str, headers: Dict[str, str], timeout: int = 12) -> tuple[bool, int, str]:
    t0 = time.perf_counter()
    req = urllib.request.Request(url, headers={"User-Agent": "ReelsStudioSidecar/2.0", **headers}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            ms = int(round((time.perf_counter() - t0) * 1000))
            parsed = json.loads(raw) if raw.strip() else {}
            if isinstance(parsed, dict) and parsed.get("error"):
                return False, ms, str(parsed["error"])[:180]
            return True, ms, f"HTTP {getattr(resp, 'status', 200)} OK"
    except urllib.error.HTTPError as exc:
        ms = int(round((time.perf_counter() - t0) * 1000))
        body = exc.read().decode("utf-8", errors="replace")[:180]
        return False, ms, f"HTTP {exc.code}: {body or exc.reason}"
    except Exception as exc:
        ms = int(round((time.perf_counter() - t0) * 1000))
        return False, ms, str(exc)[:180]


def _probe_gemini(cfg: Dict[str, Any]) -> Dict[str, Any]:
    key = str(cfg.get("geminiApiKey") or "").strip()
    if not key:
        return {"ok": False, "configured": False, "latencyMs": 0, "detail": "Sin API key configurada."}
    t0 = time.perf_counter()
    try:
        sync_migrated_env(cfg)
        res = ge.test_connection(override_key=key)
        ms = int(round((time.perf_counter() - t0) * 1000))
        return {
            "ok": bool(res.get("ok")),
            "configured": True,
            "latencyMs": ms,
            "detail": f"{res.get('model', 'gemini')} · {res.get('reply', 'OK')}",
        }
    except Exception as exc:
        ms = int(round((time.perf_counter() - t0) * 1000))
        return {"ok": False, "configured": True, "latencyMs": ms, "detail": str(exc)[:200]}


def _probe_pexels(cfg: Dict[str, Any]) -> Dict[str, Any]:
    key = str(cfg.get("pexelsApiKey") or "").strip()
    if not key:
        return {"ok": False, "configured": False, "latencyMs": 0, "detail": "Sin API key configurada."}
    ok, ms, detail = _http_get_probe(
        "https://api.pexels.com/videos/search?query=studio&per_page=1",
        {"Authorization": key},
    )
    return {"ok": ok, "configured": True, "latencyMs": ms, "detail": detail}


def _probe_pixabay(cfg: Dict[str, Any]) -> Dict[str, Any]:
    key = str(cfg.get("pixabayApiKey") or "").strip()
    if not key:
        return {"ok": False, "configured": False, "latencyMs": 0, "detail": "Sin API key configurada."}
    ok, ms, detail = _http_get_probe(
        f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}&q=studio&per_page=3"
        if hasattr(urllib, "parse")
        else f"https://pixabay.com/api/videos/?key={key}&q=studio&per_page=3",
        {},
    )
    return {"ok": ok, "configured": True, "latencyMs": ms, "detail": detail}


def _probe_unsplash(cfg: Dict[str, Any]) -> Dict[str, Any]:
    key = str(cfg.get("unsplashAccessKey") or "").strip()
    if not key:
        return {"ok": False, "configured": False, "latencyMs": 0, "detail": "Sin Access Key configurada."}
    ok, ms, detail = _http_get_probe(
        "https://api.unsplash.com/search/photos?query=studio&per_page=1",
        {"Authorization": f"Client-ID {key}"},
    )
    return {"ok": ok, "configured": True, "latencyMs": ms, "detail": detail}


def _probe_gpu(cfg: Dict[str, Any]) -> Dict[str, Any]:
    ptype = str(cfg.get("gpuProviderType") or "").strip().lower()
    if not ptype:
        return {"ok": False, "configured": False, "latencyMs": 0, "detail": "Sin proveedor GPU configurado."}
    valid, reason = validate_provider_config(cfg)
    return {
        "ok": valid,
        "configured": True,
        "latencyMs": 0,
        "detail": f"Configuración válida ({ptype})." if valid else (reason or "Configuración inválida."),
    }


def test_sidecar_providers(
    target: str = "all",
    overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run non-destructive live connectivity probes for configured sidecar providers."""
    import urllib.parse  # noqa: F401  (ensures urllib.parse is attached for _probe_pixabay)

    cfg = _effective_config(overrides)
    norm = str(target or "all").strip().lower()
    probes = {
        "gemini": _probe_gemini,
        "pexels": _probe_pexels,
        "pixabay": _probe_pixabay,
        "unsplash": _probe_unsplash,
        "gpu": _probe_gpu,
    }
    selected = _TARGETS if norm == "all" else ((norm,) if norm in probes else ())
    if not selected:
        raise ValueError(f"Unsupported provider test target: {target}")

    results = {name: probes[name](cfg) for name in selected}
    configured_entries = [r for r in results.values() if r["configured"]]
    overall_ok = bool(configured_entries) and all(r["ok"] for r in configured_entries)
    return {"ok": overall_ok, "results": results}
