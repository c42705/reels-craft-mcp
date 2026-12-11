"""Remote GPU provider validation and HTTP job dispatch for AI Sidecar."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

SUPPORTED_GPU_PROVIDERS = frozenset({"custom_http", "fal", "replicate"})
DEFAULT_REPLICATE_URL = "https://api.replicate.com/v1/predictions"
LOCAL_HTTP_HOSTS = frozenset({"localhost", "127.0.0.1"})


@dataclass
class GpuJobResult:
    """Structured result returned by remote GPU job dispatch."""

    ok: bool
    provider: str
    tool: str
    status: str  # "completed" | "submitted" | "error" | "unconfigured"
    output_url: str | None = None
    local_path: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


def _resolve_provider_fields(cfg: dict[str, Any] | None) -> tuple[str, str, str]:
    data = cfg if isinstance(cfg, dict) else {}
    ptype = str(data.get("gpuProviderType") or "").strip().lower()
    purl = str(data.get("gpuProviderUrl") or "").strip()
    pkey = str(data.get("gpuProviderKey") or "").strip()
    if ptype == "replicate" and not purl:
        purl = DEFAULT_REPLICATE_URL
    return ptype, purl, pkey


def validate_provider_config(cfg: dict[str, Any]) -> tuple[bool, str | None]:
    """Validate GPU provider type, endpoint URL security, and API key presence."""
    ptype, purl, pkey = _resolve_provider_fields(cfg)

    if ptype not in SUPPORTED_GPU_PROVIDERS:
        return (
            False,
            f"Unsupported gpuProviderType '{ptype}'. Expected one of: custom_http, fal, replicate.",
        )

    if not purl:
        return False, f"gpuProviderUrl is required for '{ptype}' provider."

    parsed = urllib.parse.urlparse(purl)
    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower()

    if scheme == "https":
        if not parsed.netloc or not hostname:
            return False, "gpuProviderUrl must include a valid host."
        is_local_http = False
    elif scheme == "http":
        if not parsed.netloc or hostname not in LOCAL_HTTP_HOSTS:
            return (
                False,
                "Insecure http:// gpuProviderUrl is only allowed for localhost or 127.0.0.1.",
            )
        is_local_http = True
    else:
        return (
            False,
            "gpuProviderUrl must use https:// (or http:// for localhost / 127.0.0.1).",
        )

    if ptype in {"fal", "replicate"} or (ptype == "custom_http" and not is_local_http):
        if not pkey:
            return False, f"gpuProviderKey is required for '{ptype}' provider."

    return True, None


def _build_request(
    ptype: str,
    purl: str,
    pkey: str,
    tool: str,
    payload: dict[str, Any],
) -> urllib.request.Request:
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if ptype == "fal":
        headers["Authorization"] = f"Key {pkey}"
        body: dict[str, Any] = {"tool": tool, **payload}
    elif ptype == "replicate":
        headers["Authorization"] = f"Bearer {pkey}"
        headers["Prefer"] = "wait"
        body = {"input": {"tool": tool, **payload}}
        if payload.get("version"):
            body["version"] = payload["version"]
    else:
        if pkey:
            headers["Authorization"] = f"Bearer {pkey}"
        body = {"tool": tool, "input": payload}

    return urllib.request.Request(
        purl,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )


def _is_http_url(value: Any) -> bool:
    return isinstance(value, str) and value.strip().startswith(("http://", "https://"))


def _extract_output_url(data: dict[str, Any]) -> str | None:
    for key in ("output_url", "outputUrl", "maskUrl", "videoUrl", "url"):
        val = data.get(key)
        if _is_http_url(val):
            return val.strip()

    output = data.get("output")
    if _is_http_url(output):
        return output.strip()
    if isinstance(output, list) and output and _is_http_url(output[0]):
        return output[0].strip()

    images = data.get("images")
    if isinstance(images, list) and images and isinstance(images[0], dict):
        img_url = images[0].get("url")
        if _is_http_url(img_url):
            return img_url.strip()

    video = data.get("video")
    if isinstance(video, dict):
        vid_url = video.get("url")
        if _is_http_url(vid_url):
            return vid_url.strip()

    return None


def _read_http_error_body(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read()
    except (AttributeError, OSError, ValueError):
        return str(getattr(exc, "reason", "") or exc)[:300]
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")[:300]
    return str(raw or "")[:300]


def _download_artifact(
    output_url: str,
    out_dir: Path,
    tool: str,
    timeout: int,
) -> str:
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    url_path = urllib.parse.urlparse(output_url).path
    raw_name = Path(url_path).name if url_path else ""
    if not raw_name or raw_name in {".", ".."}:
        safe_tool = "".join(c if c.isalnum() or c in {"-", "_"} else "_" for c in tool) or "artifact"
        raw_name = f"{safe_tool}_{int(time.time() * 1000)}.bin"

    dest = target_dir / raw_name
    with urllib.request.urlopen(output_url, timeout=timeout) as resp:
        content = resp.read()
    dest.write_bytes(content)
    return str(dest)


def dispatch_gpu_job(
    tool: str,
    payload: dict[str, Any],
    cfg: dict[str, Any],
    out_dir: Path | None = None,
    timeout: int = 120,
) -> GpuJobResult:
    """Validate provider config, submit a remote GPU job, and optionally download output."""
    ptype, purl, pkey = _resolve_provider_fields(cfg)
    valid, reason = validate_provider_config(cfg)
    if not valid:
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="unconfigured",
            error=reason,
        )

    req_payload = dict(payload or {})
    req = _build_request(ptype, purl, pkey, tool, req_payload)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_bytes = resp.read()
            raw_text = (
                raw_bytes.decode("utf-8", errors="replace")
                if isinstance(raw_bytes, bytes)
                else str(raw_bytes or "")
            )
            parsed: Any = json.loads(raw_text) if raw_text.strip() else {}
            if not isinstance(parsed, dict):
                parsed = {"data": parsed}

        output_url = _extract_output_url(parsed)
        local_path: str | None = None
        if output_url and out_dir is not None:
            local_path = _download_artifact(output_url, out_dir, tool, timeout)
            status = "completed"
        elif output_url:
            status = "completed"
        else:
            resp_status = str(parsed.get("status") or "").strip().lower()
            status = "completed" if resp_status in {"succeeded", "completed"} else "submitted"

        return GpuJobResult(
            ok=True,
            provider=ptype,
            tool=tool,
            status=status,
            output_url=output_url,
            local_path=local_path,
            meta=parsed,
            error=None,
        )
    except urllib.error.HTTPError as exc:
        err_body = _read_http_error_body(exc)
        detail = f"HTTP {exc.code}: {err_body}" if err_body else f"HTTP {exc.code}: {exc.reason}"
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="error",
            error=detail,
        )
    except urllib.error.URLError as exc:
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="error",
            error=f"URL error: {exc.reason}",
        )
    except TimeoutError as exc:
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="error",
            error=f"Timeout error: {exc or 'request timed out'}",
        )
    except json.JSONDecodeError as exc:
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="error",
            error=f"Invalid JSON response: {exc}",
        )
    except OSError as exc:
        return GpuJobResult(
            ok=False,
            provider=ptype,
            tool=tool,
            status="error",
            error=f"OS error: {exc}",
        )
