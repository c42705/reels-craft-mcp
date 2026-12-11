"""
Multi-provider B-Roll & Stock Photo search implementations and cascade logic.
Supports Pixabay, Unsplash, Pexels, Openverse, and Google Gemini Imagen.
"""

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from broll.config import (
    BROLL_CACHE_DIR,
    PROVIDER_META,
    PROVIDER_ORDER,
    _call,
    _gemini_is_configured,
    _provider_key,
    _resolve_attr,
    ensure_dirs,
    load_broll_config,
    logger,
)
from broll.media_io import _cache_get, _cache_set

_DOC_NOISE_RE = re.compile(
    r"\b(boletin|anses|resolucion|resolución|newspaper|magazine|page\s*\d+|"
    r"comic|manga|scan|scanned|pdf|diagram|screenshot|infographic|document|certificate)\b",
    re.IGNORECASE,
)

_PIXABAY_ERR = dict(
    auth_codes=(400, 401, 403),
    auth_msg="API Key de Pixabay inválida o rechazada (HTTP {code}).",
    rate_msg="Límite de peticiones de Pixabay excedido (HTTP 429).",
)
_PEXELS_ERR = dict(auth_codes=(401,), auth_msg="API Key de Pexels inválida o expirada (HTTP 401).")


def _fetch_json(
    url: str, headers: Dict[str, str], api_label: str,
    auth_codes: Tuple[int, ...] = (), auth_msg: str = "", rate_msg: str = "",
) -> dict:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if auth_codes and e.code in auth_codes:
            raise ValueError(auth_msg.format(code=e.code))
        if rate_msg and e.code == 429:
            raise ValueError(rate_msg)
        raise ValueError(f"Error de {api_label} (HTTP {e.code}): {e.reason}")
    except Exception as e:
        raise ValueError(f"No se pudo conectar a {api_label}: {e}")


def _require_key(provider: str, api_key: Optional[str], missing_msg: str) -> str:
    key = _call("_provider_key", _provider_key, provider, api_key)
    if not key:
        raise ValueError(missing_msg)
    return key


def _make_item(
    item_id: str, provider: str, media_type: str, url: str, thumbnail: str,
    credit: str, query: str, duration: float = 4.0, width: int = 1080, height: int = 1920,
    **extra,
) -> dict:
    item = {
        "id": item_id, "provider": provider, "media_type": media_type,
        "duration": duration, "width": width, "height": height,
        "url": url, "thumbnail": thumbnail, "credit": credit, "query": query,
    }
    item.update(extra)
    return item


def _cached_search(ckey: str, bypass_cache: bool, loader) -> List[dict]:
    if not bypass_cache:
        cached = _call("_cache_get", _cache_get, ckey)
        if cached is not None:
            return cached
    results = loader()
    _call("_cache_set", _cache_set, ckey, results)
    return results


def search_pixabay_videos(
    query: str, api_key: Optional[str] = None, per_page: int = 5, bypass_cache: bool = False,
) -> List[dict]:
    """Search stock videos on Pixabay API."""
    q = (query or "").strip() or "business"
    key = _require_key("pixabay", api_key, "No hay API Key de Pixabay configurada.")
    cnt = max(3, min(20, int(per_page or 5)))

    def _load() -> List[dict]:
        url = (
            f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}"
            f"&q={urllib.parse.quote(q)}&per_page={cnt}&safesearch=true"
        )
        data = _fetch_json(url, {"User-Agent": "ReelsStudio/2.0 (Pixabay-Client)"}, "Pixabay Videos API", **_PIXABAY_ERR)
        results = []
        for hit in data.get("hits", []):
            videos_map = hit.get("videos") or {}
            candidates_vid = []
            for size_name in ("large", "medium", "small", "tiny"):
                vinfo = videos_map.get(size_name)
                if isinstance(vinfo, dict) and vinfo.get("url"):
                    w, h = int(vinfo.get("width") or 0), int(vinfo.get("height") or 0)
                    score = (10000 if h > w else 0) + (1000 if size_name == "medium" else 500 if size_name == "large" else 100)
                    candidates_vid.append((score, vinfo))
            if not candidates_vid:
                continue
            candidates_vid.sort(key=lambda x: x[0], reverse=True)
            chosen = candidates_vid[0][1]
            thumb = chosen.get("thumbnail") or (videos_map.get("tiny") or {}).get("thumbnail") or ""
            results.append(_make_item(
                f"pixabay_v_{hit.get('id')}", "pixabay", "video", chosen.get("url"), thumb,
                hit.get("user") or "Pixabay", q,
                duration=float(hit.get("duration") or 6.0),
                width=int(chosen.get("width") or 1080), height=int(chosen.get("height") or 1920),
            ))
        return results

    return _cached_search(f"pixabay_video:{q.lower()}:{cnt}", bypass_cache, _load)


