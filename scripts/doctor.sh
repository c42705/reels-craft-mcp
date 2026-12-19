#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== 1. Dependencias locales ==="
for cmd in python3 ffmpeg ffprobe; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "  [OK] $cmd -> $(command -v "$cmd")"
  else
    echo "  [MISS] $cmd"
  fi
done
if "$ROOT_DIR/tools/vision/.venv/bin/python" -c 'import cv2' >/dev/null 2>&1; then
  echo "  [OK] entorno de visión (tools/vision/.venv)"
else
  echo "  [MISS] entorno de visión: ejecuta ./scripts/install.sh"
fi
[[ -x "$ROOT_DIR/tools/vision/.venv-hands/bin/python" ]] && echo "  [OK] detector de manos" || echo "  [INFO] sin detector de manos (opcional): ./scripts/install.sh --hands"
if [[ -f "$ROOT_DIR/models/face_detection_yunet.onnx" ]]; then
  echo "  [OK] modelo de caras YuNet"
else
  echo "  [MISS] modelo de caras: python3 scripts/fetch_models.py"
fi
if [[ -d "$ROOT_DIR/tools/motion/node_modules/remotion" ]]; then
  echo "  [OK] Remotion (opcional)"
else
  echo "  [INFO] Remotion no instalado (opcional)"
fi
missing3d="$(PYTHONPATH="$ROOT_DIR/src" python3 -c 'from reels_craft_mcp.scene3d import requirements; print("\n".join(requirements()))' 2>/dev/null || echo "No se pudo comprobar la biblioteca 3D.")"
if [[ -z "$missing3d" ]]; then
  echo "  [OK] escenas 3D (opcional)"
else
  while IFS= read -r line; do echo "  [INFO] escenas 3D (opcional): $line"; done <<<"$missing3d"
fi

echo ""
echo "=== 2. Handshake MCP (initialize + tools/list) ==="
python3 - "$ROOT_DIR" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
servers = [
    ("reels-craft", [str(root / "bin" / "reels-craft-mcp")]),
    ("filmcraft", [str(root / "bin" / "filmcraft-mcp")]),
    ("effectcraft", [str(root / "bin" / "effectcraft-mcp")]),
]

req_init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "doctor", "version": "0.1"}}}
req_notif = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
req_list = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
payload = "\n".join(json.dumps(x) for x in (req_init, req_notif, req_list)) + "\n"

failed = False
for name, cmd in servers:
    try:
        proc = subprocess.run(cmd, input=payload, capture_output=True, text=True, timeout=25)
        lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        responses = [json.loads(ln) for ln in lines]
        init_res = next((r for r in responses if r.get("id") == 1), None)
        list_res = next((r for r in responses if r.get("id") == 2), None)
        tools = (list_res or {}).get("result", {}).get("tools", [])
        server_info = (init_res or {}).get("result", {}).get("serverInfo", {})
        if init_res and list_res and tools:
            sample = ", ".join(t["name"] for t in tools[:5])
            print(f"  [OK] {name}: {server_info.get('name')} v{server_info.get('version', '?')} · {len(tools)} tools ({sample}...)")
        else:
            failed = True
            print(f"  [FAIL] {name}: rc={proc.returncode} stdout={proc.stdout[:200]} stderr={proc.stderr[:200]}")
    except Exception as exc:
        failed = True
        print(f"  [FAIL] {name}: {exc}")

sys.exit(1 if failed else 0)
PY
