"""Edit-plan validation, hashing and the approval workflow (M2 gates)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Collection

from reels_craft_mcp.creative_direction import validate_creative
from reels_craft_mcp.scene3d import validate_spec

_VALID_INTENTS = frozenset(
    {"hook", "context", "point", "example", "number", "contrast", "payoff", "cta"}
)
_ID_RE = re.compile(r"^b\d{2}$")
_IGNORED_HASH_KEYS = frozenset({"approval", "status"})
# reframe: 9:16 crop following the face; fit: whole frame over a blurred background;
# auto: decide per segment from the YuNet face analysis (analyze_source).
FRAMINGS = ("auto", "reframe", "fit")
PACINGS = ("calmado", "medio", "rapido")


def _is_finite_num(v: Any) -> bool:
    """True only for int/float values that are not NaN or infinite."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v == v and v not in (float("inf"), float("-inf"))
    return False


def validate_scene(spec: Any) -> list[str]:
    """Problems of ``plan["scene3d"]``; its layers must match the reel frame by frame."""
    errors = validate_spec(spec)
    if not errors:
        for key, value in (("fps", 30), ("width", 1080), ("height", 1920)):
            if spec.get(key, value) != value:
                errors.append(f'"{key}" debe ser {value} (o quítalo): la escena se monta sobre el reel.')
    return errors