def search_pixabay_photos(
    query: str, api_key: Optional[str] = None, orientation: str = "vertical",
    per_page: int = 5, bypass_cache: bool = False,
) -> List[dict]:
    """Search vertical stock photos on Pixabay API."""
    q = (query or "").strip() or "business"
    key = _require_key("pixabay", api_key, "No hay API Key de Pixabay configurada.")
    cnt = max(3, min(20, int(per_page or 5)))
    orient = orientation if orientation in ("vertical", "horizontal", "all") else "vertical"

    def _fetch(or_val: str) -> dict:
        url = (
            f"https://pixabay.com/api/?key={urllib.parse.quote(key)}"
            f"&q={urllib.parse.quote(q)}&image_type=photo&orientation={or_val}&per_page={cnt}&safesearch=true"
        )
        return _fetch_json(url, {"User-Agent": "ReelsStudio/2.0 (Pixabay-Client)"}, "Pixabay Fotos API", **_PIXABAY_ERR)

    def _load() -> List[dict]:
        hits = _fetch(orient).get("hits") or []
        if not hits and orient == "vertical":
            hits = _fetch("all").get("hits") or []
        results = []
        for hit in hits:
            img_url = hit.get("largeImageURL") or hit.get("webformatURL")
            if not img_url:
                continue
            results.append(_make_item(
                f"pixabay_p_{hit.get('id')}", "pixabay", "photo", img_url,
                hit.get("webformatURL") or hit.get("previewURL") or img_url,
                hit.get("user") or "Pixabay", q,
                width=int(hit.get("imageWidth") or hit.get("webformatWidth") or 1080),
                height=int(hit.get("imageHeight") or hit.get("webformatHeight") or 1920),
            ))
        return results

    return _cached_search(f"pixabay_photo:{q.lower()}:{orient}:{cnt}", bypass_cache, _load)


def search_unsplash_photos(
    query: str, api_key: Optional[str] = None, orientation: str = "portrait",
    per_page: int = 5, bypass_cache: bool = False,
) -> List[dict]:
    """Search vertical stock photos on Unsplash API."""
    q = (query or "").strip() or "business"
    key = _require_key("unsplash", api_key, "No hay Access Key de Unsplash configurada.")
    cnt = max(1, min(20, int(per_page or 5)))
    orient = orientation if orientation in ("portrait", "landscape", "squarish") else "portrait"

    def _load() -> List[dict]:
        url = f"https://api.unsplash.com/search/photos?query={urllib.parse.quote(q)}&orientation={orient}&per_page={cnt}"
        headers = {"Authorization": f"Client-ID {key}", "Accept-Version": "v1", "User-Agent": "ReelsStudio/2.0 (Unsplash-Client)"}
        data = _fetch_json(
            url, headers, "Unsplash API",
            auth_codes=(401, 403), auth_msg="Access Key de Unsplash inválida o límite excedido (HTTP {code}).",
        )
        results = []
        for item in data.get("results", []):
            urls = item.get("urls") or {}
            img_url = urls.get("regular") or urls.get("full") or urls.get("small")
            if not img_url:
                continue
            user, links = item.get("user") or {}, item.get("links") or {}
            results.append(_make_item(
                f"unsplash_{item.get('id')}", "unsplash", "photo", img_url,
                urls.get("small") or urls.get("thumb") or img_url,
                user.get("name") or user.get("username") or "Unsplash", q,
                width=int(item.get("width") or 1080), height=int(item.get("height") or 1920),
                download_location=links.get("download_location") or "",
            ))
        return results

    return _cached_search(f"unsplash_photo:{q.lower()}:{orient}:{cnt}", bypass_cache, _load)


