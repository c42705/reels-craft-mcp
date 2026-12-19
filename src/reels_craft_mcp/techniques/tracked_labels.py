"""Labels pinned to something real in the shot: they follow it as it moves."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from reels_craft_mcp.techniques.kit import H, INK, W, WHITE, Board

ABOUT = "etiquetas con línea guía ancladas a un punto real de la toma; lo siguen cuando se mueve"
WHEN = "señala algo que se ve: un objeto, una prenda, una parte de la escena. No sirve si una mano u otra cosa tapa el punto"
PERSON = True
FIELDS = {"labels[1-3]": {"text": "text:22", "detail?": "text:40", "at": "point", "on": "time", "side?": ("left", "right")}}
SAMPLE = {"labels": [{"text": "Glasses", "detail": "They follow the head", "at": [0.63, 0.25], "on": 1.0, "side": "right"}]}
REPO = Path(__file__).resolve().parents[3]


def cues(p: Dict[str, Any]) -> List[Tuple[float, str]]:
    return [(i["on"], "tarjeta") for i in p["labels"]]


def follow(video: Path, at: List[float], on: float) -> List[List[float]]:
    """``[second, x, y]`` in pixels of the frame, tracked locally by optical flow."""
    python = REPO / "tools" / "vision" / ".venv" / "bin" / "python"
    done = subprocess.run([str(python), str(REPO / "tools" / "vision" / "track_point.py"), "--video", str(video), "--x", str(at[0]), "--y", str(at[1]), "--at", f"{on:.3f}"], capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise ValueError(f"No se pudo seguir el punto: {done.stderr.strip()[-200:]}")
    return json.loads(done.stdout)


def build(k: Board, p: Dict[str, Any]) -> None:
    k.room()
    for n, row in enumerate(p["labels"]):
        on = row["on"]
        track = [q for q in follow(k.media["room"], row["at"], on) if on - 0.1 <= q[0] < k.d]
        x, y = row["at"][0] * W, row["at"][1] * H
        side = -1 if row.get("side", "left" if x < W / 2 else "right") == "left" else 1
        cx, cy = W / 2 + side * 290, min(1150.0, max(330.0, y + (-170 if y > 700 else 190)))
        if k.top - 60 < cy < k.chin + 60:  # beside the face there is no room for a card
            cy = k.chin + 190 + 150 * (n % 2)
        card = k.box(f"Tarjeta · {row['text']}", (cx, cy), (400, 170 if row.get("detail") else 116), WHITE, radius=22, shadow=True)
        head = k.label(row["text"], (cx, cy - (30 if row.get("detail") else 0)), (350, 70), 52, INK, style="Black")
        parts = [card, head]
        if row.get("detail"):
            parts.append(k.label(row["detail"], (cx, cy + 40), (350, 50), 34, "#4B5563"))
        ex, ey = cx, cy + (85 if y > cy else -85)
        dot = k.dot(f"Punto · {row['text']}", (x, y), 34, k.b["accent"], stroke=WHITE, width=6)
        k.pop(dot, on)
        k.keys(dot, "transform/position", [(t, [u, v]) for t, u, v in track], ease=0)
        leader = k.box(f"Guía · {row['text']}", (ex, ey), (100, 6), k.b["accent"], radius=0)
        k.set(leader, "transform/anchor", [-50, 0])
        reach = f"p=thisComp.layer(\"Punto · {row['text']}\").transform.position; dx=p[0]-{ex:.1f}; dy=p[1]-{ey:.1f}; "
        k.expr(leader, "transform/rotation", reach + "Math.atan2(dy,dx)*180/Math.PI")
        k.expr(leader, "transform/scale", reach + f"[Math.sqrt(dx*dx+dy*dy)*ease(time,{on:.3f},{on + 0.25:.3f},0,1), 100]")
        k.show(leader, on)
        rig = k.null(f"Tarjeta completa · {row['text']}", (cx, cy))
        k.carry(rig, *parts)
        k.keys(rig, "transform/scale", [(on + 0.1, [40, 40]), (on + 0.26, [108, 108]), (on + 0.36, [100, 100])])
        for part in parts:
            k.show(part, on + 0.1)
