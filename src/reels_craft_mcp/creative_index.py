"""Index of creative techniques: what each one shows, when the script asks for it and which of our tools makes it.

Distilled from the open source skills listed in ``docs/TECNICAS_CREATIVAS.md``; every entry keeps its sources. It is
searched, never read whole, so it costs the director a few lines instead of the full catalogue.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Sequence

from reels_craft_mcp.speech_align import normalize_text

INDEX = Path(__file__).resolve().parents[2] / "skills" / "reels-craft" / "references" / "indice-creativo.json"
COMMON = set("a al con cuando de del el en es esta este la las lo los o para por que se si sin su sus un una y "
             "an and are as at be for from has have if in is it its not of on or so that the this to we what with you your i".split())

# What a line is doing, in both languages: the same words are read in the script and in the index.
IDEAS = {
    "contraste": r"\b(but|instead|versus|vs|not \w+ but|rather than|isnt|dont|arent|no es|sino|en vez|contrast\w*|compar\w*|frente a|antes y despues|before|after|antes|despues|opuest\w*)\b",
    "lista": r"\b(list\w*|enumer\w*|reasons|things|ways|tips|razones|cosas|tres|three|five|cinco|top|items)\b",
    "proceso": r"\b(step\w*|pasos?|process\w*|proceso\w*|workflow|flujo\w*|first|then|finally|primero|luego|fases?|etapas?|how it works|como funciona)\b",
    "cifra": r"(\d|\b(percent|por ciento|porcentaje|metric\w*|cifras?|numer\w*|numbers?|estadistic\w*|datos?)\b)",
    "crecer": r"\b(gr[eo]w\w*|increas\w*|doubl\w*|crec\w*|aument\w*|subi\w*|sube|evolucion\w*|tendencia\w*)\b",
    "perder": r"\b(los[et]\w*|losing|vanish\w*|evaporat\w*|disappear\w*|break\w*|broke\w*|fail\w*|dies?|collapse\w*|pierd\w*|perd\w*|desaparec\w*|evapor\w*|romp\w*|fall[ao]\w*|caid\w*|discard\w*|descart\w*)\b",
    "error": r"\b(wrong|mistake\w*|myth|false|errors?|errores|mitos?|fals\w*|equivoc\w*|tach\w*|corrig\w*|desmient\w*)\b",
    "gancho": r"\b(nobody|secret\w*|stop|truth|nadie|secretos?|verdad|gancho|hook|curiosidad|sorpre\w*)\b",
    "dinero": r"\b(cost\w*|budget\w*|money|revenue|price\w*|sales|coste\w*|presupuest\w*|diner\w*|precio\w*|ingres\w*|ventas|financ\w*)\b",
    "software": r"\b(apps?|tools?|software|dashboards?|plugins?|herramientas?|interfaz|interfaces|pantallas?|plataformas?|saas)\b",
    "ia": r"\b(ai|ia|agents?|agentes?|prompts?|llm|automat\w*)\b",
    "tiempo": r"\b(hours?|days?|weeks?|minutes?|deadline|horas?|dias?|semanas?|minutos?|plazos?|cuenta regresiva|timeline|hitos?)\b",
    "exceso": r"\b(overload\w*|overwhelm\w*|too many|noise|every (new )?\w+|opinions?|signals?|satur\w*|exces\w*|demasiad\w*|ruido|opiniones|notificacion\w*|interrupc\w*)\b",
    "cambio": r"\b(becomes?|turn\w* into|transform\w*|convier\w*|transform\w*|metamorfosis|analog\w*|is like|es como)\b",
    "prueba": r"\b(study|studies|report\w*|according|news|quote\w*|estudio|informe|segun|noticias?|titulares?|citas?|testimoni\w*|fuentes?)\b",
    "lugar": r"\b(country|countries|city|world|global|pais\w*|ciudad\w*|mundo|mapas?|rutas?|ubicaci\w*|mexic\w*|spain|espana|colombia\w*|argentin\w*|chile|peru|bra[sz]il|ecuador|guatemala|united states|usa|estados unidos|canada|europ[ea]|latam|latin america|latinoamerica|africa|asia|china|india|japan|japon|germany|alemania|france|francia|italy|italia|uk)\b",
    "accion": r"\b(comment|follow|subscribe|download|link|comenta\w*|sig[ue]\w*|suscrib\w*|descarg\w*|cta|llamad[ao] a la accion)\b",
    "clave": r"\b(concept\w*|concepto\w*|palabra clave|idea central|you lack|key|signal|hunch)\b",
}


def ideas(text: str) -> set:
    plain = normalize_text(text).replace("'", "")
    return {name for name, pattern in IDEAS.items() if re.search(pattern, plain)}


@lru_cache(maxsize=1)
def load() -> List[Dict[str, Any]]:
    return json.loads(INDEX.read_text(encoding="utf-8"))["techniques"]


def _words(text: str) -> set:
    return {w[:6] for w in re.findall(r"\w+", normalize_text(text)) if len(w) > 2 and w not in COMMON or w.isdigit()}


@lru_cache(maxsize=None)
def _entry_ideas(name: str) -> frozenset:
    e = next(x for x in load() if x["tecnica"] == name)
    return frozenset(ideas(" . ".join([e["tecnica"], *e["cuando"], *e["senales"]])))


def score(entry: Dict[str, Any], query: str) -> float:
    asked, said = _words(query), f" {normalize_text(query)} "
    total = 0.0
    for signal in entry["senales"]:
        if f" {normalize_text(signal)} " in said:
            total += 4
        else:
            own = _words(signal)
            total += 1.5 * len(own & asked) / len(own) if own else 0
    total += 1.2 * len(_words(" ".join(entry["cuando"])) & asked)
    total += 0.8 * len(_words(f"{entry['tecnica']} {entry['que']}") & asked)
    total += 1.6 * len(ideas(query) & _entry_ideas(entry["tecnica"]))
    # Techniques the user has seen and approved win a close call; they never beat a clearly better match.
    return total * (0.7 + 0.15 * entry["valor"]) * (1.2 if entry.get("aprobada") else 1)


def search(query: str = "", category: str = "", tool: str = "", limit: int = 8, avoid: Sequence[str] = (), include_new: bool = False) -> Dict[str, Any]:
    """Best techniques for a line of the script or an idea; without a query, the map of the index."""
    entries = load()
    if not query.strip() and not category and not tool:
        groups: Dict[str, List[str]] = {}
        for e in entries:
            groups.setdefault(e["cat"], []).append(f"{e['tecnica']} [{e['hoy']}]")
        return {"ok": True, "total": len(entries), "categories": groups}
    skip = {normalize_text(a) for a in avoid}
    found = [e for e in entries if (include_new or e["hoy"] != "nuevo") and (not category or e["cat"] == category) and (not tool or e["con"].startswith(tool)) and normalize_text(e["tecnica"]) not in skip]
    if query.strip():
        ranked = sorted(((score(e, query), e) for e in found), key=lambda x: (-x[0], x[1]["tecnica"]))
        found = [e for s, e in ranked if s > 0]
    else:
        found = sorted(found, key=lambda e: (-e["valor"], e["tecnica"]))
    keep = ("tecnica", "cat", "que", "cuando", "con", "como", "hoy")
    return {"ok": True, "ideas": sorted(ideas(query)), "results": [{**{k: e[k] for k in keep}, "aprobada": bool(e.get("aprobada"))} for e in found[:max(1, min(int(limit), 30))]], "matches": len(found)}
