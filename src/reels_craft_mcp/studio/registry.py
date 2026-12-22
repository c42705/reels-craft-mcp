"""Shared register in Seafile so two people do not make the same SOC without knowing it.

One small JSON per SOC in <export root>/_registro/SOC_<id>.json, with its variants (A, B, ...): who, state, Seafile
folder and dates. Only work data: never keys. Writes are optimistic: write, read again, and merge if someone else wrote
at the same time.
"""

from __future__ import annotations

import json
import re
import string
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from reels_craft_mcp.studio.settings import REPO, read_env

STATES = ("en_proceso", "borrador", "aprobado", "subido")
STALE_DAYS = 7
SOC_RE = re.compile(r"^SOC_\d+$")


def normalize_soc(value: str) -> str:
    digits = re.sub(r"\D", "", str(value))
    if not digits:
        raise ValueError("Escribe el número del SOC, por ejemplo 664")
    return f"SOC_{int(digits)}"


class Registry:
    def __init__(self, env: Optional[Dict[str, str]] = None, client: Any = None) -> None:
        env = env or read_env()
        self.root = (env.get("SEAFILE_EXPORT_ROOT") or "/REEL-IA-CRAFT").rstrip("/")
        self.folder = f"{self.root}/_registro"
        if client is None:
            sys.path.insert(0, str(REPO / "scripts"))
            from seafile_upload import SeafileClient

            client = SeafileClient(env.get("SEAFILE_URL", ""), env.get("SEAFILE_TOKEN", ""))
        self.client = client
        self.repo = client.library_id(env.get("SEAFILE_EXPORT_LIBRARY") or "Public")

    # --- remote files ---

    def _list(self, path: str) -> List[Dict[str, Any]]:
        try:
            return self.client._request("GET", f"{self.client.base}/api2/repos/{self.repo}/dir/?p={urllib.parse.quote(path)}") or []
        except Exception as exc:
            if "404" in str(exc):
                return []
            raise

    def _download(self, path: str) -> Optional[Dict[str, Any]]:
        try:
            link = self.client._request("GET", f"{self.client.base}/api2/repos/{self.repo}/file/?p={urllib.parse.quote(path)}")
        except Exception as exc:
            if "404" in str(exc):
                return None
            raise
        with urllib.request.urlopen(str(link).strip('"'), timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _upload(self, soc: str, data: Dict[str, Any]) -> None:
        self.client.ensure_dir(self.repo, self.folder)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"{soc}.json"
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            self.client.upload(self.repo, self.folder, path)

    # --- entries ---

    def read(self, soc: str) -> Optional[Dict[str, Any]]:
        """The SOC's entry, merging copies like "SOC_664 (1).json" that a simultaneous write may have left."""
        names = [e["name"] for e in self._list(self.folder) if e.get("type") == "file" and re.match(rf"^{soc}( \(\d+\))?\.json$", e["name"])]
        merged: Optional[Dict[str, Any]] = None
        for name in sorted(names):
            data = self._download(f"{self.folder}/{name}")
            if data:
                merged = merge(merged, data)
        return merged

    def list_all(self) -> List[Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        for e in self._list(self.folder):
            m = re.match(r"^(SOC_\d+)( \(\d+\))?\.json$", e.get("name", ""))
            if m:
                out[m.group(1)] = merge(out.get(m.group(1)), self._download(f"{self.folder}/{e['name']}") or {})
        return [with_flags(v) for _, v in sorted(out.items(), key=lambda kv: int(kv[0].split("_")[1]), reverse=True)]

    def _write(self, soc: str, change) -> Dict[str, Any]:
        """Apply `change` to the current entry, write it, and check it stayed; retry with a merge if not."""
        for _ in range(4):
            current = self.read(soc) or {"soc": soc, "variants": {}}
            wanted = change(json.loads(json.dumps(current)))
            self._upload(soc, wanted)
            time.sleep(1.0)
            after = self.read(soc) or {}
            if contains(after, wanted):
                return after
        raise RuntimeError(f"No se pudo actualizar el registro de {soc}: otra persona lo está cambiando a la vez")

    def claim(self, soc: str, user: str, as_variant: bool = False) -> Dict[str, Any]:
        """Start a SOC. If someone already has it and `as_variant` is false, return the entry without writing."""
        soc = normalize_soc(soc)
        current = self.read(soc)
        own = [k for k, v in ((current or {}).get("variants") or {}).items() if v.get("user") == user and v.get("state") != "subido"]
        if own and not as_variant:  # the same person again (a download that failed, another day): keep going with theirs
            return {"conflict": False, "variant": sorted(own)[0], "entry": with_flags(current)}
        if current and current.get("variants") and not as_variant:
            return {"conflict": True, "entry": with_flags(current)}

        def change(entry: Dict[str, Any]) -> Dict[str, Any]:
            letter = next_letter(entry)
            now = _now()
            entry["variants"][letter] = {"user": user, "state": "en_proceso", "folder": f"{self.root}/{soc}/{letter}",
                                         "started": now, "updated": now}
            return entry

        after = self._write(soc, change)
        mine = [k for k, v in after["variants"].items() if v.get("user") == user and v.get("state") == "en_proceso"]
        return {"conflict": False, "variant": sorted(mine)[-1], "entry": with_flags(after)}

    def set_state(self, soc: str, letter: str, state: str, user: str = "") -> Dict[str, Any]:
        if state not in STATES:
            raise ValueError(f"Estado no válido: {state}")

        def change(entry: Dict[str, Any]) -> Dict[str, Any]:
            v = entry["variants"].setdefault(letter, {"user": user, "folder": f"{self.root}/{soc}/{letter}", "started": _now()})
            v.update(state=state, updated=_now(), **({"user": user} if user and not v.get("user") else {}))
            return entry

        return with_flags(self._write(soc, change))

    def backfill(self) -> List[str]:
        """Register the SOC already in Seafile (made before the register existed) as uploaded."""
        added = []
        known = {e["soc"] for e in self.list_all()}
        for e in self._list(self.root):
            name = e.get("name", "")
            if e.get("type") != "dir" or not SOC_RE.match(name) or name in known:
                continue
            subs = [s["name"] for s in self._list(f"{self.root}/{name}") if s.get("type") == "dir"]
            letters = [s for s in subs if len(s) == 1 and s in string.ascii_uppercase]
            variants = {l: {"user": "", "state": "subido", "folder": f"{self.root}/{name}/{l}", "started": "", "updated": _now()} for l in letters} \
                or {"A": {"user": "", "state": "subido", "folder": f"{self.root}/{name}", "started": "", "updated": _now()}}
            self._upload(name, {"soc": name, "variants": variants})
            added.append(name)
        return added


# --- pure helpers (tested without Seafile) ---

def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def next_letter(entry: Dict[str, Any]) -> str:
    used = set((entry or {}).get("variants") or {})
    return next(l for l in string.ascii_uppercase if l not in used)


def merge(a: Optional[Dict[str, Any]], b: Dict[str, Any]) -> Dict[str, Any]:
    """Union of variants; for the same letter keep the most recently updated one."""
    if not a:
        return {"soc": b.get("soc"), "variants": dict(b.get("variants") or {})}
    out = {"soc": a.get("soc") or b.get("soc"), "variants": dict(a.get("variants") or {})}
    for k, v in (b.get("variants") or {}).items():
        old = out["variants"].get(k)
        if old and old.get("user") and v.get("user") and old["user"] != v["user"] and old.get("started") != v.get("started"):
            out["variants"][next_letter(out)] = v  # two people took the same letter at once: keep both
        elif not old or str(v.get("updated", "")) >= str(old.get("updated", "")):
            out["variants"][k] = v
    return out


def contains(after: Dict[str, Any], wanted: Dict[str, Any]) -> bool:
    have = (after or {}).get("variants") or {}
    return all(any(h.get("user") == v.get("user") and h.get("started") == v.get("started") and h.get("state") == v.get("state")
                   for h in have.values()) for v in (wanted.get("variants") or {}).values())


def with_flags(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Mark variants in progress with no change for STALE_DAYS as possibly abandoned."""
    entry = {k: v for k, v in (entry or {}).items() if not k.startswith("_")}
    limit = time.time() - STALE_DAYS * 86400
    for v in (entry.get("variants") or {}).values():
        try:
            updated = time.mktime(time.strptime(v.get("updated", ""), "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
        except ValueError:
            updated = time.time()
        v["stale"] = v.get("state") == "en_proceso" and updated < limit
    return entry
