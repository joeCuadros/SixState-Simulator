# Arranque del proyecto Six-State (Windows PowerShell 5.1 o superior).
# Abre el backend (FastAPI) y el frontend (Vite) en ventanas separadas y se queda
# esperando. Al pulsar Ctrl+C aqui, o si uno de los dos procesos termina, detiene
# ambos junto con sus procesos hijos.

$ErrorActionPreference = "Stop"

# Carpeta donde vive este script (la raiz del repositorio), tambien con espacios en la ruta.
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $raiz

$pythonVenv = Join-Path $raiz ".venv\Scripts\python.exe"
$backendMain = Join-Path $raiz "backend\main.py"
$frontend = Join-Path $raiz "frontend"

if (-not (Test-Path -LiteralPath $pythonVenv)) {
    throw "No existe .venv. Ejecute primero .\instalar.ps1"
}
if (-not (Test-Path -LiteralPath (Join-Path $frontend "node_modules"))) {
    throw "Faltan las dependencias del frontend. Ejecute primero .\instalar.ps1"
}

function Detener-Arbol($proceso) {
    # taskkill /T termina tambien a los procesos hijos (por ejemplo node bajo npm).
    if ($null -ne $proceso -and -not $proceso.HasExited) {
        & taskkill.exe /PID $proceso.Id /T /F | Out-Null
    }
}

$backend = $null
$web = $null
try {
    Write-Host "Iniciando backend..." -ForegroundColor Cyan
    # Las comillas internas protegen las rutas con espacios.
    $backend = Start-Process -FilePath $pythonVenv `
        -ArgumentList ('"' + $backendMain + '"') `
        -WorkingDirectory $raiz -PassThru

    Write-Host "Iniciando frontend..." -ForegroundColor Cyan
    $web = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev" `
        -WorkingDirectory $frontend -PassThru

    Write-Host ""
    Write-Host "Backend:  http://localhost:8000  (WebSocket ws://localhost:8000/ws)"
    Write-Host "Frontend: http://localhost:5173"
    Write-Host "Pulse Ctrl+C para detener ambos." -ForegroundColor Yellow

    while (-not $backend.HasExited -and -not $web.HasExited) {
        Start-Sleep -Seconds 1
    }
    if ($backend.HasExited) { Write-Host "El backend termino (codigo $($backend.ExitCode))." -ForegroundColor Red }
    if ($web.HasExited) { Write-Host "El frontend termino (codigo $($web.ExitCode))." -ForegroundColor Red }
}
finally {
    Write-Host "Deteniendo procesos..." -ForegroundColor Cyan
    Detener-Arbol $backend
    Detener-Arbol $web
}