def search_pexels_videos(
    query: str, api_key: Optional[str] = None, orientation: str = "portrait",
    per_page: int = 5, count: Optional[int] = None, bypass_cache: bool = False,
) -> List[dict]:
    """Search vertical videos on Pexels API."""
    if count is not None:
        per_page = count
    q = (query or "").strip() or "business"
    key = _require_key("pexels", api_key, "No hay API Key de Pexels configurada.")
    cnt = max(1, min(20, int(per_page or 5)))

    def _load() -> List[dict]:
        url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(q)}&orientation={orientation}&size=medium&per_page={cnt}"
        data = _fetch_json(url, {"Authorization": key, "User-Agent": "ReelsStudio/2.0 (Pexels-Client)"}, "Pexels API", **_PEXELS_ERR)
        results = []
        for v in data.get("videos", []):
            files = v.get("video_files", [])
            chosen_file = None
            for f in files:
                w, h = f.get("width") or 0, f.get("height") or 0
                if "mp4" in (f.get("file_type") or "") and h > w:
                    chosen_file = f
                    if h >= 1080:
                        break
            if not chosen_file and files:
                chosen_file = next((f for f in files if "mp4" in (f.get("file_type") or "")), files[0])
            if chosen_file and chosen_file.get("link"):
                user = v.get("user") or {}
                results.append(_make_item(
                    str(v.get("id")), "pexels", "video", chosen_file.get("link"), v.get("image"),
                    user.get("name") or "Pexels", q,
                    duration=float(v.get("duration") or 5.0),
                    width=int(chosen_file.get("width") or v.get("width") or 1080),
                    height=int(chosen_file.get("height") or v.get("height") or 1920),
                ))
        return results

    return _cached_search(f"pexels_video:{q.lower()}:{orientation}:{cnt}", bypass_cache, _load)


def search_pexels_photos(
    query: str, api_key: Optional[str] = None, orientation: str = "portrait",
    per_page: int = 5, bypass_cache: bool = False,
) -> List[dict]:
    """Search vertical stock photos on Pexels API."""
    q = (query or "").strip() or "business"
    key = _require_key("pexels", api_key, "No hay API Key de Pexels configurada.")
    cnt = max(1, min(20, int(per_page or 5)))

    def _load() -> List[dict]:
        url = f"https://api.pexels.com/v1/search?query={urllib.parse.quote(q)}&orientation={orientation}&per_page={cnt}"
        data = _fetch_json(url, {"Authorization": key, "User-Agent": "ReelsStudio/2.0 (Pexels-Client)"}, "Pexels Fotos API", **_PEXELS_ERR)
        results = []
        for p in data.get("photos", []):
            src = p.get("src") or {}
            img_url = src.get("large2x") or src.get("portrait") or src.get("large") or src.get("original")
            if not img_url:
                continue
            results.append(_make_item(
                f"pexels_p_{p.get('id')}", "pexels", "photo", img_url,
                src.get("medium") or src.get("small") or img_url,
                p.get("photographer") or "Pexels", q,
                width=int(p.get("width") or 1080), height=int(p.get("height") or 1920),
            ))
        return results

    return _cached_search(f"pexels_photo:{q.lower()}:{orientation}:{cnt}", bypass_cache, _load)


