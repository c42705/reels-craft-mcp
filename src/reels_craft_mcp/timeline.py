"""Assemble the editable FilmCraft `.fcproj` from the manifest (SPECS §3.5-3.8)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reels_craft_mcp import edit_plan
from reels_craft_mcp import project_manager as pm
from reels_craft_mcp import gestures, presenter_cutout, presenter_fx, scene_build, scene_text, sfx_library
from reels_craft_mcp import speech_align as sa
from reels_craft_mcp.caption_pages import paginate
from reels_craft_mcp.craft_client import REPO_ROOT, CraftClient
from reels_craft_mcp.graphic_templates import text_width
from reels_craft_mcp.safe_zones import zone
from reels_craft_mcp.graphics import BACKGROUND_ID, FPS, beats_with_times, build_background, sync_graphics
from reels_craft_mcp.srt_export import write_srt
from reels_craft_mcp.voice_track import timeline_words
from reels_craft_mcp.workflows import probe_media

TICKS = 254_016_000_000
W, H = 1080, 1920
SFX_DIR = REPO_ROOT / "skills" / "reels-craft" / "assets" / "sfx"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_STATIC = 4.5
PUNCH = 1.10
PACING_STATIC = {"calmado": 7.0, "medio": MAX_STATIC, "rapido": 3.0}  # longest hold without a punch-in
CAPTION_STYLES: Dict[str, Dict[str, Any]] = {  # px in the 1080x1920 frame
    "educativo": {"fontStyle": "Bold", "size": 64, "outline": 6},
    "energico": {"fontStyle": "Black", "size": 72, "outline": 10},
}
CAPTION_UNIT = H / 1080  # FilmCraft caption sizes are relative to a 1080-line frame
CAPTION_LEADING = 1.15
CAPTION_BOTTOM = 1412
MUSIC_DB, MUSIC_OPEN_DB, SFX_DB = -20.0, -15.0, -11.0
TRACKS = (("V1", "V1_Aroll"), ("V2", "V2_Broll"), ("V3", "V3_Graphics"), ("V4", "V4_alt"), ("A1", "A1_Voice"), ("A2", "A2_SFX"), ("A3", "A3_Music"))
# With a 3D scene its layers go between the B-roll and the graphics, so titles stay on top.
TRACKS_3D = (
    ("V1", "V1_Aroll"), ("V2", "V2_Broll"), ("V3", "V3_3D_Fondo"), ("V4", "V4_3D_Textos"), ("V5", "V5_3D_Presentadora"), ("V6", "V6_3D_Objetos"), ("V7", "V7_Graphics"), ("V8", "V8_alt"),
    ("A1", "A1_Voice"), ("A2", "A2_SFX"), ("A3", "A3_Music"), ("A4", "A4_SFX_3D"),
)
SCENE_TRACKS = (("back", "V3", "FONDO"), ("presenter", "V5", "PRESENTADORA"), ("front", "V6", "OBJETOS"))
TEXT_TRACK = 3  # V4, counted from 0


def frames(seconds: float) -> int:
    return round(float(seconds) * FPS)


def _span(start: float, end: float) -> Dict[str, Any]:
    """`timeline.place` position and length, snapped to frames."""
    return {"seconds": frames(start) / FPS, "duration": {"seconds": max(1, frames(end) - frames(start)) / FPS}}


def _ticks(seconds: float) -> int:
    return frames(seconds) * (TICKS // FPS)


class _Assembler:
    def __init__(self, fc: CraftClient, root: Path, manifest: Dict[str, Any]) -> None:
        self.fc, self.root, self.m = fc, root, manifest
        self.items: Dict[Path, int] = {}
        self.changes: List[float] = [0.0]  # moments with a visual change, for QA
        self.graphics_track, self.alt_track = "V3", "V4"
        self.end: Optional[float] = None  # the voice length: no sound may ring past it

    def item(self, path: Path) -> int:
        path = path.resolve()
        if path not in self.items:
            res = self.fc.tool("media_import", {"paths": [str(path)]})
            if res.get("errors") or not res.get("items"):
                raise RuntimeError(f"FilmCraft no pudo importar {path.name}: {res.get('errors')}")
            self.items[path] = res["items"][0]
        return self.items[path]

    def place(self, path: Path, track: str, start: float, end: float, name: str, source_in: float = 0.0) -> int:
        audio = track.startswith("A")
        clip = self.fc.run(
            "timeline.place", item=self.item(path), track=track, sourceIn={"seconds": source_in},
            video=not audio, audio=audio, **_span(start, end),
        )["clips"][0]
        self.fc.run("clip.rename", clip=clip, name=name)
        return clip

    def param(self, clip: int, name: str, value: Any, at: Optional[float] = None) -> None:
        extra = {"time": _ticks(at), "keyframe": True} if at is not None else {}
        self.fc.run("effects.setParam", clip=clip, effect="motion", param=name, value=value, **extra)

    def cover(self, path: Path) -> Tuple[float, float]:
        """Scale (%) that fills 1080x1920, and the source width."""
        info = probe_media(path)
        return 100.0 * max(W / info["width"], H / info["height"]), float(info["width"])

    def voice_raw(self) -> float:
        """A-roll in V1 and the source-aligned clean voice in A1, linked."""
        src = self.root / (self.m["source"].get("relativePath") or "")
        if not self.m["source"].get("relativePath"):
            src = Path(self.m["source"]["path"])
        voice = self.root / self.m["audio"]["voiceCleanFull"]
        base, src_w = self.cover(src)
        horizontal = src_w * base / 100.0 > W * 1.05
        words = sa.map_words_to_timeline(self.m["words"], self.m["segments"])
        zoomed = False
        # Fit mode: one blurred background per project, generated lazily.
        # NOTE: the fit clip lands on V2 — if a beat also carries B-roll on V2
        # the two will overlap.  The editor must resolve this manually.
        blur_bg: Path | None = None
        for n, seg in enumerate(self.m["segments"], 1):
            label = (seg.get("text") or "").strip()[:32]
            use_fit = False
            if horizontal:
                from reels_craft_mcp.fit_background import fit_scale_percent, make_blur_background, needs_fit

                # The plan's framing wins: fit = whole frame (slides, screens), reframe = always
                # follow the person, auto = per segment from the face analysis.
                framing = self._framing()
                track = {} if framing == "fit" else self._track(src, seg)
                if framing == "fit" or (framing == "auto" and needs_fit(track)):
                    use_fit = True
                    if blur_bg is None:
                        blur_bg = make_blur_background(src, self.root / self.m["layout"]["broll"] / "blur_bg.mp4")
            if use_fit:
                assert blur_bg is not None
                bg = self.place(blur_bg, "V1", seg["start"], seg["end"], f"s{n:02d} · FONDO · {label}", seg["sourceStart"])
                a = self.place(voice, "A1", seg["start"], seg["end"], f"s{n:02d} · VOZ · {label}", seg["sourceStart"])
                self.fc.run("clip.link", clips=[bg, a])
                # Punch-ins go on the blurred background, which has no text to crop.
                zoomed = self._punch_ins(bg, seg, 100.0, words, zoomed if n == 1 else not zoomed)
                v = self.place(src, "V2", seg["start"], seg["end"], f"s{n:02d} · ENCAJE · {label}", seg["sourceStart"])
                # No punch-ins here: zooming a full-width slide crops its edge text.
                self.param(v, "scale", fit_scale_percent(src_w))
                self.param(v, "position", [540.0, 960.0])
                if seg["start"] > 0:
                    self.changes.append(seg["start"])
            else:
                v = self.place(src, "V1", seg["start"], seg["end"], f"s{n:02d} · AROLL · {label}", seg["sourceStart"])
                a = self.place(voice, "A1", seg["start"], seg["end"], f"s{n:02d} · VOZ · {label}", seg["sourceStart"])
                self.fc.run("clip.link", clips=[v, a])
                zoomed = self._punch_ins(v, seg, base, words, zoomed if n == 1 else not zoomed)
                if horizontal:
                    self._reframe(v, seg, src_w * base / 100.0, track)
        return float(self.m["segments"][-1]["end"])

    def _punch_ins(self, clip: int, seg: Dict[str, Any], base: float, words: List[Dict[str, Any]], zoomed: bool) -> bool:
        """Alternate 100/110 % at cuts and, in long takes, at word starts."""
        def scale(z: bool) -> float:
            return round(base * (PUNCH if z else 1.0), 2)

        self.param(clip, "scale", scale(zoomed))
        last = float(seg["start"])
        if last > 0:
            self.changes.append(last)
        personality = (self.m.get("editPlan") or {}).get("personality") or {}
        if personality.get("punchIns") is False:
            return zoomed
        max_static = PACING_STATIC.get(str(personality.get("pacing") or "medio"), MAX_STATIC)
        starts = [w["start"] for w in words if seg["start"] < w["start"] < seg["end"] - 0.8]
        while seg["end"] - last > max_static:
            options = [t for t in starts if last + 1.5 <= t <= last + max_static]
            at = options[-1] if options else last + max_static
            if at >= seg["end"] - 0.5:
                break
            self.param(clip, "scale", scale(zoomed), at)
            zoomed = not zoomed
            self.param(clip, "scale", scale(zoomed), at + 0.2)
            self.changes.append(at)
            last = at
        return zoomed

    def _framing(self) -> str:
        """Plan framing, else the legacy manifest key, else the face analysis, else auto."""
        plan = self.m.get("editPlan") or {}
        analysis = self.m.get("sourceAnalysis") or {}
        return str(plan.get("framing") or self.m.get("framing") or analysis.get("recommendedFraming") or "auto")

    def _track(self, src: Path, seg: Dict[str, Any]) -> Dict[str, Any]:
        """Face keyframes for one segment: YuNet samples from analyze_source, else the legacy detector."""
        analysis = self.m.get("sourceAnalysis") or {}
        if analysis.get("samples"):
            from reels_craft_mcp.person_check import segment_track

            return segment_track(analysis, seg["sourceStart"], seg["sourceEnd"])
        from reels_craft_mcp.face_reframe import analyze_reframe_track

        return analyze_reframe_track(src, in_sec=seg["sourceStart"], out_sec=seg["sourceEnd"], sample_fps=1.0)

    def _reframe(self, clip: int, seg: Dict[str, Any], scaled_w: float, track: Dict[str, Any]) -> None:
        """Follow the speaker with editable horizontal position keyframes."""
        limit, prev = (scaled_w - W) / 2, None
        keys = []
        kfs = track.get("keyframes") or []
        # Frames without a face would pull the crop back to the centre: hold the last face instead.
        if any(kf.get("found") for kf in kfs):
            kfs = [kf for kf in kfs if kf.get("found", True)]
        for kf in kfs:
            x = W / 2 + max(-limit, min(limit, (0.5 - kf["xRatio"]) * scaled_w))
            if prev is None or abs(x - prev) > 12:
                keys.append((min(seg["start"] + kf["time"], seg["end"] - 1 / FPS), x))
                prev = x
        for at, x in keys:
            self.param(clip, "position", [round(x, 1), H / 2], at if len(keys) > 1 else None)

    def voice_text(self, beats: List[Dict[str, Any]]) -> float:
        """One TTS clip per beat over the animated brand background."""
        end = float(beats[-1]["end"])
        bg = self.m["graphics"][BACKGROUND_ID]
        self.place(self.root / bg["currentRender"], "V1", 0, end, "BG · Fondo de marca")
        for beat in beats:
            clip = self.m["voiceClips"][beat["id"]]
            length = clip["sourceOut"] - clip["sourceIn"]
            self.place(self.root / clip["path"], "A1", beat["start"], min(beat["end"], beat["start"] + length), f"{beat['id']} · VOZ · {beat['text'][:32]}", clip["sourceIn"])
        return end

    def alternatives(self) -> None:
        """Discarded takes go to the disabled V4_alt track, next to the chosen one."""
        source = self.m.get("source") or {}
        starts = {s["id"]: s["start"] for s in self.m.get("segments") or []}
        cursor = 0.0
        for take in self.m.get("retakes") or []:
            at = max(cursor, float(starts.get(take.get("supersededBy"), cursor)))
            length = take["sourceEnd"] - take["sourceStart"]
            self.place(self.root / source["relativePath"] if source.get("relativePath") else Path(source["path"]), self.alt_track, at, at + length, f"ALT · {take['id']} · {take.get('text', '')[:32]}", take["sourceStart"])
            cursor = at + length

    def visuals(self, beats: List[Dict[str, Any]]) -> None:
        """Beat markers, B-roll (V2), alpha graphics (V3) and their SFX (A2)."""
        for beat in beats:
            self.fc.run("markers.add", time=_ticks(beat["start"]), durationFrames=max(1, frames(beat["end"]) - frames(beat["start"])), name=f"{beat['id']} · {beat['intent']}", comment=str(beat.get("treatment") or ""))
            broll = beat.get("broll")
            if broll:
                path = self._into_project(Path(broll["path"]), "broll", beat["id"])
                info = probe_media(path)
                end = beat["end"] if path.suffix.lower() in IMAGE_EXT else min(beat["end"], beat["start"] + info["duration"])
                clip = self.place(path, "V2", beat["start"], end, f"{beat['id']} · BROLL · {path.stem[:32]}")
                self.param(clip, "scale", round(self.cover(path)[0], 2))
                self.changes += [beat["start"], end]
        cues = sfx_library.planned(beats, self.m.get("timelineWords") or [], gestures.on_timeline(self.m))
        for gid, g in self.m["graphics"].items():
            if gid == BACKGROUND_ID:
                continue
            start, end = g["timelineRange"]
            g["filmcraftClipId"] = self.place(self.root / g["currentRender"], self.graphics_track, start, end, f"{g['beatId']} · GFX · {g['template']}")
            self.changes += [start, end]
            self.changes += [start + float(t) for t in g.get("reveals") or []]
            # A technique around the presenter starts as the plain shot, so its sounds go where things happen.
            if g["template"] in ("presenter", "creative"):
                found = g.get("cues")
                if found is None:  # built before the sound library
                    found = presenter_fx.cues(presenter_fx.resolve(g["params"], self.m.get("timelineWords") or [], start, end, gestures.on_timeline(self.m)))
                cues += [(start + float(t), moment) for t, moment in found]
                continue
            sfx = SFX_DIR / ("pop.wav" if g["template"] in ("counter", "callout") else "whoosh.wav")
            if sfx.is_file():
                self.sound(sfx, start, start + probe_media(sfx)["duration"], sfx.stem)
        for clip in sfx_library.lay_out(cues, str(self.m.get("projectId") or self.root.name)):
            self.sound(Path(clip["path"]), clip["start"], clip["end"], clip["name"], clip["in"])

    def sound(self, path: Path, start: float, end: float, name: str, source_in: float = 0.0) -> None:
        """A sound effect on A2, cut at the end of the reel so the export stays as long as the edit."""
        if self.end is not None:
            end = min(end, self.end)
        if end - start > 0.03:
            self.place(self._into_project(path, "sfx"), "A2", start, end, f"SFX · {name}", source_in)

    def scene(self, scene: Dict[str, Any]) -> None:
        """Rendered 3D layers, each on its own track, and their sound."""
        inside = [(p["from"] / FPS, p["to"] / FPS) for p in scene["parts"]]
        for n, (part, (start, end)) in enumerate(zip(scene["parts"], inside), 1):
            for layer, track, label in SCENE_TRACKS:
                if layer in part["videos"]:
                    path = self.root / part["videos"][layer]
                    clip = self.place(path, track, start, end, f"3D{n:02d} · {label}")
                    self.param(clip, "scale", round(self.cover(path)[0], 2))
            self.place(self.root / scene["sfx"], "A4", start, end, f"3D{n:02d} · SFX", start)
        for text in scene["texts"]:
            self._wall_text(text)
        # What happens under the scene is not seen.
        self.changes = [t for t in self.changes if not any(a < t < b for a, b in inside)] + scene["changes"]

    def _wall_text(self, text: Dict[str, Any]) -> None:
        """One page of wall words as an editable text clip, with its pop as Motion keyframes."""
        start = text["from"] / FPS
        clip = self.fc.run(
            "graphics.newText", text=text["text"], newClip=True, track=TEXT_TRACK, time=_ticks(start), seconds=(text["to"] - text["from"]) / FPS,
            position=text["position"], size=text["size"], font=text["font"], fontStyle=text["style"],
        )["clip"]
        self.fc.run("graphics.set", clip=clip, layer=0, props={"align": "center", "fill_color": text["color"], "tracking": text["tracking"], "leading": text["leading"]})
        self.fc.run("clip.rename", clip=clip, name=f"TXT · {' '.join(text['text'].split())[:40]}")
        if text["pop"]:
            self.param(clip, "anchor", text["centre"])
            self.param(clip, "position", text["centre"])
            for at, scale in scene_text.POP:
                if at < (text["to"] - text["from"]) / FPS:
                    self.param(clip, "scale", scale, start + at)

    def _into_project(self, path: Path, role: str, prefix: str = "") -> Path:
        """Copy external media into the project so the folder stays portable."""
        path = path.expanduser()
        path = (path if path.is_absolute() else self.root / path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"No existe el archivo: {path}")
        if path.is_relative_to(self.root):
            return path
        dest = self.root / self.m["layout"][role] / (f"{prefix}_{path.name}" if prefix else path.name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.is_file() or pm.file_sha256(dest) != pm.file_sha256(path):
            shutil.copy2(path, dest)
        return dest

    def music(self, end: float, words: List[Dict[str, Any]]) -> None:
        """Loop the licensed track in A3 with editable ducking keyframes."""
        music = self.m.get("music")
        if not music:
            return
        path = self._into_project(Path(music["path"]), "music")
        length, cursor = probe_media(path)["duration"], 0.0
        if length < 1:
            raise ValueError("La música debe durar al menos 1 s")
        while cursor < end - 0.05:
            stop = min(end, cursor + length)
            self.place(path, "A3", cursor, stop, f"MUS · {path.stem[:32]}")
            cursor = stop
        edges = [(0.0, words[0]["start"])] if words else [(0.0, end)]
        edges += [(a["end"], b["start"]) for a, b in zip(words, words[1:])]
        if words:
            edges.append((words[-1]["end"], end))
        self.fc.run("mixer.setKeyframe", strip="A3", time=0, value=MUSIC_DB)
        for a, b in edges:
            if b - a >= 0.8:
                for at, value in ((a, MUSIC_DB), (a + 0.25, MUSIC_OPEN_DB), (b - 0.25, MUSIC_OPEN_DB), (b, MUSIC_DB)):
                    self.fc.run("mixer.setKeyframe", strip="A3", time=_ticks(at), value=value)

    def captions(self, words: List[Dict[str, Any]], style: str, on_wall: Sequence[int] = ()) -> List[Dict[str, Any]]:
        """Native, editable captions inside the safe caption band, except words already written on the 3D wall."""
        look = CAPTION_STYLES[style]
        left, _top, right, _bottom = zone("captions")

        # Captions are centred on W/2 but the band is asymmetric (wider margin on the
        # right for the platform buttons), so the usable width is twice the nearer edge.
        usable = 2 * min(W / 2 - left, right - W / 2)

        def fits_line(line: str) -> bool:
            return text_width(line, look["size"], "Inter", look["fontStyle"]) + 2 * look["outline"] <= usable

        scenes = [g["timelineRange"] for g in self.m["graphics"].values() if g.get("template") in ("scene", "presenter", "creative")]

        def one_line(start: float) -> bool:
            return any(a <= start < b for a, b in scenes)

        full = pages = paginate(words, style, fits_line, one_line)
        if on_wall:
            pages = [page for run in _runs(words, set(on_wall)) for page in paginate(run, style, fits_line, one_line)]
        self.fc.run("captions.newTrack", format="Subtitle", name="S1_Captions", language=str(self.m.get("language") or "es"))
        self.fc.run(
            "captions.setStyle", track="C1", font="Inter", color="#FFFFFF", background=False, outlineColor="#0B1120",
            align="center", anchor="bottom", margin=round(1 - CAPTION_BOTTOM / H, 4), lineSpacing=CAPTION_LEADING,
            fontStyle=look["fontStyle"], size=round(look["size"] / CAPTION_UNIT, 2), outline=round(look["outline"] / CAPTION_UNIT, 2),
        )
        for page, following in zip(pages, [*pages[1:], None]):
            first, last = frames(page["start"]), max(frames(page["end"]), frames(page["start"]) + 1)
            if following:
                last = max(first + 1, min(last, frames(following["start"])))
            # Half a millisecond short, so touching captions never count as overlapping.
            self.fc.run("captions.add", track="C1", text=page["text"], time=first * (TICKS // FPS), durationSeconds=(last - first) / FPS - 0.0005)
        write_srt(full, self.root / self.m["layout"]["captions"] / "captions.srt")
        return pages


def _runs(words: List[Dict[str, Any]], skip: set) -> List[List[Dict[str, Any]]]:
    """Consecutive words left after removing the indexes in ``skip``."""
    runs: List[List[Dict[str, Any]]] = [[]]
    for i, word in enumerate(words):
        if i not in skip:
            runs[-1].append(word)
        elif runs[-1]:
            runs.append([])
    return [run for run in runs if run]


def caption_boxes(pages: List[Dict[str, Any]], style: str) -> List[Dict[str, Any]]:
    """Estimated on-screen box of every caption page."""
    look, boxes = CAPTION_STYLES[style], []
    for page in pages:
        lines = page["text"].split("\n")
        half = max(text_width(line, look["size"], "Inter", look["fontStyle"]) for line in lines) / 2 + look["outline"]
        top = CAPTION_BOTTOM - len(lines) * look["size"] * CAPTION_LEADING - look["outline"]
        boxes.append({"id": f"caption {page['start']:.1f}s", "bbox": [W / 2 - half, top, W / 2 + half, CAPTION_BOTTOM], "start": page["start"], "end": page["end"]})
    return boxes


def _guard_human_edits(root: Path, manifest: Dict[str, Any], fcproj: Path, overwrite: bool) -> None:
    if not fcproj.is_file():
        return
    known = (manifest.get("edit") or {}).get("sha256")
    if pm.file_sha256(fcproj) != known and not overwrite:
        raise PermissionError(f"{fcproj.name} tiene cambios hechos a mano. Confirma con el usuario y usa overwriteEdited=true para rehacerlo (se guarda una copia).")
    backup = fcproj.with_name(f"{fcproj.stem}_backup_{int(fcproj.stat().st_mtime)}.fcproj")
    if not backup.exists():
        shutil.copy2(fcproj, backup)


def assemble_reel(project_dir: str, overwrite_edited: bool = False) -> Dict[str, Any]:
    """Build the master timeline following the canonical track map."""
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    plan = manifest.get("editPlan") or {}
    edit_plan.require_approved(plan)
    beats = beats_with_times(manifest)
    pending = sync_graphics(manifest, root)
    if pending:
        raise ValueError(f"Faltan gráficos por construir o cambiaron en el plan (build_graphics): {', '.join(pending)}")
    pm.save_manifest(root, manifest)
    if manifest["mode"] == "raw" and not manifest["segments"]:
        raise ValueError("El proyecto no tiene cortes: ejecuta antes auto_cut_raw con projectDir")
    scene = scene_build.layers(root, manifest)
    fcproj = root / manifest["layout"]["edit"] / f"{manifest['slug']}.fcproj"
    fcproj.parent.mkdir(parents=True, exist_ok=True)
    _guard_human_edits(root, manifest, fcproj, overwrite_edited)
    if manifest["mode"] == "text":
        build_background(str(root), float(beats[-1]["end"]))
        manifest = pm.load_manifest(root)
    style = str(plan.get("style") or manifest.get("captionPreset") or "educativo")
    words = timeline_words(manifest, beats)
    with CraftClient("filmcraft") as fc:
        fc.run("file.newProject", name=manifest["slug"])
        fc.run("file.newSequence", name="Main_9x16", width=W, height=H, fps=FPS, video=8 if scene else 4, audio=4 if scene else 3)
        for track, name in TRACKS_3D if scene else TRACKS:
            fc.run("timeline.setTrack", track=track, name=name)
        asm = _Assembler(fc, root, manifest)
        if scene:
            asm.graphics_track, asm.alt_track = "V7", "V8"
        fc.run("timeline.setTrack", track=asm.alt_track, enabled=False)
        fc.run("timeline.setTrack", track="A2", volumeDb=SFX_DB)
        if scene:
            fc.run("timeline.setTrack", track="A4", volumeDb=0.0)  # the mix is already at its level
        end = asm.voice_raw() if manifest["mode"] == "raw" else asm.voice_text(beats)
        asm.end = end
        asm.alternatives()
        if scene:
            asm.scene(scene)
            cut = presenter_cutout.alpha_video_path(root, manifest)
            if cut.is_file():
                asm.item(cut)  # in the media panel, ready to drag: the presenter without background
        asm.visuals(beats)
        asm.music(end, words)
        pages = asm.captions(words, style, scene["wallWords"] if scene else ())
        fc.run("file.saveAs", path=str(fcproj))
        offline = [m["name"] for m in fc.run("media.status") if m.get("status") != "online"]
    changes = sorted({round(t, 3) for t in asm.changes if t < end})
    manifest["timelineWords"] = words
    manifest["captionPages"] = [{k: p[k] for k in ("text", "start", "end", "words")} for p in pages]
    manifest["edit"] = {
        "fcproj": str(fcproj.relative_to(root)), "sha256": pm.file_sha256(fcproj), "duration": round(end, 3), "visualChanges": changes,
    }
    if scene:
        manifest["edit"]["scene3d"] = {"spans": [[p["from"] / FPS, p["to"] / FPS] for p in scene["parts"]], "wallWords": scene["wallWords"], "texts": len(scene["texts"])}
    pm.save_manifest(root, manifest)
    return {"ok": not offline, "fcproj": str(fcproj), "duration": round(end, 3), "captions": len(pages), "offline": offline, "visualChanges": changes, **({"scene3d": manifest["edit"]["scene3d"]["spans"]} if scene else {})}


def relink_media(root: Path, old: Path, new: Path) -> None:
    """Point every clip that uses `old` at `new`, keeping position and length."""
    relink_many(root, [(old, new)])


def relink_many(root: Path, pairs: Sequence[Tuple[Path, Path]]) -> None:
    """relink_media for several files in one FilmCraft session."""
    manifest = pm.load_manifest(root)
    fcproj = root / manifest["edit"]["fcproj"]
    untouched = pm.file_sha256(fcproj) == manifest["edit"].get("sha256")
    with CraftClient("filmcraft") as fc:
        fc.run("file.open", path=str(fcproj))
        status = fc.run("media.status")
        for old, new in pairs:
            match = [m["item"] for m in status if Path(m["path"]).resolve() == old.resolve()]
            if not match:
                raise RuntimeError(f"{old.name} no está en {fcproj.name}")
            for item in match:
                fc.run("media.relink", item=item, path=str(new), force=True, relinkOthers=False)
        fc.run("file.save")
    if untouched:
        manifest = pm.load_manifest(root)
        manifest["edit"]["sha256"] = pm.file_sha256(fcproj)
        pm.save_manifest(root, manifest)


def media_in_edit(root: Path) -> List[Path]:
    """Files the current .fcproj uses (empty when there is no edit yet)."""
    manifest = pm.load_manifest(root)
    fcproj = (manifest.get("edit") or {}).get("fcproj")
    if not fcproj or not (root / fcproj).is_file():
        return []
    with CraftClient("filmcraft") as fc:
        fc.run("file.open", path=str(root / fcproj))
        return [Path(m["path"]).resolve() for m in fc.run("media.status")]


def export_reel(project_dir: str, kind: str = "preview") -> Dict[str, Any]:
    """Export a versioned MP4 from the current `.fcproj` (human edits included)."""
    if kind not in ("preview", "final"):
        raise ValueError("kind debe ser preview o final")
    root = Path(project_dir).expanduser().resolve()
    manifest = pm.load_manifest(root)
    if not manifest.get("edit"):
        raise ValueError("Aún no hay montaje: ejecuta assemble_reel")
    out_dir = root / manifest["layout"]["exports"]
    out_dir.mkdir(parents=True, exist_ok=True)
    version = 1 + max([int(p.stem[-3:]) for p in out_dir.glob(f"{kind}_v[0-9][0-9][0-9].mp4")], default=0)
    out = out_dir / f"{kind}_v{version:03d}.mp4"
    with CraftClient("filmcraft") as fc:
        fc.run("file.open", path=str(root / manifest["edit"]["fcproj"]))
        fc.run("file.exportMedia", timeout=3600, path=str(out), format="h264", crf=26 if kind == "preview" else 18, loudnessLufs=-14, burnCaptions=True, wait=True)
    if not out.is_file():
        raise RuntimeError("FilmCraft no generó el archivo exportado")
    manifest.setdefault("exports", {})[kind] = str(out.relative_to(root))
    pm.save_manifest(root, manifest)
    return {"ok": True, "path": str(out), **probe_media(out)}
