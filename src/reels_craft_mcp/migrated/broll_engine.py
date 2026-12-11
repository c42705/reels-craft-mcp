"""
B-Roll & Stock Photo Engine for Reels Studio.
Supports multiple providers:
  - Pixabay (vertical photos & videos, 100 req/min, instant free key)
  - Unsplash (vertical editorial photos, instant Demo key)
  - Pexels (legacy photos & videos if user already has a key)
  - Openverse (CC0/CC-BY photos without API key)
  - Google Gemini Imagen (vertical 9:16 photo fallback using configured Google API key)

Converts photos into smooth 9:16 Ken Burns motion clips with FFmpeg and caches
downloads & search responses locally (24h TTL).

Backward-compatible facade re-exporting all public and internal symbols from `broll.*`.
"""

from broll.assembler import (
    _MOTIONS,
    apply_broll_cutaways,
    assemble_broll_background,
    assemble_storyboard_scenes,
)
from broll.config import (
    BROLL_CACHE_DIR,
    BROLL_CONFIG_FILE,
    DATA_DIR,
    IMAGE_EXTS,
    PEXELS_CONFIG_FILE,
    PROVIDER_META,
    PROVIDER_ORDER,
    SEARCH_CACHE_DIR,
    _count_cached_assets,
    _default_broll_config,
    _env_key_for,
    _gemini_is_configured,
    _is_masked_value,
    _mirror_pexels_legacy,
    _provider_key,
    ensure_dirs,
    get_public_broll_config,
    get_public_pexels_config,
    is_image_path,
    load_broll_config,
    load_pexels_config,
    logger,
    mask_key,
    save_broll_config,
    save_pexels_config,
)
from broll.media_io import (
    _cache_file,
    _cache_get,
    _cache_set,
    _guess_image_ext,
    _trigger_unsplash_download,
    download_broll_clip,
    import_broll_item,
    photo_to_video_clip,
)
from broll.planner import (
    plan_and_fetch_broll_from_video,
    plan_and_fetch_broll_storyboard,
    plan_broll_from_transcript,
    plan_broll_scenes,
)
from broll.providers import (
    _search_single_provider,
    fetch_broll_clips,
    generate_gemini_broll_photo,
    search_broll_hybrid,
    search_broll_media,
    search_openverse_photos,
    search_pexels_photos,
    search_pexels_videos,
    search_pixabay_photos,
    search_pixabay_videos,
    search_unsplash_photos,
    test_provider_connection,
)

__all__ = [
    "logger",
    "DATA_DIR",
    "BROLL_CACHE_DIR",
    "SEARCH_CACHE_DIR",
    "PEXELS_CONFIG_FILE",
    "BROLL_CONFIG_FILE",
    "IMAGE_EXTS",
    "PROVIDER_ORDER",
    "PROVIDER_META",
    "ensure_dirs",
    "is_image_path",
    "mask_key",
    "_is_masked_value",
    "_default_broll_config",
    "_gemini_is_configured",
    "_env_key_for",
    "_count_cached_assets",
    "load_broll_config",
    "_mirror_pexels_legacy",
    "save_broll_config",
    "get_public_broll_config",
    "load_pexels_config",
    "save_pexels_config",
    "get_public_pexels_config",
    "_cache_file",
    "_cache_get",
    "_cache_set",
    "_provider_key",
    "search_pixabay_videos",
    "search_pixabay_photos",
    "search_unsplash_photos",
    "search_pexels_videos",
    "search_pexels_photos",
    "search_openverse_photos",
    "generate_gemini_broll_photo",
    "_search_single_provider",
    "search_broll_media",
    "search_broll_hybrid",
    "test_provider_connection",
    "fetch_broll_clips",
    "_guess_image_ext",
    "_trigger_unsplash_download",
    "download_broll_clip",
    "photo_to_video_clip",
    "import_broll_item",
    "plan_broll_scenes",
    "plan_and_fetch_broll_storyboard",
    "plan_broll_from_transcript",
    "plan_and_fetch_broll_from_video",
    "_MOTIONS",
    "apply_broll_cutaways",
    "assemble_storyboard_scenes",
    "assemble_broll_background",
]
