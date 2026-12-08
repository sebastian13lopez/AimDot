# Genera dist\AimDot.exe: ejecuta las pruebas y, si pasan, compila con PyInstaller.
# Uso (desde la carpeta del proyecto):  .\build.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $env:USERPROFILE ".venvs\AimDot\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Creando el entorno virtual en $env:USERPROFILE\.venvs\AimDot..."
    python -m venv (Join-Path $env:USERPROFILE ".venvs\AimDot")
}
& $python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias." }

Write-Host "Ejecutando pruebas..."
& $python -m pytest -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { throw "Hay pruebas que fallan: no se compila." }

Write-Host "Compilando AimDot.exe..."
& $python -m PyInstaller AimDot.spec --clean --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló." }

$exe = Get-Item "dist\AimDot.exe"
Write-Host ("Listo: {0} ({1:N1} MB)" -f $exe.FullName, ($exe.Length / 1MB))
