<#
.SYNOPSIS
  Instala fotograma en un entorno virtual (.venv) en la raiz del repositorio.
.DESCRIPTION
  Busca Python 3.10 o mayor, crea .venv si no existe, actualiza pip, instala fotograma con el
  extra "video" (transcripcion y capturas) y "dev" (pruebas), revisa ffmpeg y corre
  "fotograma doctor". No instala ffmpeg por su cuenta: solo dice como hacerlo.
.PARAMETER SinVideo
  Instala solo ".[dev]" (sin faster-whisper ni claude-real-video, que pesan bastante).
#>
param(
    [switch]$SinVideo
)

$ErrorActionPreference = "Stop"

# La raiz es la carpeta padre de este script, se llame desde donde se llame.
$raiz = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $raiz ".venv"
$pythonVenv = Join-Path $venv "Scripts\python.exe"

function Probar-Python($ejecutable, $argumentos) {
    # Devuelve $true si el interprete existe y es 3.10 o mayor.
    try {
        $salida = & $ejecutable @argumentos -c "import sys; print(int(sys.version_info >= (3, 10)))" 2>$null
        return ($LASTEXITCODE -eq 0 -and "$salida".Trim() -eq "1")
    } catch {
        return $false
    }
}

$python = $null
$pyArgs = @()
if ((Get-Command py -ErrorAction SilentlyContinue) -and (Probar-Python "py" @("-3"))) {
    $python = "py"
    $pyArgs = @("-3")
} elseif ((Get-Command python -ErrorAction SilentlyContinue) -and (Probar-Python "python" @())) {
    $python = "python"
}
if (-not $python -and -not (Test-Path $pythonVenv)) {
    Write-Host "[FALTA] No encuentro Python 3.10 o mayor." -ForegroundColor Red
    Write-Host "        Instalalo con: winget install Python.Python.3.12   (y abre otra terminal)"
    exit 1
}

if (Test-Path $pythonVenv) {
    Write-Host "[ OK ] Se reutiliza el entorno virtual existente: $venv"
} else {
    Write-Host "Creando el entorno virtual en $venv ..."
    & $python @pyArgs -m venv $venv
    if ($LASTEXITCODE -ne 0) { Write-Host "[FALTA] No se pudo crear el entorno virtual." -ForegroundColor Red; exit 1 }
}

Write-Host "Actualizando pip ..."
& $pythonVenv -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Write-Host "[FALTA] No se pudo actualizar pip." -ForegroundColor Red; exit 1 }

if ($SinVideo) {
    $extras = ".[dev]"
} else {
    $extras = ".[video,dev]"
}
Write-Host "Instalando fotograma ($extras) ..."
Push-Location $raiz
try {
    & $pythonVenv -m pip install -e $extras
    if ($LASTEXITCODE -ne 0) { Write-Host "[FALTA] Fallo la instalacion de fotograma." -ForegroundColor Red; exit 1 }
} finally {
    Pop-Location
}

# ffmpeg: solo se avisa. winget lo deja fuera del PATH de la terminal ya abierta, pero fotograma
# lo encuentra igual en la carpeta de winget.
$tieneFfmpeg = [bool](Get-Command ffmpeg -ErrorAction SilentlyContinue)
if (-not $tieneFfmpeg) {
    $enWinget = Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet") -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($enWinget) { $tieneFfmpeg = $true }
}
if ($tieneFfmpeg) {
    Write-Host "[ OK ] ffmpeg encontrado."
} else {
    Write-Host "[AVISO] No encuentro ffmpeg. Instalalo con:" -ForegroundColor Yellow
    Write-Host "        winget install Gyan.FFmpeg"
    Write-Host "        y abre otra terminal."
}

Write-Host ""
Write-Host "Comprobando la instalacion ..."
Push-Location $raiz
try {
    & $pythonVenv -m fotograma doctor
    $codigo = $LASTEXITCODE
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "Para usar fotograma en esta terminal: $venv\Scripts\Activate.ps1"
exit $codigo
