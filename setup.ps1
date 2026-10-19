# Crea .venv (si no existe) e instala dependencias + navegador de Playwright.
# Uso: .\setup.ps1            (solo dependencias)
#      .\setup.ps1 -Browser   (además descarga chromium para Playwright)
param([switch]$Browser)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creando .venv..."
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno virtual (¿Python 3.11+ en el PATH?)" }
} else {
    Write-Host ".venv ya existe, se reutiliza."
}

$py = ".venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de dependencias" }

if ($Browser) {
    & $py -m playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw "Falló la instalación de chromium" }
}

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Creado .env desde .env.example: rellena HOYMILES_USER y HOYMILES_PASSWORD."
}

Write-Host "Listo. Activa el entorno con: .venv\Scripts\Activate.ps1"
