#!/usr/bin/env python3
"""Refresh docs/PENDIENTES_TECNICAS.md and the creative index from the techniques that exist.

    python3 scripts/update_technique_list.py data/outputs/_pruebas/medidas.json
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reels_craft_mcp import techniques  # noqa: E402

# number in the list -> techniques that cover it
COVERS = {1: "system", 2: "editorial", 3: "screenshot", 4: "cursor_demo", 5: "world_map globe", 6: "chart", 7: "code_editor prompt", 8: "ui_morph", 9: "flow", 10: "pip_demo",
          11: "browser", 12: "terminal", 13: "bar_race", 14: "chat", 15: "document", 16: "whiteboard", 17: "push_transition", 18: "screenshot", 19: "cta_button", 20: "screen_follow",
          21: "tier_list", 22: "finance", 23: "beat_montage", 24: "text_decode", 25: "logo_draw", 26: "exploded", 27: "particles", 28: "hud", 29: "official_card", 30: "math_plot",
          31: "metric_morph", 32: "tracked_labels", 33: "pictogram", 34: "cinema", 35: "evidence_board", 36: "receipt", 37: "kinetic_type", 38: "tree", 39: "bento", 40: "selective_color",
          41: "phrase_supports", 42: "process_time", 43: "antique_map", 44: "voice_wave", 45: "iso_sticker", 46: "distribution", 47: "genie", 48: "magnifier", 49: "matrix_rain", 50: "control_panel", 51: "player"}

PARTIAL = {23, 25, 32, 43}  # they work, with a limit that the plan must respect


def main() -> None:
    measures = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else {}
    doc, index_file = ROOT / "docs/PENDIENTES_TECNICAS.md", ROOT / "skills/reels-craft/references/indice-creativo.json"
    index, text = json.loads(index_file.read_text(encoding="utf-8")), doc.read_text(encoding="utf-8")
    built, done = techniques.catalog(), 0
    for number, names in COVERS.items():
        names = names.split()
        title = re.search(rf"^- \[[ x]\] \*\*{number}\. (.+?)\*\*", text, re.M)[1]
        if not all(n in built and (not measures or measures.get(n, {}).get("ok")) for n in names):
            continue
        done += 1
        took = [measures[n] for n in names if n in measures]
        note = f"  - Hecho: {', '.join(f'`{n}`' for n in names)}" + (f"; prueba de {took[0]['seconds']:g} s en {sum(m['total'] for m in took):.0f} s" if took else "") + "; queda editable por capas"
        limits = "; ".join(m["note"] for m in took if m.get("note"))
        note += f". Límite: {limits}" if limits else ""
        block = re.compile(rf"^- \[[ x]\] (\*\*{number}\. .*?)(?=^- \[|^## |\Z)", re.M | re.S)
        old = block.search(text)
        body = re.sub(r"^  - (Hecho|Qué hacer):.*\n?", "", old[1], flags=re.M).rstrip()
        text = text[:old.start()] + f"- [x] {body}\n{note}\n" + ("\n" if text[old.end():].startswith("## ") else "") + text[old.end():]
        for entry in index["techniques"]:
            if entry["tecnica"] == title:
                entry.update(con=f"creative:{names[0]}", hoy="parcial" if number in PARTIAL else "listo", como=" / ".join(f"{n}: {built[n].ABOUT}" for n in names) + (f". Límite: {limits}" if limits else ""))
    text = re.sub(r"^.*técnicas del índice creativo que.*$", f"51 técnicas del índice creativo que el motor no podía hacer: {done} hechas, {51 - done} pendientes.", text, count=1, flags=re.M)
    doc.write_text(text, encoding="utf-8")
    index_file.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{done} de 51")


if __name__ == "__main__":
    main()
