"""Pure QA check functions for reel quality validation (M2)."""

from __future__ import annotations

from typing import Any


def _is_finite_num(v: Any) -> bool:
    """True only for int/float values that are not NaN or infinite."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v == v and v not in (float("inf"), float("-inf"))
    return False


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def check_caption_coverage(
    words: list[dict[str, Any]], pages: list[dict[str, Any]]
) -> dict[str, Any]:
    """Verify 100 % of input words appear in pages, in order, exactly once."""
    all_page_words: list[dict[str, Any]] = []
    for p in pages:
        all_page_words.extend(p.get("words", []))

    if len(all_page_words) != len(words):
        return {
            "id": "caption_coverage",
            "ok": False,
            "detail": f"Cobertura incompleta: {len(all_page_words)}/{len(words)} palabras.",
        }

    for i, (w, pw) in enumerate(zip(words, all_page_words)):
        if w != pw:
            return {
                "id": "caption_coverage",
                "ok": False,
                "detail": (
                    f"Palabra {i} no coincide: "
                    f"esperada {w.get('word')!r}, encontrada {pw.get('word')!r}."
                ),
            }

    return {"id": "caption_coverage", "ok": True, "detail": "Cobertura 100 %."}


def check_pauses(
    words: list[dict[str, Any]],
    max_gap: float = 0.35,
    intentional: tuple[tuple[float, float], ...] = (),
) -> dict[str, Any]:
    """Flag inter-word gaps exceeding *max_gap* (except *intentional* ranges)."""
    violations: list[str] = []
    for i in range(len(words) - 1):
        gap = words[i + 1]["start"] - words[i]["end"]
        if gap > max_gap:
            gap_mid = words[i]["end"] + gap / 2
            if not any(r[0] <= gap_mid <= r[1] for r in intentional):
                violations.append(
                    f"{gap:.2f}s entre '{words[i]['word']}' y '{words[i + 1]['word']}'"
                )

    if violations:
        return {
            "id": "pauses",
            "ok": False,
            "detail": f"Pausas excesivas: {', '.join(violations[:5])}.",
        }
    return {"id": "pauses", "ok": True, "detail": "Pausas dentro del límite."}


def check_visual_change(
    change_times: list[float],
    duration: float,
    max_static: float = 5.0,
    first_by: float = 2.0,
) -> dict[str, Any]:
    """Verify visual changes happen frequently enough."""
    if not _is_finite_num(duration) or duration <= 0:
        return {"id": "visual_change", "ok": False, "detail": "Duración inválida."}

    if not change_times:
        return {
            "id": "visual_change",
            "ok": False,
            "detail": "No hay cambios visuales registrados.",
        }

    if change_times[0] > first_by:
        return {
            "id": "visual_change",
            "ok": False,
            "detail": (
                f"Primer cambio visual a los {change_times[0]:.1f}s "
                f"(máximo {first_by:.1f}s)."
            ),
        }

    gaps: list[str] = []
    for i in range(len(change_times) - 1):
        gap = change_times[i + 1] - change_times[i]
        if gap > max_static:
            gaps.append(f"{gap:.1f}s entre cambios {i} y {i + 1}")

    last_gap = duration - change_times[-1]
    if last_gap > max_static:
        gaps.append(f"{last_gap:.1f}s tras el último cambio")

    if gaps:
        return {
            "id": "visual_change",
            "ok": False,
            "detail": f"Intervalos sin cambio visual: {', '.join(gaps)}.",
        }

    return {"id": "visual_change", "ok": True, "detail": "Ritmo visual adecuado."}


def check_safe_zones(boxes: list[dict[str, Any]]) -> dict[str, Any]:
    """Check that every box respects safe zones (delegates to :mod:`safe_zones`)."""
    from reels_craft_mcp.safe_zones import violations

    issues: list[str] = []
    for box in boxes:
        box_id = box.get("id", "?")
        bbox = box.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            issues.append(f"{box_id}: bbox inválido.")
            continue
        try:
            bbox_tuple = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
        except (TypeError, ValueError):
            issues.append(f"{box_id}: bbox con valores no numéricos.")
            continue
        for v in violations(bbox_tuple):
            issues.append(f"{box_id}: invade {v['zone']} ({v['overlapPx']}).")

    if issues:
        return {"id": "safe_zones", "ok": False, "detail": "; ".join(issues)}
    return {"id": "safe_zones", "ok": True, "detail": "Sin colisiones con safe zones."}


def check_loudness(lufs: Any, true_peak: Any) -> dict[str, Any]:
    """Check integrated LUFS (-14 ± 1) and true peak (≤ -1.0 dBTP)."""
    if not _is_finite_num(lufs):
        return {"id": "loudness", "ok": False, "detail": "LUFS no disponible (NaN/None)."}
    if not _is_finite_num(true_peak):
        return {"id": "loudness", "ok": False, "detail": "True peak no disponible (NaN/None)."}

    lv = float(lufs)
    tv = float(true_peak)
    problems: list[str] = []

    if not (-15.0 <= lv <= -13.0):
        problems.append(f"LUFS={lv:.1f} (objetivo -14 ± 1)")
    if tv > -1.0:
        problems.append(f"True peak={tv:.1f} dBTP (máximo -1.0)")

    if problems:
        return {"id": "loudness", "ok": False, "detail": "; ".join(problems)}
    return {"id": "loudness", "ok": True, "detail": f"LUFS={lv:.1f}, TP={tv:.1f}."}


def check_duration(duration: Any, target: Any) -> dict[str, Any]:
    """Check that *duration* falls within *target* ``[min, max]``."""
    if not _is_finite_num(duration):
        return {"id": "duration", "ok": False, "detail": "Duración no disponible (NaN/None)."}
    if not isinstance(target, (list, tuple)) or len(target) != 2:
        return {"id": "duration", "ok": False, "detail": "Objetivo de duración inválido."}
    if not _is_finite_num(target[0]) or not _is_finite_num(target[1]):
        return {"id": "duration", "ok": False, "detail": "Objetivo con valores NaN/None."}

    dur = float(duration)
    tmin, tmax = float(target[0]), float(target[1])

    if tmin <= dur <= tmax:
        return {
            "id": "duration",
            "ok": True,
            "detail": f"Duración {dur:.1f}s dentro de [{tmin:.0f}, {tmax:.0f}].",
        }
    return {
        "id": "duration",
        "ok": False,
        "detail": f"Duración {dur:.1f}s fuera de [{tmin:.0f}, {tmax:.0f}].",
    }
