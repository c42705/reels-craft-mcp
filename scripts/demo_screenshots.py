#!/usr/bin/env python3
"""Rebuild the README screenshots with demo data only (no real keys, servers, people or SOC).

    python3 scripts/demo_screenshots.py            # writes docs/img/*.png
    python3 scripts/demo_screenshots.py --no-chat  # skips the chat picture (it asks the model one short answer)

Needs Google Chrome or Chromium and ffmpeg. The chat picture uses OpenCode with the key it already has stored; it costs
about one cent with the economical model.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "img"
PORT = 8799

DEMO_ENV = """REELS_USER_NAME=Ana
REELS_OS=linux
OPENROUTER_API_KEY=demo-no-es-una-clave
SEAFILE_URL=https://seafile.ejemplo.com
SEAFILE_TOKEN=demo-no-es-un-token
SEAFILE_RAW_LIBRARY=Equipo
SEAFILE_RAW_PATH=/Videos grabados
SEAFILE_EXPORT_LIBRARY=Equipo
SEAFILE_EXPORT_ROOT=/REEL-IA-CRAFT
REELS_REVIEWER=antigravity
"""

PROJECTS = [  # folder, SOC, variant, title, plan status, has edit, has final, minutes ago
    ("soc_103", "SOC_103", "A", "El checkout que nadie termina", "draft", False, False, 5),
    ("soc_102", "SOC_102", "A", "Formularios que sí se llenan", "approved", True, False, 60),
    ("soc_101", "SOC_101", "A", "Onboarding que no asusta", "approved", True, True, 300),
    ("soc_101_b", "SOC_101", "B", "Onboarding: la versión de papel", "approved", True, True, 900),
]

TEAM = [
    {"soc": "SOC_104", "variants": {"A": {"user": "Luis", "state": "en_proceso", "stale": False}}},
    {"soc": "SOC_103", "variants": {"A": {"user": "Ana", "state": "borrador", "stale": False}}},
    {"soc": "SOC_102", "variants": {"A": {"user": "Ana", "state": "aprobado", "stale": False}}},
    {"soc": "SOC_101", "variants": {"A": {"user": "Ana", "state": "subido", "stale": False}, "B": {"user": "Marta", "state": "subido", "stale": False}}},
    {"soc": "SOC_099", "variants": {"A": {"user": "Pedro", "state": "en_proceso", "stale": True}}},
]

REPLY = """Este es el plan para **SOC_101 · Onboarding que no asusta**. Su mundo visual es la primera pantalla de una app: blanca, limpia, con el verde de la marca.

| Segundo | Qué se ve |
|---|---|
| 0–3 | «NO ASUSTES» se tacha en rojo y encima aparece «GUÍA» |
| 3–9 | Escena 3D: tres pantallas de bienvenida que se apilan cuando las cuenta con la mano |
| 9–15 | Video de stock: alguien abre una app por primera vez |
| 15–22 | Lista que se marca sola: «Un paso», «Un logro», «Una razón» |

Todos los textos quedan editables en EffectCraft. Este es el borrador en movimiento:

data/outputs/soc_101/09_review/borrador.mp4

¿Apruebas este plan del SOC_101 para construir la versión editable?"""


def chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(name):
            return name
    sys.exit("Hace falta Google Chrome o Chromium")


def fake_video(path: Path, label: str, seconds: int = 4) -> None:
    """A made-up reel frame on the video's topic (a welcome screen), so the picture shows what a draft looks like."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bold = subprocess.run(["fc-match", "-f", "%{file}", "Inter:bold"], capture_output=True, text=True).stdout.strip()
    reg = subprocess.run(["fc-match", "-f", "%{file}", "Inter"], capture_output=True, text=True).stdout.strip()

    def text(t, size, color, y, font=bold, x="(w-text_w)/2"):
        return f"drawtext=fontfile='{font}':text='{t}':fontcolor={color}:fontsize={size}:x={x}:y={y}"

    layers = [
        "drawbox=x=0:y=0:w=iw:h=ih:color=0x0F1B2D:t=fill",
        text("NO ASUSTES", 40, "0xFF6B6B", 70), "drawbox=x=78:y=92:w=204:h=5:color=0xFF6B6B:t=fill",
        text("GUÍA", 74, "0xB2DD4C", 120),
        "drawbox=x=60:y=240:w=240:h=330:color=0xF4F6FA:t=fill",
        text("Bienvenida", 26, "0x0F1B2D", 266),
        "drawbox=x=84:y=318:w=192:h=34:color=0xE3E8F0:t=fill", text("1  Un paso", 18, "0x0F1B2D", 326, reg, "96"),
        "drawbox=x=84:y=362:w=192:h=34:color=0xE3E8F0:t=fill", text("2  Un logro", 18, "0x0F1B2D", 370, reg, "96"),
        "drawbox=x=84:y=406:w=192:h=34:color=0xE3E8F0:t=fill", text("3  Una razón", 18, "0x0F1B2D", 414, reg, "96"),
        "drawbox=x=84:y=490:w=192:h=46:color=0xB2DD4C:t=fill", text("Empezar", 22, "0x10200A", 502),
        text(label.upper(), 16, "0x9FB0C8", 600, reg),
    ]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0F1B2D:s=360x640:d={seconds}:r=15",
                    "-vf", ",".join(layers), "-pix_fmt", "yuv420p", str(path)], check=True)


