#!/usr/bin/env bash
# Instalador de reels-craft para Linux y macOS (en Windows: scripts/install.ps1).
#   ./scripts/install.sh --dry-run    muestra qué haría, sin tocar nada
#   ./scripts/install.sh              instala y abre el asistente de configuración en el navegador
#   ./scripts/install.sh --no-studio  instala sin abrir el asistente
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY=0; STUDIO=1
for arg in "$@"; do
  case "$arg" in --dry-run) DRY=1 ;; --no-studio) STUDIO=0 ;; esac
done
OS="$(uname -s)"
VENVPY="$ROOT_DIR/.venv/bin/python"
SKILLS_DIR="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
ok()   { echo "  [OK]   $*"; }
miss() { echo "  [MISS] $*"; FAIL=1; }
do_() { if [[ $DRY -eq 1 ]]; then echo "  [DRY]  $*"; else echo "  [RUN]  $*"; eval "$@"; fi; }
FAIL=0

echo "=== 1. Prerrequisitos ==="
if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3,10))'; then
  ok "python3 $(python3 -V | cut -d' ' -f2)"
else miss "python3 >= 3.10"; fi
for cmd in ffmpeg ffprobe; do
  command -v "$cmd" >/dev/null && ok "$cmd" || miss "$cmd (sudo apt install ffmpeg)"
done
command -v claude >/dev/null && ok "claude (Claude Code, opcional)" || echo "  [INFO] sin Claude Code: el estudio web usa OpenCode"
if command -v opencode >/dev/null || [[ -x "$HOME/.opencode/bin/opencode" ]]; then ok "opencode"
else miss "opencode (curl -fsSL https://opencode.ai/install | bash)"; fi
for app in filmcraft effectcraft; do
  if command -v "$app-cli" >/dev/null; then ok "$app-cli"
  elif command -v flatpak >/dev/null && flatpak info "ai.storyteller.$app" >/dev/null 2>&1; then ok "ai.storyteller.$app (Flatpak)"
  else miss "$app (instala ArtCraft desde su launcher)"; fi
done
command -v nvidia-smi >/dev/null && ok "GPU NVIDIA detectada (opcional)" || echo "  [INFO] sin GPU NVIDIA: todo funciona en CPU, más lento"

echo "=== 2. Dependencias de Python (entorno propio en .venv) ==="
[[ -x "$VENVPY" ]] && ok ".venv ya existe" || do_ "python3 -m venv '$ROOT_DIR/.venv'"
do_ "'$VENVPY' -m pip install -q --upgrade pip"
do_ "'$VENVPY' -m pip install -q -e '$ROOT_DIR[ai]'"

echo "=== 3. Detección de caras (YuNet, local) ==="
VENV="$ROOT_DIR/tools/vision/.venv"
if [[ -x "$VENV/bin/python" ]] && "$VENV/bin/python" -c 'import cv2' 2>/dev/null; then ok "entorno de visión listo"
else
  do_ "python3 -m venv '$VENV'"
  do_ "'$VENV/bin/python' -m pip install -q -r '$ROOT_DIR/tools/vision/requirements.txt'"
fi
if [[ $DRY -eq 1 ]]; then echo "  [DRY]  python3 scripts/fetch_models.py"
else python3 "$ROOT_DIR/scripts/fetch_models.py" || FAIL=1; fi

HANDS="$ROOT_DIR/tools/vision/.venv-hands"
if [[ -x "$HANDS/bin/python" ]]; then ok "detector de manos listo"
elif [[ " $* " == *" --hands "* ]]; then
  do_ "python3 -m venv '$HANDS'"
  do_ "'$HANDS/bin/python' -m pip install -q --no-deps -r '$ROOT_DIR/tools/vision/requirements-hands.txt'"
else echo "  [INFO] detector de manos opcional (300 MB): ./scripts/install.sh --hands"; fi

echo "=== 4. Remotion y escenas 3D (opcionales, necesitan Node 18+) ==="
if command -v npm >/dev/null && node -e 'process.exit(parseInt(process.versions.node) >= 18 ? 0 : 1)' 2>/dev/null; then
  if [[ -d "$ROOT_DIR/tools/motion/node_modules/remotion" ]]; then ok "Remotion instalado"
  else do_ "(cd '$ROOT_DIR/tools/motion' && npm ci --no-audit --no-fund --loglevel=error)"; fi
  if [[ -d "$ROOT_DIR/tools/scene3d/node_modules/three" && -d "$ROOT_DIR/tools/scene3d/node_modules/puppeteer-core" ]]; then ok "Biblioteca 3D instalada"
  else do_ "(cd '$ROOT_DIR/tools/scene3d' && npm ci --no-audit --no-fund --loglevel=error)"; fi