def search_openverse_photos(query: str, per_page: int = 5, bypass_cache: bool = False) -> List[dict]:
    """Search CC0 / CC-BY stock photos on Openverse API (no API key needed)."""
    q = (query or "").strip() or "technology"
    cnt = max(1, min(20, int(per_page or 5)))

    def _fetch(with_tall: bool, with_photo_cat: bool = True) -> dict:
        extra = "&aspect_ratio=tall" if with_tall else ""
        cat = "&category=photograph" if with_photo_cat else ""
        url = (
            f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(q)}"
            f"{extra}{cat}&page_size={min(20, max(cnt * 2, 8))}&license_type=commercial,modification"
        )
        return _fetch_json(
            url, {"User-Agent": "ReelsStudio/2.0 (Openverse-Client)", "Accept": "application/json"}, "Openverse API",
        )

    def _load() -> List[dict]:
        raw_results = _fetch(True, True).get("results") or []
        if not raw_results:
            raw_results = _fetch(False, True).get("results") or []
        if not raw_results:
            raw_results = _fetch(False, False).get("results") or []
        results = []
        for item in raw_results:
            img_url = str(item.get("url") or "").strip()
            if not img_url.startswith(("http://", "https://")) or _DOC_NOISE_RE.search(f"{item.get('title') or ''} {img_url}"):
                continue
            thumb = str(item.get("thumbnail") or "").strip()
            if not thumb.startswith(("http://", "https://")):
                thumb = img_url
            results.append(_make_item(
                f"openverse_{item.get('id')}", "openverse", "photo", img_url, thumb,
                item.get("creator") or "Openverse", q,
                width=int(item.get("width") or 1080), height=int(item.get("height") or 1920),
                license=item.get("license") or "",
            ))
            if len(results) >= cnt:
                break
        return results

    return _cached_search(f"openverse_photo:{q.lower()}:{cnt}", bypass_cache, _load)


def generate_gemini_broll_photo(query: str, count: int = 1) -> List[dict]:
    """Generate vertical 9:16 photorealistic stock photo(s) via Google Gemini Imagen."""
    _call("ensure_dirs", ensure_dirs)
    import base64
    import gemini_engine as ge

    q = (query or "").strip() or "modern technology workspace"
    client = ge.get_client()
    cfg = ge.load_raw_config()
    img_models = [cfg.get("imageModel") or ge.DEFAULT_IMAGE_MODEL]
    for im in ge.FALLBACK_IMAGE_MODELS:
        if im not in img_models:
            img_models.append(im)

    prompt_text = (
        f"Photorealistic vertical 9:16 editorial photography for a short-form social video: {q}. "
        "Cinematic natural lighting, shallow depth of field, modern high-craft composition, "
        "strictly no text, no letters, no logos, no watermarks."
    )
    target_n = max(1, min(2, int(count or 1)))
    results = []
    slug = re.sub(r"[^\w\-]", "_", q.lower())[:24].strip("_") or "gemini_broll"
    cache_dir = Path(_resolve_attr("BROLL_CACHE_DIR", BROLL_CACHE_DIR))

    for idx in range(target_n):
        interaction, last_err = None, None
        for im in img_models:
            try:
                interaction = client.interactions.create(model=im, input=prompt_text, store=False)
                if interaction and getattr(interaction, "output_image", None) and interaction.output_image.data:
                    break
            except Exception as e:
                last_err, interaction = e, None
        if not interaction or not getattr(interaction, "output_image", None) or not interaction.output_image.data:
            if results:
                break
            raise RuntimeError(f"Gemini no devolvió imagen para B-Roll: {last_err}")

        raw_bytes = base64.b64decode(interaction.output_image.data)
        digest = hashlib.sha256(f"{q}:{time.time()}:{idx}".encode("utf-8")).hexdigest()[:10]
        dest = cache_dir / f"gemini_{slug}_{digest}.png"
        dest.write_bytes(raw_bytes)
        media_url = f"/api/media?path={urllib.parse.quote('data/broll_cache/' + dest.name)}"
        results.append(_make_item(
            f"gemini_{slug}_{digest}", "gemini", "photo", media_url, media_url,
            "Google Gemini IA", q, local_path=str(dest),
        ))
    return results


def _video_and_photo(
    vid_name: str, vid_fn, photo_name: str, photo_fn,
    query: str, mt: str, count: int, api_key: Optional[str], bypass_cache: bool,
) -> List[dict]:
    out: List[dict] = []
    if mt in ("all", "video"):
        out.extend(_call(vid_name, vid_fn, query, api_key=api_key, per_page=count, bypass_cache=bypass_cache))
    if mt == "photo" or (mt == "all" and len(out) < count):
        rem = count if mt == "photo" else max(2, count - len(out))
        out.extend(_call(photo_name, photo_fn, query, api_key=api_key, per_page=rem, bypass_cache=bypass_cache))
    return out[:count]


