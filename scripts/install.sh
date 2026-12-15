#!/usr/bin/env bash
# Instalador de reels-craft-mcp para una máquina nueva (Linux).
#   ./scripts/install.sh --dry-run   muestra qué haría, sin tocar nada (recomendado primero)
#   ./scripts/install.sh             instala, registra los MCP en Claude Code y enlaza las skills
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY=0
[[ "${1:-}" == "--dry-run" ]] && DRY=1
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
command -v claude >/dev/null && ok "claude (Claude Code)" || miss "claude (Claude Code CLI)"
if command -v flatpak >/dev/null; then
  for app in ai.storyteller.filmcraft ai.storyteller.effectcraft; do
    flatpak info "$app" >/dev/null 2>&1 && ok "$app" || miss "$app (instala ArtCraft desde su launcher)"
  done
else miss "flatpak"; fi
command -v nvidia-smi >/dev/null && ok "GPU NVIDIA detectada (opcional)" || echo "  [INFO] sin GPU NVIDIA: todo funciona en CPU, más lento"

echo "=== 2. Dependencias de Python ==="
do_ "python3 -m pip install --user -q -e '$ROOT_DIR'"

echo "=== 3. Servidores MCP en Claude Code (ámbito de usuario) ==="
registered="$(claude mcp list 2>/dev/null || true)"
for pair in "reels-craft:bin/reels-craft-mcp" "filmcraft:bin/filmcraft-mcp" "effectcraft:bin/effectcraft-mcp"; do
  name="${pair%%:*}"; bin="$ROOT_DIR/${pair#*:}"
  if grep -q "^$name:" <<<"$registered"; then ok "$name ya registrado"
  else do_ "claude mcp add --scope user $name -- '$bin'"; fi
done

echo "=== 4. Skills en $SKILLS_DIR ==="
[[ $DRY -eq 1 ]] || mkdir -p "$SKILLS_DIR"
for dir in "$ROOT_DIR"/skills/*/; do
  [[ -f "$dir/SKILL.md" ]] || continue
  name="$(basename "$dir")"; target="$SKILLS_DIR/$name"
  if [[ -L "$target" && "$(readlink "$target")" == "${dir%/}" ]]; then ok "$name ya enlazada"
  elif [[ -e "$target" && ! -L "$target" ]]; then echo "  [WARN] $target existe y no es un enlace; no lo toco"
  else do_ "ln -sfn '${dir%/}' '$target'"; fi
done

echo "=== 5. Verificación ==="
if [[ $DRY -eq 1 ]]; then echo "  [DRY]  ./scripts/doctor.sh"
else "$ROOT_DIR/scripts/doctor.sh" || FAIL=1; fi

echo
if [[ $DRY -eq 1 ]]; then echo "Simulación terminada. Nada se ha modificado."
elif [[ $FAIL -eq 0 ]]; then echo "Instalación lista. Reinicia Claude Code para cargar las herramientas."
else echo "Terminado con avisos: revisa los [MISS] de arriba."; exit 1; fi