def make_data(root: Path) -> None:
    (root / ".env").write_text(DEMO_ENV, encoding="utf-8")
    (root / "team.json").write_text(json.dumps(TEAM, ensure_ascii=False), encoding="utf-8")
    now = time.time()
    for folder, soc, letter, title, status, edit, final, ago in PROJECTS:
        p = root / "data" / "outputs" / folder
        manifest = {"editPlan": {"title": title, "status": status}, "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - ago * 60)),
                    "exports": {}}
        if edit:
            manifest["edit"] = {"fcproj": "07_edit/demo.fcproj"}
            manifest["exports"]["preview"] = "08_exports/preview_v001.mp4"
            fake_video(p / "08_exports" / "preview_v001.mp4", "Vista previa")
        if final:
            manifest["exports"]["final"] = "08_exports/final_v001.mp4"
            fake_video(p / "08_exports" / "final_v001.mp4", "Final")
        fake_video(p / "09_review" / "borrador.mp4", "Borrador")
        p.mkdir(parents=True, exist_ok=True)
        (p / "edit_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        (p / "studio.json").write_text(json.dumps({"soc": soc, "variant": letter, "folder": f"/REEL-IA-CRAFT/{soc}/{letter}", "user": "Ana"}), encoding="utf-8")


def shot(name: str, path: str, height: int = 900, budget: int = 7000) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size=1280,{height}", f"--virtual-time-budget={budget}",
                    f"--screenshot={OUT / name}", f"http://127.0.0.1:{PORT}/{path}"], capture_output=True, timeout=120)
    print("  ", OUT / name)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-chat", action="store_true")
    args = ap.parse_args()
    root = Path(tempfile.mkdtemp(prefix="reels-demo-"))
    make_data(root)
    os.environ.update(REELS_ENV_FILE=str(root / ".env"), REELS_STUDIO_DATA=str(root / "data"), REELS_STUDIO_DIR=str(root / "studio"),
                      REELS_STUDIO_DEMO_TEAM=str(root / "team.json"))
    for extra in (REPO / "src", REPO / "src" / "reels_craft_mcp", REPO / "src" / "reels_craft_mcp" / "migrated"):
        sys.path.insert(0, str(extra))
    from http.server import ThreadingHTTPServer

    from reels_craft_mcp.studio import server
    from reels_craft_mcp.studio.agent import AGENT

    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        steps = {"setup?paso=1": ("01-sistema.png", 900), "setup?paso=2": ("02-equipo.png", 1150), "setup?paso=4": ("03-modelo.png", 1000),
                 "setup?paso=6": ("04-revisor.png", 1000), "setup?paso=8": ("05-seafile.png", 1250), "setup?paso=9": ("06-listo.png", 1000)}
        for path, (name, h) in steps.items():
            shot(name, path, h)
        if not args.no_chat:
            # The chat uses the key OpenCode already has stored (not the demo one) and no reviewer, to start quickly.
            env = (root / ".env").read_text(encoding="utf-8").replace("OPENROUTER_API_KEY=demo-no-es-una-clave\n", "")
            (root / ".env").write_text(env.replace("REELS_REVIEWER=antigravity", "REELS_REVIEWER=ninguno"), encoding="utf-8")
            s = AGENT.new_session("SOC_101 A", "data/outputs/soc_101")
            AGENT.call("POST", f"/session/{s['id']}/message", {
                "parts": [{"type": "text", "text": "¿Cómo va el plan del SOC_101? Enséñame el borrador."}],
                "system": "Esto es una demostración para una captura de pantalla. No uses herramientas. Responde exactamente con este texto, sin cambiar nada:\n\n" + REPLY,
            }, timeout=600)
            shot("07-estudio.png", f"studio?sinvivo&chat={s['id']}", 1320, 20000)
    finally:
        httpd.shutdown()
        AGENT.stop()
        shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
