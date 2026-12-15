#!/usr/bin/env python3
"""Obtain a Seafile API token and store it as SEAFILE_TOKEN in the project's .env.

Run it yourself in a terminal (it asks for your password; nothing is printed):

    python3 scripts/seafile_token.py

The password is sent only to SEAFILE_URL (POST /api2/auth-token/) and is never
stored. The token is written to .env (git-ignored) and is not shown on screen.
If two-factor authentication is on, it asks for the code too.
"""

from __future__ import annotations

import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() and not key.lstrip().startswith("#"):
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def write_token(path: Path, token: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    out, done = [], False
    for line in lines:
        if line.partition("=")[0].strip() == "SEAFILE_TOKEN":
            out.append(f"SEAFILE_TOKEN={token}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"SEAFILE_TOKEN={token}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass  # some filesystems (NTFS, exFAT) ignore permissions


def request(url: str, data: dict[str, str] | None = None, headers: dict[str, str] | None = None) -> object:
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    base = read_env(ENV).get("SEAFILE_URL", "").rstrip("/")
    if not base.startswith("https://"):
        print("Pon SEAFILE_URL=https://... en .env antes de continuar.")
        return 2
    print(f"Servidor: {base}")
    user = input("Usuario (email) de Seafile: ").strip()
    password = getpass.getpass("Contraseña (no se muestra): ")
    headers: dict[str, str] = {}
    try:
        reply = request(f"{base}/api2/auth-token/", {"username": user, "password": password})
    except urllib.error.HTTPError as err:
        if err.headers.get("X-Seafile-OTP") == "required":
            headers["X-SEAFILE-OTP"] = input("Código de doble factor: ").strip()
            try:
                reply = request(f"{base}/api2/auth-token/", {"username": user, "password": password}, headers)
            except urllib.error.HTTPError as err2:
                print(f"No se pudo obtener el token (HTTP {err2.code}). Revisa usuario, contraseña y código.")
                return 1
        else:
            print(f"No se pudo obtener el token (HTTP {err.code}). Revisa usuario y contraseña.")
            return 1
    except urllib.error.URLError as err:
        print(f"No se pudo conectar con {base}: {err.reason}")
        return 1
    token = str((reply or {}).get("token") or "") if isinstance(reply, dict) else ""
    if not token:
        print("El servidor no devolvió ningún token.")
        return 1
    # Read-only check: list the libraries this token can see.
    repos = request(f"{base}/api2/repos/", headers={"Authorization": f"Token {token}"})
    write_token(ENV, token)
    count = len(repos) if isinstance(repos, list) else 0
    print(f"Listo: token guardado en {ENV.name}. Bibliotecas visibles: {count}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
