"""Creative-direction records: validation, similarity and sibling-project scan.

The AI agent reads the transcript and, per beat, decides which visual resource
tells that idea best. 3D is one resource among several and is never the default.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Collection

RESOURCES = ("3d", "infographic", "broll", "kinetic_type", "presenter")

# The institutional green is common to every video, so it must not count when
# comparing two creatives for repetition.
_GREEN = "#B2DD4C"
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_WORD_RE = re.compile(r"[a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00fc0-9]+")


def validate_creative(creative: Any, beat_ids: Collection[str]) -> list[str]:
    """Validate a creative record against the plan's beat ids, returning Spanish errors.

    Never raises on malformed input: every failure becomes a readable message.
    """
    if not isinstance(creative, dict):
        return ["El campo 'creative' debe ser un diccionario."]

    errors: list[str] = []
    try:
        ids = list(beat_ids)
    except TypeError:
        ids = []

    concept = creative.get("concept")
    if not isinstance(concept, dict):
        errors.append("'creative.concept' debe ser un objeto con title, metaphor y why.")
    else:
        if not isinstance(concept.get("title"), str) or not concept["title"].strip():
            errors.append("'creative.concept.title' no puede estar vacío.")
        if not isinstance(concept.get("why"), str) or not concept["why"].strip():
            errors.append("'creative.concept.why' no puede estar vacío.")
        if concept.get("metaphor") is not None and not isinstance(concept.get("metaphor"), str):
            errors.append("'creative.concept.metaphor' debe ser un texto.")

    palette = creative.get("palette")
    if not isinstance(palette, list):
        errors.append("'creative.palette' debe ser una lista de colores #RRGGBB.")
    else:
        for i, c in enumerate(palette):
            if not isinstance(c, str) or not _HEX_RE.match(c.strip()):
                errors.append(f"'creative.palette[{i}]' debe ser un color #RRGGBB válido.")

    alternatives = creative.get("alternatives")
    alt_without_3d = False
    if not isinstance(alternatives, list) or len(alternatives) == 0:
        errors.append("'creative.alternatives' debe contener al menos una alternativa.")
    else:
        for i, alt in enumerate(alternatives):
            if not isinstance(alt, dict):
                errors.append(f"Alternativa {i}: no es un diccionario.")
                continue
            if not isinstance(alt.get("title"), str) or not alt["title"].strip():
                errors.append(f"Alternativa {i}: 'title' no puede estar vacío.")
            if not isinstance(alt.get("uses3d"), bool):
                errors.append(f"Alternativa {i}: 'uses3d' debe ser true o false.")
            elif not alt["uses3d"]:
                alt_without_3d = True
            if not isinstance(alt.get("whyNot"), str) or not alt["whyNot"].strip():
                errors.append(f"Alternativa {i}: 'whyNot' no puede estar vacío.")

    beats = creative.get("beats")
    chosen_uses_3d = False
    if not isinstance(beats, list):
        errors.append("'creative.beats' debe ser una lista de decisiones por beat.")
    else:
        seen: set[str] = set()
        for i, b in enumerate(beats):
            if not isinstance(b, dict):
                errors.append(f"Beat creativo {i}: no es un diccionario.")
                continue
            bid = b.get("beatId")
            label = str(bid) if isinstance(bid, str) else f"{i}"
            if not isinstance(bid, str) or bid not in set(ids):
                errors.append(f"Beat creativo {label}: beatId {bid!r} no existe en el plan.")
            elif bid in seen:
                errors.append(f"Beat creativo {label}: beatId {bid!r} duplicado.")
            else:
                seen.add(bid)
            resource = b.get("resource")
            if not isinstance(resource, str) or resource not in RESOURCES:
                errors.append(
                    f"Beat creativo {label}: 'resource' debe ser uno de {', '.join(RESOURCES)}."
                )
            elif resource == "3d":
                chosen_uses_3d = True
            if not isinstance(b.get("why"), str) or not b["why"].strip():
                errors.append(f"Beat creativo {label}: 'why' no puede estar vacío.")

        for bid in ids:
            if bid not in seen:
                errors.append(f"Falta la decisión creativa para el beat {bid!r}.")

    if chosen_uses_3d and not alt_without_3d:
        errors.append(
            "El 3D no puede ser el único recurso del video: añade al menos una "
            "alternativa sin 3D (uses3d: false)."
        )

    return errors


# ---------------------------------------------------------------------------
# Similarity (pure, deterministic, no dependencies)
# ---------------------------------------------------------------------------

def _resources(c: Any) -> list[str]:
    beats = c.get("beats") if isinstance(c, dict) else None
    if not isinstance(beats, list):
        return []
    return [b["resource"] for b in beats if isinstance(b, dict) and isinstance(b.get("resource"), str)]


def _palette(c: Any) -> set[str]:
    palette = c.get("palette") if isinstance(c, dict) else None
    if not isinstance(palette, list):
        return set()
    return {
        str(x).strip().upper()
        for x in palette
        if isinstance(x, str) and x.strip() and x.strip().upper() != _GREEN
    }


def _metaphor_words(c: Any) -> set[str]:
    concept = c.get("concept") if isinstance(c, dict) else None
    met = concept.get("metaphor") if isinstance(concept, dict) else None
    if not isinstance(met, str):
        return set()
    return set(_WORD_RE.findall(met.lower()))


def _jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def _levenshtein(a: list, b: list) -> int:
    n, m = len(a), len(b)
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        for j in range(1, m + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[m]


def _seq_similarity(a: list, b: list) -> float:
    if not a and not b:
        return 1.0
    return 1.0 - _levenshtein(a, b) / max(len(a), len(b))


def similarity(creative: Any, other: Any) -> float:
    """Deterministic similarity in [0, 1] between two creative records.

    Combines the sequence of per-beat resources, the palette (ignoring the
    institutional green common to every video) and the metaphor's words.
    """
    a = creative if isinstance(creative, dict) else {}
    b = other if isinstance(other, dict) else {}
    return (
        _seq_similarity(_resources(a), _resources(b))
        + _jaccard(_palette(a), _palette(b))
        + _jaccard(_metaphor_words(a), _metaphor_words(b))
    ) / 3.0


def similar_projects(creative: Any, project_dir: str | Path, threshold: float = 0.7) -> list[dict]:
    """Scan sibling project folders for creatives similar to *creative*.

    Reads each sibling's ``edit_manifest.json`` and uses ``editPlan.creative`` when
    present. Unreadable files and the project itself are skipped.
    """
    root = Path(project_dir).expanduser().resolve()
    results: list[dict] = []
    if not root.is_dir():
        return results
    for sibling in root.parent.iterdir():
        if not sibling.is_dir() or sibling.resolve() == root:
            continue
        try:
            manifest = json.loads((sibling / "edit_manifest.json").read_text(encoding="utf-8"))
        except Exception:
            continue
        plan = manifest.get("editPlan") if isinstance(manifest, dict) else None
        other = plan.get("creative") if isinstance(plan, dict) else None
        if not isinstance(other, dict):
            continue
        score = similarity(creative, other)
        if score >= threshold:
            results.append({"project": sibling.name, "score": round(score, 4)})
    results.sort(key=lambda r: r["score"], reverse=True)
    return results


# ---------------------------------------------------------------------------
# Choice of techniques: the written rule, checked
# ---------------------------------------------------------------------------

MAX_FULL_SCREEN = 2  # full-screen techniques in a row before the presenter is seen whole again


def techniques_used(plan: Any) -> list[tuple[str, str]]:
    """(beat id, "family:technique") for each beat of the plan that uses one."""
    out = []
    for beat in (plan.get("beats") if isinstance(plan, dict) else None) or []:
        graphic = beat.get("graphic") if isinstance(beat, dict) else None
        if isinstance(graphic, dict) and graphic.get("template") in ("creative", "presenter"):
            name = (graphic.get("params") or {}).get("technique")
            if name:
                out.append((str(beat.get("id")), f"{graphic['template']}:{name}"))
    return out


def review_techniques(plan: dict, project_dir: str | Path) -> tuple[list[str], list[str]]:
    """(blocking, advice) about the techniques chosen for a plan, in Spanish."""
    used = techniques_used(plan)
    creative = plan.get("creative")
    records = creative.get("beats") if isinstance(creative, dict) else None
    reasons = {b.get("beatId") for b in records or [] if isinstance(b, dict) and str(b.get("why") or "").strip()}
    unexplained = [f"{bid} ({name})" for bid, name in used if name.startswith("creative:") and bid not in reasons]
    unexplained += [f"{b.get('id')} (B-roll)" for b in plan.get("beats") or [] if b.get("broll") and b.get("id") not in reasons]
    blocking = [f"Falta explicar en creative.beats por qué esa técnica cuenta mejor la frase: {', '.join(unexplained)}"] if unexplained else []
    if isinstance(creative, dict) and not str((creative.get("concept") or {}).get("topic") or "").strip():
        blocking.append("Falta creative.concept.topic: de qué trata el video (su oficio o tema). Los efectos y el B-roll deben salir de ese tema")

    advice, beats_of = [], {}
    for bid, name in used:
        beats_of.setdefault(name, []).append(bid)
    for name, ids in beats_of.items():
        if len(ids) > (3 if name == "creative:hand_object" else 1):
            advice.append(f"{name} se repite en {', '.join(ids)}")

    from reels_craft_mcp.techniques import catalog

    covers = {f"creative:{n}" for n, mod in catalog().items() if not getattr(mod, "PERSON", False)}  # the others keep the presenter on screen
    full, run = {bid for bid, name in used if name in covers}, []
    if plan.get("mode") == "raw":
        for bid in [str(b.get("id")) for b in plan.get("beats") or []] + [""]:
            if bid in full:
                run.append(bid)
                continue
            if len(run) > MAX_FULL_SCREEN:
                advice.append(f"{', '.join(run)}: {len(run)} técnicas de pantalla completa seguidas sin ver a la persona entera")
            run = []

    root = Path(project_dir).expanduser().resolve()
    for sibling in sorted(root.parent.iterdir()) if root.is_dir() else []:
        if sibling.resolve() == root or not sibling.is_dir():
            continue
        try:
            manifest = json.loads((sibling / "edit_manifest.json").read_text(encoding="utf-8"))
            same = sorted(set(beats_of) & {name for _, name in techniques_used(manifest.get("editPlan"))})
        except (OSError, ValueError, AttributeError):
            continue
        if same:
            advice.append(f"El proyecto {sibling.name} ya usa {', '.join(same)}")
    return blocking, advice