def _search_single_provider(
    provider: str, query: str, media_type: str = "all", count: int = 5,
    api_key: Optional[str] = None, bypass_cache: bool = False,
) -> List[dict]:
    p = (provider or "").strip().lower()
    mt = (media_type or "all").strip().lower()
    if mt not in ("all", "photo", "video"):
        mt = "all"

    if p == "pixabay":
        return _video_and_photo("search_pixabay_videos", search_pixabay_videos, "search_pixabay_photos", search_pixabay_photos, query, mt, count, api_key, bypass_cache)
    if p == "unsplash":
        return [] if mt == "video" else _call("search_unsplash_photos", search_unsplash_photos, query, api_key=api_key, per_page=count, bypass_cache=bypass_cache)[:count]
    if p == "pexels":
        return _video_and_photo("search_pexels_videos", search_pexels_videos, "search_pexels_photos", search_pexels_photos, query, mt, count, api_key, bypass_cache)
    if p == "openverse":
        return [] if mt == "video" else _call("search_openverse_photos", search_openverse_photos, query, per_page=count, bypass_cache=bypass_cache)[:count]
    if p == "gemini":
        return [] if mt == "video" else _call("generate_gemini_broll_photo", generate_gemini_broll_photo, query, count=min(2, count))
    raise ValueError(f"Proveedor de B-Roll desconocido: {provider}")


def search_broll_media(
    query: str, provider: str = "auto", media_type: str = "all", count: int = 5,
    api_key: Optional[str] = None, bypass_cache: bool = False,
    exclude_providers: Optional[Iterable[str]] = None,
) -> dict:
    """Search photos/videos across a specific provider or automatic cascade of enabled providers."""
    prov_order = _resolve_attr("PROVIDER_ORDER", PROVIDER_ORDER)
    prov_meta = _resolve_attr("PROVIDER_META", PROVIDER_META)
    q = (query or "").strip() or "business"
    req_prov = (provider or "auto").strip().lower()
    mt = (media_type or "all").strip().lower()
    if mt not in ("all", "photo", "video"):
        mt = "all"
    cnt = max(1, int(count or 5))
    excluded = {str(p).strip().lower() for p in (exclude_providers or []) if str(p).strip()}

    if req_prov in prov_order:
        if req_prov in excluded:
            return {"items": [], "provider_used": None, "providers_tried": [], "errors": {}}
        items = _call("_search_single_provider", _search_single_provider, req_prov, q, media_type=mt, count=cnt, api_key=api_key, bypass_cache=bypass_cache)
        return {"items": items, "provider_used": req_prov if items else None, "providers_tried": [req_prov], "errors": {}}

    cfg = _call("load_broll_config", load_broll_config)
    if mt == "all" and cfg.get("media_type") in ("all", "photo", "video"):
        mt = cfg["media_type"]

    ordered: List[str] = []
    pref = str(cfg.get("preferred_provider") or "auto").strip().lower()
    if pref in prov_order and pref != "gemini":
        ordered.append(pref)
    for p in ("pixabay", "unsplash", "pexels", "openverse"):
        if p not in ordered:
            ordered.append(p)

    candidates_provs: List[str] = []
    for p in ordered:
        if p in excluded:
            continue
        p_cfg = cfg["providers"].get(p) or {}
        if p in ("pixabay", "unsplash", "pexels"):
            if p_cfg.get("api_key") and p_cfg.get("enabled", True):
                candidates_provs.append(p)
        elif p == "openverse" and p_cfg.get("enabled", True):
            candidates_provs.append(p)

    gemini_enabled = ("gemini" not in excluded) and bool(cfg.get("gemini_fallback", True)) and _call("_gemini_is_configured", _gemini_is_configured)
    items: List[dict] = []
    seen_ids = set()
    providers_tried: List[str] = []
    errors: Dict[str, str] = {}
    provider_used: Optional[str] = None

    def _append_items(res: List[dict], prov_name: str) -> None:
        nonlocal provider_used
        for it in res:
            it_id = str(it.get("id") or "")
            if it_id and it_id not in seen_ids:
                seen_ids.add(it_id)
                items.append(it)
                if not provider_used:
                    provider_used = prov_name

    for p in candidates_provs:
        if mt == "video" and not prov_meta[p]["supportsVideo"]:
            continue
        providers_tried.append(p)
        try:
            res = _call("_search_single_provider", _search_single_provider, p, q, media_type=mt, count=cnt, bypass_cache=bypass_cache)
            _append_items(res, p)
            if len(items) >= cnt:
                break
        except Exception as e:
            errors[p] = str(e)
            logger.warning("B-Roll provider '%s' failed for '%s': %s", p, q, e)

    if not items and gemini_enabled and mt != "video":
        providers_tried.append("gemini")
        try:
            _append_items(_call("_search_single_provider", _search_single_provider, "gemini", q, media_type="photo", count=1, bypass_cache=bypass_cache), "gemini")
        except Exception as e:
            errors["gemini"] = str(e)
            logger.warning("Gemini B-Roll fallback failed for '%s': %s", q, e)

    return {"items": items[:cnt], "provider_used": provider_used, "providers_tried": providers_tried, "errors": errors}


