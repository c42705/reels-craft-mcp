"""Synthetic sound effects for a 3D scene, placed on the same moments as its movements."""

from __future__ import annotations

import hashlib
import wave
from pathlib import Path
from typing import Callable

import numpy as np

RATE = 48_000
MERGE = 0.045  # seconds: the same sound twice in a shorter gap is heard as one
PEAK = 0.9
AUTO_LEVEL = 0.28  # sounds made from the movements stay under the voice
CUE_LEVEL = 0.5  # gain 1 of a written cue


def _t(d: float) -> np.ndarray:
    return np.arange(int(d * RATE)) / RATE


def _noise(n: int, rng: np.random.Generator, smooth: int) -> np.ndarray:
    return np.convolve(rng.normal(size=n), np.ones(smooth) / smooth ** 0.5, "same")


def thud(rng, f=110.0, d=0.28, grit=0.25):
    t = _t(d)
    return np.sin(2 * np.pi * (f * t + f * 0.06 * (1 - np.exp(-t * 40)))) * np.exp(-t * 16) + grit * _noise(len(t), rng, 24) * np.exp(-t * 60)


def whoosh(rng, d=0.4):
    t = _t(d)
    return _noise(len(t), rng, 40) * np.sin(np.pi * t / d) ** 2


def pop(rng, f=520.0):
    t = _t(0.12)
    return np.sin(2 * np.pi * (f * t + 900 * t * t)) * np.exp(-t * 38)


def click(rng):
    t = _t(0.03)
    return rng.normal(size=len(t)) * np.exp(-t * 260)


def tone(rng, f=440.0, d=0.3, decay=12.0):
    t = _t(d)
    return np.sin(2 * np.pi * f * t) * np.exp(-t * decay)


def chime(rng, notes=(523, 659, 784)):
    """Notes one after another, left ringing."""
    out = np.zeros(int((0.7 + 0.06 * (len(notes) - 1)) * RATE) + 1)
    for i, f in enumerate(notes):
        note, at = tone(rng, f, 0.7, 6) + 0.4 * tone(rng, f * 2, 0.7, 9), int(i * 0.06 * RATE)
        out[at:at + len(note)] += note
    return out


_SOUND: dict[str, Callable[..., np.ndarray]] = {"thud": thud, "whoosh": whoosh, "pop": pop, "click": click, "tone": tone, "chime": chime}


def cues(resolved: dict) -> list[dict]:
    """Sounds the plan wrote: ``sounds.cues`` with ``at``, ``sound``, ``gain`` and, to repeat one, ``repeat: {count, every, f}``."""
    out = []
    for cue in (resolved.get("sounds") or {}).get("cues") or []:
        base = {k: v for k, v in cue.items() if k in ("sound", "f", "d", "grit", "decay", "notes")}
        rep = cue.get("repeat") or {}
        for i in range(int(rep.get("count", 1))):
            one = {**base, "at": round(cue["at"] + i * rep.get("every", 0.1), 3), "gain": cue.get("gain", 0.3) * CUE_LEVEL}
            if rep.get("f"):
                one["f"] = base.get("f", 150.0) + i * rep["f"]
            out.append(one)
    return out


def events(resolved: dict) -> list[dict]:
    """``{at, sound, gain, ...}`` for every enter, exit and impact of a resolved scene, in order.

    ``enter.at`` is the moment an object is in place, so air moves before it and the hit falls on it.
    """
    out: list[dict] = []

    def add(at: float, sound: str, gain: float, **args: float) -> None:
        out.append({"at": round(max(0.0, at), 3), "sound": sound, "gain": gain, **args})

    for n, obj in enumerate(resolved.get("objects") or []):
        if obj.get("mute"):  # one of many pieces that move at once
            continue
        step = obj.get("index", n) % 8
        enter, leave = obj.get("enter"), obj.get("exit")
        if enter and enter.get("move") != "none":
            at, move = enter["at"], enter.get("move")
            if move == "drop":
                add(at, "thud", 0.45, f=150.0 - 8 * step)
            elif move == "snap":
                add(at, "thud", 0.4, f=210.0 - 8 * step, d=0.18)
            elif move == "pop":
                add(at - 0.08, "pop", 0.3, f=430.0 + 45 * step)
            else:
                dur = max(0.2, float(enter.get("dur", 0.4)))
                add(at - dur, "whoosh", 0.16, d=dur)
        if leave and leave.get("move") != "none":
            at, move = leave["at"], leave.get("move")
            if move == "trap":
                add(at, "thud", 0.35, f=240.0, d=0.12)
                add(at, "whoosh", 0.18, d=0.4)
                add(at + 0.35, "thud", 0.4, f=52.0, d=0.5)
            elif move == "pop":
                add(at, "pop", 0.28, f=330.0)
            elif move in ("fall", "collapse"):
                add(at, "whoosh", 0.18, d=0.5)
                add(at + 0.45, "thud", 0.35, f=70.0 + 6 * step, d=0.4)
            else:
                add(at, "whoosh", 0.18, d=max(0.25, float(leave.get("dur", 0.35))))
        for act in obj.get("actions") or []:
            if act.get("move") in ("squash", "jump"):
                add(act["at"] + (float(act.get("dur", 0.45)) if act["move"] == "jump" else 0), "thud", 0.2, f=130.0, d=0.16)
    for at, strength in resolved.get("impacts") or []:
        add(at, "thud", min(0.9, 0.35 + 0.35 * abs(strength)), f=48.0, d=0.6)
    out.sort(key=lambda e: (e["at"], e["sound"]))
    kept: list[dict] = []
    for e in out:
        twin = next((k for k in reversed(kept) if k["sound"] == e["sound"] and abs(k.get("f", 0) - e.get("f", 0)) < 60 and e["at"] - k["at"] < MERGE), None)
        if twin:
            twin["gain"] = max(twin["gain"], e["gain"])
        else:
            kept.append(e)
    return kept


def write_wav(resolved: dict, path: Path) -> int:
    """Mix every event into a mono WAV as long as the reel. Same scene, same file. Returns how many sounds it has."""
    found = [] if (resolved.get("sounds") or {}).get("auto") is False else [{**e, "gain": e["gain"] * AUTO_LEVEL} for e in events(resolved)]
    found = [e for e in found + cues(resolved) if e["at"] < resolved["duration"]]
    mix = np.zeros(max(1, int(round(resolved["duration"] * RATE))))
    for e in found:
        args = {k: v for k, v in e.items() if k not in ("at", "sound", "gain")}
        seed = int.from_bytes(hashlib.sha256(repr(sorted(e.items())).encode()).digest()[:4], "big")
        sound = _SOUND[e["sound"]](np.random.default_rng(seed), **args)
        i = int(e["at"] * RATE)
        sound = sound[: len(mix) - i]
        mix[i:i + len(sound)] += sound * e["gain"]
    top = float(np.abs(mix).max())
    if top > PEAK:
        mix *= PEAK / top
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes((mix * 32767).astype("<i2").tobytes())
    return len(found)
