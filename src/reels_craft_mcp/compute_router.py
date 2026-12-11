"""Hybrid Compute Router deciding local CPU/ONNX vs remote GPU API execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, Literal, Optional

from config import load_ai_config
from gpu_providers import (
    DEFAULT_REPLICATE_URL,
    SUPPORTED_GPU_PROVIDERS,
    dispatch_gpu_job,
    validate_provider_config,
)

ComputeMode = Literal["local", "gpu_api"]

LOCAL_ALWAYS_TOOLS = frozenset({
    "auto_cut",
    "auto_cut_clip",
    "transcribe",
    "voice_enhance",
    "auto_reframe",
    "broll",
    "broll_search_or_generate",
})
GPU_FIRST_TOOLS = frozenset({"object_mask", "inpaint"})
LOCAL_CUTOUT_MAX_SEC = 12.0


@dataclass
class ToolDispatch:
    """Routing decision and execution metadata for an AI clip tool."""

    tool: str
    mode: ComputeMode
    status: str
    reason: str
    provider_type: str = ""
    warning: Optional[str] = None
    setup_hint: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


class ComputeRouter:
    """Routes AI tasks between local execution and optional remote GPU providers."""

    def __init__(self, ai_config: Optional[Dict[str, Any]] = None) -> None:
        self._explicit_config = ai_config

    def _config(self) -> Dict[str, Any]:
        return self._explicit_config if self._explicit_config is not None else load_ai_config()

    def _gpu_provider(self) -> tuple[str, str, str]:
        cfg = self._config()
        valid, _ = validate_provider_config(cfg)
        if not valid:
            return "", "", ""
        ptype = str(cfg.get("gpuProviderType") or "").strip().lower()
        purl = str(cfg.get("gpuProviderUrl") or "").strip()
        if ptype == "replicate" and not purl:
            purl = DEFAULT_REPLICATE_URL
        pkey = str(cfg.get("gpuProviderKey") or "").strip()
        return ptype, purl, pkey

    def has_gpu_provider(self) -> bool:
        ptype, _, _ = self._gpu_provider()
        return bool(ptype)

    def resolve(
        self,
        tool: str,
        *,
        clip_duration: float = 0.0,
        force_local: bool = False,
    ) -> ToolDispatch:
        """Determine whether a tool executes locally or via a remote GPU API."""
        norm_tool = str(tool or "").strip().lower()
        dur = max(0.0, float(clip_duration or 0.0))
        ptype, _, _ = self._gpu_provider()

        if norm_tool in LOCAL_ALWAYS_TOOLS:
            return ToolDispatch(
                tool=norm_tool,
                mode="local",
                status="ready",
                reason=f"Tool '{norm_tool}' always executes locally.",
            )

        if norm_tool == "person_cutout":
            if dur <= LOCAL_CUTOUT_MAX_SEC:
                return ToolDispatch(
                    tool=norm_tool,
                    mode="local",
                    status="ready",
                    reason=f"Clip duration {dur:.2f}s <= {LOCAL_CUTOUT_MAX_SEC:.0f}s; routing to local RVM ONNX.",
                )
            if force_local:
                return ToolDispatch(
                    tool=norm_tool,
                    mode="local",
                    status="warning",
                    reason=f"Clip duration {dur:.2f}s > {LOCAL_CUTOUT_MAX_SEC:.0f}s; running local RVM ONNX because forceLocal=True.",
                    warning=(
                        f"Clip is {dur:.1f}s (> {LOCAL_CUTOUT_MAX_SEC:.0f}s local threshold); "
                        "local RVM CPU matting may take longer."
                    ),
                )
            if ptype:
                return ToolDispatch(
                    tool=norm_tool,
                    mode="gpu_api",
                    status="ready",
                    provider_type=ptype,
                    reason=f"Clip duration {dur:.2f}s > {LOCAL_CUTOUT_MAX_SEC:.0f}s; routing to remote GPU provider '{ptype}'.",
                )
            return ToolDispatch(
                tool=norm_tool,
                mode="local",
                status="warning",
                reason=f"Clip duration {dur:.2f}s > {LOCAL_CUTOUT_MAX_SEC:.0f}s and no GPU provider configured; falling back to local RVM ONNX.",
                warning=(
                    f"Clip is {dur:.1f}s (> {LOCAL_CUTOUT_MAX_SEC:.0f}s) with no remote GPU provider; "
                    "running local RVM ONNX fallback."
                ),
                setup_hint="Set GPU_PROVIDER_TYPE (custom_http/replicate/fal), GPU_PROVIDER_URL, and GPU_PROVIDER_KEY for >12s clips.",
            )

        if norm_tool in GPU_FIRST_TOOLS:
            if ptype and not force_local:
                return ToolDispatch(
                    tool=norm_tool,
                    mode="gpu_api",
                    status="ready",
                    provider_type=ptype,
                    reason=f"Routing '{norm_tool}' to configured '{ptype}' GPU API.",
                )
            return ToolDispatch(
                tool=norm_tool,
                mode="local",
                status="provider_required",
                reason=f"Tool '{norm_tool}' requires a configured GPU provider (custom_http, replicate, or fal).",
                setup_hint=(
                    f"Configure GPU_PROVIDER_TYPE (custom_http|replicate|fal), GPU_PROVIDER_URL, and GPU_PROVIDER_KEY "
                    f"to run '{norm_tool}' remotely."
                ),
            )

        raise ValueError(f"Unsupported AI tool: {tool}")

    def _invoke_gpu_api(self, tool: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch a JSON request via gpu_providers for custom_http, replicate, or fal."""
        res = dispatch_gpu_job(tool, payload, self._config())
        if not res.ok:
            raise RuntimeError(res.error or f"GPU provider '{res.provider or 'none'}' failed ({res.status}).")
        out: Dict[str, Any] = {
            "ok": True,
            "provider": res.provider,
            "status": res.status,
            **res.meta,
        }
        if res.output_url:
            out.setdefault("outputUrl", res.output_url)
        if res.local_path:
            out.setdefault("localPath", res.local_path)
        return out

    def dispatch(
        self,
        tool: str,
        payload: Dict[str, Any],
        *,
        clip_duration: float = 0.0,
        force_local: bool = False,
        local_fn: Optional[Callable[[], Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Resolve routing and execute either remote GPU API or local handler."""
        plan = self.resolve(tool, clip_duration=clip_duration, force_local=force_local)

        if plan.mode == "gpu_api":
            remote_res = self._invoke_gpu_api(plan.tool, payload)
            return {
                **remote_res,
                "tool": plan.tool,
                "mode": "gpu_api",
                "dispatch": plan.to_dict(),
            }

        if plan.status == "provider_required" and local_fn is None:
            return {
                "ok": False,
                "tool": plan.tool,
                "mode": "local",
                "status": "provider_required",
                "setupHint": plan.setup_hint,
                "dispatch": plan.to_dict(),
            }

        if local_fn is None:
            return {
                "ok": True,
                "tool": plan.tool,
                "mode": "local",
                "dispatch": plan.to_dict(),
            }

        local_res = local_fn()
        out = {
            **local_res,
            "tool": local_res.get("tool", plan.tool),
            "mode": "local",
            "dispatch": plan.to_dict(),
        }
        if plan.warning and "warning" not in out:
            out["warning"] = plan.warning
        return out

    def capabilities(self) -> Dict[str, Any]:
        """Return tool routing capabilities and GPU configuration summary."""
        ptype, purl, _ = self._gpu_provider()
        gpu_ready = bool(ptype)
        tools = {
            "auto_cut": {"mode": "local", "available": True},
            "transcribe": {"mode": "local", "available": True},
            "voice_enhance": {"mode": "local", "available": True},
            "auto_reframe": {"mode": "local", "available": True},
            "broll": {"mode": "local", "available": True},
            "person_cutout": {
                "mode": "hybrid",
                "localMaxSec": LOCAL_CUTOUT_MAX_SEC,
                "available": True,
                "gpuOffload": gpu_ready,
            },
            "object_mask": {
                "mode": "gpu_api",
                "available": gpu_ready,
                "status": "ready" if gpu_ready else "provider_required",
            },
            "inpaint": {
                "mode": "gpu_api",
                "available": gpu_ready,
                "status": "ready" if gpu_ready else "provider_required",
            },
        }
        return {
            "localCutoutMaxSec": LOCAL_CUTOUT_MAX_SEC,
            "gpuConfigured": gpu_ready,
            "gpuProviderType": ptype or None,
            "gpuProviderUrl": purl or None,
            "supportedGpuProviders": sorted(SUPPORTED_GPU_PROVIDERS),
            "tools": tools,
        }