else echo "  [INFO] sin Node 18+: se omiten Remotion y las escenas 3D (opcionales)"; fi

echo "=== 4b. Ahorro de tokens y revisor para el estudio (OpenCode) ==="
# context-mode filtra las salidas largas antes de que lleguen al modelo: menos tokens, menos coste. El estudio lo activa solo.
if command -v context-mode >/dev/null; then ok "context-mode (ahorro de tokens)"
elif command -v npm >/dev/null && node -e 'process.exit(parseInt(process.versions.node) >= 18 ? 0 : 1)' 2>/dev/null; then
  NPM_PREFIX="$(npm config get prefix 2>/dev/null || echo /usr)"
  if [[ -w "$NPM_PREFIX/lib" || -w "$NPM_PREFIX" ]]; then do_ "npm install -g context-mode --no-audit --no-fund --loglevel=error"
  else do_ "npm install -g --prefix '$HOME/.local' context-mode --no-audit --no-fund --loglevel=error"
    echo "  [INFO] context-mode quedó en ~/.local/bin: asegúrate de que esa carpeta está en tu PATH"; fi
else echo "  [INFO] sin Node 18+: se omite context-mode (recomendado: ahorra tokens). Instala Node y vuelve a ejecutar."; fi
# El revisor mira fotogramas y renders antes de que apruebes. Preferido: Antigravity con tu cuenta de Google.
if command -v agy >/dev/null || [[ -x "$HOME/.local/bin/agy" ]]; then
  if [[ -f "$HOME/.gemini/oauth_creds.json" || -f "$HOME/.gemini/google_accounts.json" ]]; then ok "Antigravity (revisor) con sesión de Google"
  else echo "  [INFO] Antigravity instalado pero sin sesión: escribe agy en una terminal e inicia sesión con Google"; fi
else
  echo "  [INFO] Revisor: un segundo agente revisa fotogramas y renders antes de aprobar (cortes, subtítulos, cosas fuera de cuadro)."
  echo "         Recomendado: Antigravity con tu cuenta de Google (https://antigravity.google/download), sin coste en OpenRouter."
  echo "         Alternativas: un agente de OpenCode con un modelo que ve imágenes (usa tu clave de OpenRouter), o sin revisor."
  echo "         Lo eliges en el asistente, paso «Revisor»."
fi

echo "=== 5. Servidores MCP en Claude Code (solo si está instalado) ==="
if command -v claude >/dev/null; then
registered="$(claude mcp list 2>/dev/null || true)"
for pair in "reels-craft:bin/reels-craft-mcp" "filmcraft:bin/filmcraft-mcp" "effectcraft:bin/effectcraft-mcp"; do
  name="${pair%%:*}"; bin="$ROOT_DIR/${pair#*:}"
  if grep -q "^$name:" <<<"$registered"; then ok "$name ya registrado"
  else do_ "claude mcp add --scope user $name -- '$bin'"; fi
done
else echo "  [INFO] se omite: el estudio web registra las herramientas en OpenCode por su cuenta"; fi

echo "=== 6. Skills en $SKILLS_DIR (Claude Code; el estudio las carga en OpenCode por su cuenta) ==="
[[ $DRY -eq 1 ]] || mkdir -p "$SKILLS_DIR"
for dir in "$ROOT_DIR"/skills/*/; do
  [[ -f "$dir/SKILL.md" ]] || continue
  name="$(basename "$dir")"; target="$SKILLS_DIR/$name"
  if [[ -L "$target" && "$(readlink "$target")" == "${dir%/}" ]]; then ok "$name ya enlazada"
  elif [[ -e "$target" && ! -L "$target" ]]; then echo "  [WARN] $target existe y no es un enlace; no lo toco"
  else do_ "ln -sfn '${dir%/}' '$target'"; fi
done

echo "=== 7. Verificación ==="
if [[ $DRY -eq 1 ]]; then echo "  [DRY]  ./scripts/doctor.sh"
else "$ROOT_DIR/scripts/doctor.sh" || FAIL=1; fi

echo
if [[ $DRY -eq 1 ]]; then echo "Simulación terminada. Nada se ha modificado."; exit 0
elif [[ $FAIL -eq 0 ]]; then echo "Instalación lista."
else echo "Terminado con avisos: revisa los [MISS] de arriba. El asistente te dirá cómo instalar lo que falta."; fi
if [[ $STUDIO -eq 1 ]]; then
  echo "Abriendo el asistente de configuración en el navegador… (cierra con Ctrl+C)"
  exec "$ROOT_DIR/bin/reels-craft-studio"
fi