def search_broll_hybrid(
    query: str, prefer_ai: bool = False, exclude_providers: Optional[Iterable[str]] = None,
    media_type: str = "all", count: int = 3, bypass_cache: bool = False,
) -> dict:
    """Hybrid D-3 search: optionally tries Gemini Imagen 9:16 first, falling back to cascading stock providers."""
    excluded = {str(p).strip().lower() for p in (exclude_providers or []) if str(p).strip()}
    mt = (media_type or "all").strip().lower()
    if prefer_ai and ("gemini" not in excluded) and _call("_gemini_is_configured", _gemini_is_configured) and mt != "video":
        try:
            ai_res = _call("search_broll_media", search_broll_media, query, provider="gemini", media_type="photo", count=1, bypass_cache=bypass_cache)
            if ai_res and len(ai_res.get("items") or []) >= 1:
                return ai_res
        except Exception as e:
            logger.warning("Hybrid Gemini-first B-Roll search failed for '%s': %s", query, e)
    return _call("search_broll_media", search_broll_media, query, provider="auto", media_type=media_type, count=count, bypass_cache=bypass_cache, exclude_providers=excluded)


def test_provider_connection(provider: str, query: str = "business", api_key: Optional[str] = None) -> dict:
    """Verify connectivity & credentials for a given B-Roll provider."""
    prov_order = _resolve_attr("PROVIDER_ORDER", PROVIDER_ORDER)
    prov_meta = _resolve_attr("PROVIDER_META", PROVIDER_META)
    p = (provider or "").strip().lower()
    if p not in prov_order:
        raise ValueError(f"Proveedor desconocido: {provider}")
    q = (query or "").strip() or "business"
    if p == "gemini":
        import gemini_engine as ge
        res = ge.test_connection()
        return {"ok": True, "provider": "gemini", "count": 1, "message": f"Gemini IA conectado ({res.get('model', 'gemini')}) · Listo para generar fotos 9:16."}
    mt = "video" if p == "pexels" else "all"
    items = _call("_search_single_provider", _search_single_provider, p, q, media_type=mt, count=2, api_key=api_key, bypass_cache=True)
    if p == "pixabay" and not items:
        items = _call("_search_single_provider", _search_single_provider, "pixabay", q, media_type="photo", count=2, api_key=api_key, bypass_cache=True)
    label = prov_meta[p]["label"]
    return {"ok": True, "provider": p, "count": len(items), "message": f"{label} OK · {len(items)} resultado(s) para «{q}»."}


def fetch_broll_clips(
    query: str, api_key: Optional[str] = None, orientation: str = "portrait",
    per_page: int = 5, count: Optional[int] = None, provider: str = "auto", media_type: str = "all",
) -> List[dict]:
    """Backward-compatible entry point for Pexels or multi-provider cascade."""
    cnt = count if count is not None else per_page
    if api_key and (provider or "auto").lower() == "auto":
        return _call("search_pexels_videos", search_pexels_videos, query, api_key=api_key, orientation=orientation, per_page=cnt)
    return _call("search_broll_media", search_broll_media, query, provider=provider, media_type=media_type, count=cnt, api_key=api_key)["items"]