def validate_plan(plan: Any, templates: Collection[str]) -> list[str]:
    """Validate *plan* against the edit-plan schema, returning Spanish errors.

    Never raises on malformed input (wrong types, ``None``, NaN, missing keys):
    every failure becomes a readable message in the returned list.
    """
    errors: list[str] = []

    if not isinstance(plan, dict):
        return ["El plan debe ser un diccionario."]

    if not isinstance(plan.get("title"), str) or not plan["title"].strip():
        errors.append("Falta el título del plan (debe ser un texto no vacío).")

    mode = plan.get("mode")
    if mode not in ("raw", "text"):
        errors.append('El campo "mode" debe ser "raw" o "text".')

    if plan.get("style") not in ("educativo", "energico"):
        errors.append('El campo "style" debe ser "educativo" o "energico".')

    td = plan.get("targetDurationSec")
    if not isinstance(td, list) or len(td) != 2 or not all(_is_finite_num(v) for v in td):
        errors.append('"targetDurationSec" debe ser una lista [mín, máx] con números válidos.')
    elif td[0] >= td[1]:
        errors.append('"targetDurationSec": el mínimo debe ser menor que el máximo.')

    hv = plan.get("hookVariants")
    if not isinstance(hv, list) or not all(isinstance(v, str) for v in hv):
        errors.append('"hookVariants" debe ser una lista de textos.')
    elif not 3 <= len(hv) <= 5:
        errors.append('Debe haber entre 3 y 5 "hookVariants".')

    # Optional creative direction: how the source is framed and the video's own personality.
    if plan.get("framing") not in (None, *FRAMINGS):
        errors.append(f'"framing" debe ser uno de {", ".join(FRAMINGS)}.')
    pers = plan.get("personality")
    if pers is not None:
        if not isinstance(pers, dict):
            errors.append('"personality" debe ser un objeto (tone, pacing, punchIns, captionStyle, notes).')
        else:
            if pers.get("pacing") not in (None, *PACINGS):
                errors.append(f'"personality.pacing" debe ser uno de {", ".join(PACINGS)}.')
            if "punchIns" in pers and not isinstance(pers["punchIns"], bool):
                errors.append('"personality.punchIns" debe ser true o false.')

    beats = plan.get("beats")
    if not isinstance(beats, list) or len(beats) == 0:
        errors.append("El plan debe tener al menos un beat.")
        return errors

    ids_seen: set[str] = set()
    has_times = False
    prev_end: float | None = None

    for i, beat in enumerate(beats):
        if not isinstance(beat, dict):
            errors.append(f"Beat {i}: no es un diccionario.")
            continue

        bid = beat.get("id")
        if not isinstance(bid, str) or not _ID_RE.match(bid):
            errors.append(f"Beat {i}: id inválido (formato esperado b01, b02, …).")
            bid = f"<beat {i}>"
        elif bid in ids_seen:
            errors.append(f"Beat {i}: id {bid!r} duplicado.")
        else:
            ids_seen.add(bid)

        intent = beat.get("intent")
        if not isinstance(intent, str) or intent not in _VALID_INTENTS:
            errors.append(f"Beat {bid}: intent inválido ({intent!r}).")
        if i == 0 and intent != "hook":
            errors.append(f"Beat {bid}: el primer beat debe ser el hook.")

        start = beat.get("start")
        end = beat.get("end")
        has_start = _is_finite_num(start)
        has_end = _is_finite_num(end)

        if has_start and has_end:
            has_times = True
            if end <= start:
                errors.append(f"Beat {bid}: end debe ser mayor que start.")
            elif prev_end is not None and start < prev_end:
                errors.append(
                    f"Beat {bid}: se solapa con el beat anterior "
                    f"(empieza en {start}, el anterior termina en {prev_end})."
                )
            prev_end = end if prev_end is None else max(prev_end, end)
        elif mode == "raw":
            errors.append(f"Beat {bid}: falta start/end (obligatorio en modo raw).")

        if mode == "text":
            txt = beat.get("text")
            if not isinstance(txt, str) or not txt.strip():
                errors.append(f"Beat {bid}: el texto narrativo no puede estar vacío.")

        broll = beat.get("broll")
        if broll is not None and not (isinstance(broll, dict) and isinstance(broll.get("path"), str) and broll["path"].strip()):
            errors.append(f'Beat {bid}: "broll" debe ser null o {{"path": ruta}}.')

        graphic = beat.get("graphic")
        if graphic is not None and not isinstance(graphic, dict):
            errors.append(f'Beat {bid}: "graphic" debe ser null o un objeto con "template" y "params".')
        elif isinstance(graphic, dict):
            if not isinstance(graphic.get("params", {}), dict):
                errors.append(f'Beat {bid}: "params" del gráfico debe ser un objeto.')
            for key in ("start", "end"):
                if key in graphic and not _is_finite_num(graphic[key]):
                    errors.append(f'Beat {bid}: "{key}" del gráfico debe ser un número; omítelo para usar todo el beat.')
            g_template = graphic.get("template")
            if not isinstance(g_template, str) or g_template not in templates:
                errors.append(f"Beat {bid}: plantilla gráfica desconocida ({g_template!r}).")
            g_start = graphic.get("start")
            g_end = graphic.get("end")
            if _is_finite_num(g_start) and _is_finite_num(g_end) and g_end <= g_start:
                errors.append(f"Beat {bid}: el gráfico debe terminar después de empezar.")
            if _is_finite_num(g_start):
                if has_start and g_start < start:
                    errors.append(f"Beat {bid}: el gráfico empieza antes del beat.")
                if has_end and g_start > end:
                    errors.append(f"Beat {bid}: el gráfico empieza después del beat.")
            if _is_finite_num(g_end):
                if has_end and g_end > end:
                    errors.append(f"Beat {bid}: el gráfico termina después del beat.")
                if has_start and g_end < start:
                    errors.append(f"Beat {bid}: el gráfico termina antes del beat.")

    if has_times and isinstance(td, list) and len(td) == 2 and all(_is_finite_num(v) for v in td):
        first_start = beats[0].get("start")
        last_end = beats[-1].get("end")
        if _is_finite_num(first_start) and _is_finite_num(last_end):
            total = last_end - first_start
            if not (td[0] <= total <= td[1]):
                errors.append(
                    f"La duración total ({total:.1f}s) queda fuera del objetivo "
                    f"({td[0]:.0f}–{td[1]:.0f}s)."
                )

    # Optional creative direction: per-beat resource decisions from the transcript.
    if plan.get("creative") is not None:
        beat_ids = [b.get("id") for b in beats if isinstance(b, dict) and isinstance(b.get("id"), str)]
        errors.extend(validate_creative(plan["creative"], beat_ids))
    if plan.get("scene3d") is not None:
        errors.extend(f"scene3d: {e}" for e in validate_scene(plan["scene3d"]))

    return errors


def plan_hash(plan: dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON, ignoring ``approval`` and ``status``."""
    filtered = {k: v for k, v in plan.items() if k not in _IGNORED_HASH_KEYS}
    canonical = json.dumps(filtered, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def approve(plan: dict[str, Any], approved_by: str) -> dict[str, Any]:
    """Return a new plan dict marked as approved (input is not mutated)."""
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise ValueError("approved_by no puede estar vacío.")
    now = datetime.now(timezone.utc).isoformat()
    return {
        **plan,
        "status": "approved",
        "approval": {"by": approved_by.strip(), "at": now, "hash": plan_hash(plan)},
    }


def is_approved(plan: dict[str, Any]) -> bool:
    """True only when status is 'approved' and the stored hash still matches."""
    if not isinstance(plan, dict) or plan.get("status") != "approved":
        return False
    approval = plan.get("approval")
    if not isinstance(approval, dict):
        return False
    return approval.get("hash") == plan_hash(plan)


def require_approved(plan: dict[str, Any]) -> None:
    """Raise :class:`PermissionError` (Spanish) unless the plan is approved."""
    if not is_approved(plan):
        raise PermissionError(
            "El plan no está aprobado. Apruebe primero el plan y vuelva a intentarlo."
        )
