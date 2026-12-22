# Instalador de reels-craft para Windows.
#   Clic derecho > "Ejecutar con PowerShell", o en una terminal:
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1 [-DryRun] [-NoStudio]
param([switch]$DryRun, [switch]$NoStudio)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root ".venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$Fail = $false
function Ok($m) { Write-Host "  [OK]   $m" }
function Miss($m) { Write-Host "  [MISS] $m"; $script:Fail = $true }
function Run($m, [scriptblock]$b) { if ($DryRun) { Write-Host "  [DRY]  $m" } else { Write-Host "  [RUN]  $m"; & $b } }

Write-Host "=== 1. Prerrequisitos ==="
$base = (Get-Command py -ErrorAction SilentlyContinue)
if ($base) { $ver = & py -3 -c "import sys;print('%d.%d'%sys.version_info[:2])" } else { $ver = "" }
if ($ver -and [version]$ver -ge [version]"3.10") { Ok "Python $ver" } else { Miss "Python 3.10+ (winget install Python.Python.3.12)" }
foreach ($c in "ffmpeg", "ffprobe") { if (Get-Command $c -ErrorAction SilentlyContinue) { Ok $c } else { Miss "$c (winget install Gyan.FFmpeg)" } }
if (Get-Command opencode -ErrorAction SilentlyContinue) { Ok "opencode" } else { Miss "opencode (npm install -g opencode-ai)" }
foreach ($app in "filmcraft", "effectcraft") {
  if (Get-Command "$app-cli" -ErrorAction SilentlyContinue) { Ok "$app-cli" } else { Miss "$app-cli (instala ArtCraft y añade su CLI al PATH)" }
}

Write-Host "=== 2. Dependencias de Python (entorno propio en .venv) ==="
if (-not $base) { Write-Host "  Sin Python no se puede seguir. Instálalo y vuelve a ejecutar este script."; exit 1 }
if (Test-Path $Py) { Ok ".venv ya existe" } else { Run "py -3 -m venv .venv" { & py -3 -m venv $Venv } }
Run "pip install -e .[ai]" { & $Py -m pip install -q --upgrade pip; & $Py -m pip install -q -e "$Root[ai]" }

Write-Host "=== 3. Detección de caras (local) ==="
Run "pip install visión" { & $Py -m pip install -q -r (Join-Path $Root "tools\vision\requirements.txt") }

Write-Host "=== 4. Acceso directo ==="
$Bat = Join-Path $Root "reels-craft-studio.bat"
Run "crear reels-craft-studio.bat" {
  Set-Content -Encoding ASCII -Path $Bat -Value @"
@echo off
set PYTHONPATH=$Root\src;$Root\src\reels_craft_mcp;$Root\src\reels_craft_mcp\migrated
"$Py" -m reels_craft_mcp.studio.server %*
"@
}

Write-Host ""
if ($DryRun) { Write-Host "Simulación terminada. Nada se ha modificado."; exit 0 }
if ($Fail) { Write-Host "Terminado con avisos: el asistente te dirá cómo instalar lo que falta." } else { Write-Host "Instalación lista." }
if (-not $NoStudio) { Write-Host "Abriendo el asistente en el navegador… (cierra esta ventana para apagarlo)"; & $Bat }
