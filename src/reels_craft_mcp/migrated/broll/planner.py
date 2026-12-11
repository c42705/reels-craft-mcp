"""
B-Roll Scene Planning & Storyboard Builders (script and transcript based).
"""

import json
import re
from typing import List, Optional, Tuple

import prompt_engine as prompts

from broll.config import _call, logger
from broll.providers import search_broll_media


def plan_broll_scenes(
    script_text: str,
    total_duration: float,
    user_keywords: Optional[List[str]] = None,
) -> List[dict]:
    """
    Splits the script into 2 to 8 visual scenes with duration, text excerpt and stock search query.
    Uses Gemini AI if configured, with a smart algorithmic fallback based on script sentences.
    """
    total_duration = max(3.0, float(total_duration or 15.0))
    ideal_scene_len = 4.0
    num_scenes = max(2, min(8, int(round(total_duration / ideal_scene_len))))

    try:
        import gemini_engine as ge
        if ge.is_configured():
            prompt = prompts.render(
                "broll_plan_scenes",
                total_duration=f"{total_duration:.1f}",
                script_text=script_text,
                num_scenes=num_scenes,
            )
            raw = ge.generate_text_with_fallback(prompt)
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            scenes = json.loads(raw)
            if isinstance(scenes, list) and len(scenes) >= 2:
                sum_d = sum(float(s.get("duration", 4.0)) for s in scenes)
                factor = total_duration / max(0.1, sum_d)
                for s in scenes:
                    s["duration"] = round(float(s.get("duration", 4.0)) * factor, 2)
                    if "text" not in s or not s["text"]:
                        s["text"] = f"Escena {s.get('scene', 1)}"
                return scenes
    except Exception as e:
        logger.warning("Gemini B-Roll scene planning failed, using algorithmic fallback: %s", e)

    sentences = [s.strip() for s in re.split(r"[.!?\n;]+", script_text) if len(s.strip()) > 3]
    if not sentences:
        sentences = [script_text]

    base_kws = [k.strip().lower() for k in (user_keywords or []) if k.strip()]
    kw_expansions = [
        "modern business office laptop",
        "creative entrepreneur thinking workspace",
        "financial growth stock chart",
        "urban city architecture sunset",
        "minimalist technology smartphone hands",
        "team meeting brainstorming room",
        "productive focused person working",
        "abstract futuristic light movement",
    ]

    if base_kws:
        k0 = base_kws[0]
        kw_expansions = [
            f"{k0} modern workspace",
            f"{k0} focused person laptop",
            f"{k0} analytics success chart",
            f"{k0} creative lifestyle concept",
            f"{k0} team collaboration meeting",
            f"{k0} minimalist technology design",
        ]

    scene_dur = round(total_duration / num_scenes, 2)
    scenes = []
    accum_dur = 0.0

    for i in range(num_scenes):
        dur = scene_dur if i < num_scenes - 1 else round(total_duration - accum_dur, 2)
        accum_dur += dur
        query = kw_expansions[i % len(kw_expansions)]
        text_excerpt = sentences[i % len(sentences)] if sentences else f"Escena {i+1}"
        if len(text_excerpt) > 90:
            text_excerpt = text_excerpt[:87] + "..."

        scenes.append({
            "scene": i + 1,
            "duration": max(1.5, dur),
            "text": text_excerpt,
            "query": query,
        })

    return scenes


def _populate_storyboard_scenes(
    scenes: List[dict],
    clips_per_scene: int,
    provider: str,
    media_type: str,
    accumulate_time: bool,
) -> Tuple[List[dict], List[str]]:
    used_clip_ids = set()
    storyboard_scenes = []
    current_time = 0.0
    providers_used = set()

    for sc in scenes:
        q = sc.get("query", "business technology")
        dur = float(sc.get("duration", 4.0))
        text = sc.get("text", f"Escena {sc.get('scene', 1)}")

        candidates = []
        try:
            search_res = _call(
                "search_broll_media", search_broll_media,
                q, provider=provider, media_type=media_type, count=clips_per_scene,
            )
            candidates = search_res.get("items") or []
            if search_res.get("provider_used"):
                providers_used.add(search_res["provider_used"])
        except Exception as e:
            logger.warning("Error fetching B-roll candidates for query '%s': %s", q, e)

        selected_clip = None
        for cand in candidates:
            if cand["id"] not in used_clip_ids:
                selected_clip = cand
                used_clip_ids.add(cand["id"])
                break

        if not selected_clip and candidates:
            selected_clip = candidates[0]

        if accumulate_time:
            start_t = round(current_time, 2)
            end_t = round(current_time + dur, 2)
            current_time = end_t
        else:
            start_t = float(sc.get("start_time", 0.0))
            end_t = float(sc.get("end_time", start_t + dur))

        storyboard_scenes.append({
            "scene": sc.get("scene", len(storyboard_scenes) + 1),
            "start_time": start_t,
            "end_time": end_t,
            "duration": dur,
            "text": text,
            "query": q,
            "selected_clip": selected_clip,
            "candidates": candidates,
        })

    return storyboard_scenes, sorted(providers_used)


def plan_and_fetch_broll_storyboard(
    script_text: str,
    total_duration: float,
    user_keywords: Optional[List[str]] = None,
    clips_per_scene: int = 4,
    provider: str = "auto",
    media_type: str = "all",
) -> dict:
    """
    Plans scenes and fetches candidate vertical clips or photos across enabled providers.
    Ensures every scene gets a unique default item when possible.
    """
    scenes = _call("plan_broll_scenes", plan_broll_scenes, script_text, total_duration, user_keywords)
    storyboard_scenes, providers_used = _populate_storyboard_scenes(
        scenes, clips_per_scene=clips_per_scene, provider=provider, media_type=media_type, accumulate_time=True,
    )
    return {
        "ok": True,
        "total_duration": total_duration,
        "scene_count": len(storyboard_scenes),
        "providers_used": providers_used,
        "scenes": storyboard_scenes,
    }


def plan_broll_from_transcript(
    cues: List[dict],
    total_duration: float,
    mode: str = "cutaways",
    user_keywords: Optional[List[str]] = None,
    language: str = "es",
) -> List[dict]:
    """
    Planifica escenas de B-Roll directamente desde la transcripción de habla de un video existente.
    """
    total_duration = max(3.0, float(total_duration or 15.0))
    transcript = " ".join([c.get("Text", "").strip() for c in cues if c.get("Text", "").strip()]).strip()
    if not transcript:
        transcript = "video corporativo tecnologia negocios"

    if mode == "full":
        return _call("plan_broll_scenes", plan_broll_scenes, transcript, total_duration, user_keywords)

    if total_duration < 10.0:
        num_cutaways = 1
    elif total_duration < 22.0:
        num_cutaways = 2
    elif total_duration < 45.0:
        num_cutaways = 3
    elif total_duration < 75.0:
        num_cutaways = 4
    else:
        num_cutaways = 5

    try:
        import gemini_engine as ge
        if ge.is_configured():
            cues_summary = []
            for c in cues:
                st = float(c.get("Start", 0.0))
                en = float(c.get("End", 0.0))
                txt = str(c.get("Text", "")).strip()
                if txt:
                    cues_summary.append(f"[{st:.1f}s - {en:.1f}s]: {txt}")
            cues_sample = "\n".join(cues_summary[:35])

            user_kw_hint = f" Temática deseada: {', '.join(user_keywords)}." if user_keywords else ""

            prompt = prompts.render(
                "broll_plan_cutaways",
                total_duration=f"{total_duration:.1f}",
                user_kw_hint=user_kw_hint,
                cues_sample=cues_sample,
                num_cutaways=num_cutaways,
                max_end=f"{total_duration - 0.5:.1f}",
            )
            raw = ge.generate_text_with_fallback(prompt)
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
            scenes = json.loads(raw)
            if isinstance(scenes, list) and len(scenes) >= 1:
                valid_scenes = []
                for idx, s in enumerate(scenes):
                    st = max(1.0, float(s.get("start_time", 3.0)))
                    dur = max(2.0, min(6.0, float(s.get("duration", 3.5))))
                    en = min(total_duration - 0.2, st + dur)
                    dur = round(en - st, 2)
                    if dur >= 1.5 and st < en:
                        valid_scenes.append({
                            "scene": idx + 1,
                            "start_time": round(st, 2),
                            "end_time": round(en, 2),
                            "duration": dur,
                            "text": str(s.get("text") or f"Cutaway {idx + 1}").strip(),
                            "query": str(s.get("query") or "business technology").strip(),
                        })
                if valid_scenes:
                    return valid_scenes
    except Exception as e:
        logger.warning("Gemini cutaway planning fallback: %s", e)

    window_start = 3.2 if total_duration > 8.0 else 1.0
    window_end = max(window_start + 3.0, total_duration - 1.5)
    available_time = window_end - window_start
    slot_len = available_time / max(1, num_cutaways)
    cutaway_dur = min(4.0, max(2.5, slot_len * 0.55))

    scenes = []
    kw_options = [
        "modern business office laptop",
        "creative entrepreneur working",
        "financial chart growth analytics",
        "technology smartphone apps hands",
        "team brainstorming modern office",
        "urban city sunset walking",
    ]

    for i in range(num_cutaways):
        st = round(window_start + (i * slot_len) + (slot_len - cutaway_dur) * 0.5, 2)
        en = round(min(window_end, st + cutaway_dur), 2)
        dur = round(en - st, 2)

        matched_texts = []
        for c in cues:
            c_st = float(c.get("Start", 0.0))
            c_en = float(c.get("End", 0.0))
            if max(st, c_st) < min(en, c_en):
                txt = c.get("Text", "").strip()
                if txt:
                    matched_texts.append(txt)
        text_snippet = " ".join(matched_texts) if matched_texts else f"Escena {i + 1}"

        query = kw_options[i % len(kw_options)]
        if user_keywords:
            query = f"{user_keywords[i % len(user_keywords)]} modern vertical"

        scenes.append({
            "scene": i + 1,
            "start_time": st,
            "end_time": en,
            "duration": dur,
            "text": text_snippet[:90] + ("..." if len(text_snippet) > 90 else ""),
            "query": query,
        })

    return scenes


def plan_and_fetch_broll_from_video(
    cues: List[dict],
    total_duration: float,
    mode: str = "cutaways",
    user_keywords: Optional[List[str]] = None,
    language: str = "es",
    clips_per_scene: int = 4,
    provider: str = "auto",
    media_type: str = "all",
) -> dict:
    """
    Planifica escenas de B-Roll a partir del habla del video y busca recursos candidatos
    en los proveedores configurados (Pixabay, Unsplash, Openverse, Gemini, Pexels).
    """
    scenes = _call("plan_broll_from_transcript", plan_broll_from_transcript, cues, total_duration, mode, user_keywords, language)
    storyboard_scenes, providers_used = _populate_storyboard_scenes(
        scenes, clips_per_scene=clips_per_scene, provider=provider, media_type=media_type, accumulate_time=False,
    )
    return {
        "ok": True,
        "mode": mode,
        "total_duration": total_duration,
        "scene_count": len(storyboard_scenes),
        "providers_used": providers_used,
        "scenes": storyboard_scenes,
    }
