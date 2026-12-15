# Instalador del proyecto Six-State (Windows PowerShell 5.1 o superior).
# Pasos: crea el entorno virtual .venv si no existe, instala las dependencias de
# Python (requirements.txt), instala las dependencias del frontend (npm install) y
# copia los .env.example a .env solo si el .env aun no existe.
# Es seguro ejecutarlo varias veces.

$ErrorActionPreference = "Stop"

# Carpeta donde vive este script (la raiz del repositorio), tambien con espacios en la ruta.
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $raiz

function Paso([string]$texto) {
    Write-Host ""
    Write-Host "==> $texto" -ForegroundColor Cyan
}

function Verificar-Salida([string]$accion) {
    # Los programas externos no lanzan excepciones: se revisa el codigo de salida.
    if ($LASTEXITCODE -ne 0) {
        throw "Fallo: $accion (codigo de salida $LASTEXITCODE)."
    }
}

# --- 1. Entorno virtual ---------------------------------------------------
$venv = Join-Path $raiz ".venv"
$pythonVenv = Join-Path $venv "Scripts\python.exe"

Paso "Entorno virtual de Python"
if (Test-Path -LiteralPath $pythonVenv) {
    Write-Host "Ya existe .venv, se reutiliza."
}
else {
    # Se prefiere el lanzador 'py' de Windows; si no existe se usa 'python'.
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv $venv
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv $venv
    }
    else {
        throw "No se encontro Python. Instale Python 3.10 o superior desde python.org y marque 'Add python.exe to PATH'."
    }
    Verificar-Salida "crear el entorno virtual"
}

# --- 2. Dependencias de Python ---------------------------------------------
Paso "Dependencias de Python (requirements.txt)"
$requisitos = Join-Path $raiz "requirements.txt"
if (-not (Test-Path -LiteralPath $requisitos)) {
    throw "No se encontro requirements.txt en la raiz del repositorio."
}
& $pythonVenv -m pip install --upgrade pip
Verificar-Salida "actualizar pip"
& $pythonVenv -m pip install -r $requisitos
Verificar-Salida "instalar requirements.txt"

# --- 3. Dependencias del frontend ------------------------------------------
Paso "Dependencias del frontend (npm install)"
$frontend = Join-Path $raiz "frontend"
# Se usa npm.cmd para no depender de la politica de ejecucion de scripts .ps1.
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw "No se encontro npm. Instale Node.js (version LTS) desde nodejs.org."
}
Push-Location -LiteralPath $frontend
try {
    & npm.cmd install
    Verificar-Salida "npm install"
}
finally {
    Pop-Location
}

# --- 4. Archivos .env --------------------------------------------------------
Paso "Archivos .env"
$pares = @(
    @{ Ejemplo = (Join-Path $raiz ".env.example"); Destino = (Join-Path $raiz ".env") },
    @{ Ejemplo = (Join-Path $frontend ".env.example"); Destino = (Join-Path $frontend ".env") }
)
foreach ($par in $pares) {
    if (Test-Path -LiteralPath $par.Destino) {
        Write-Host "Ya existe $($par.Destino), no se modifica."
    }
    elseif (Test-Path -LiteralPath $par.Ejemplo) {
        Copy-Item -LiteralPath $par.Ejemplo -Destination $par.Destino
        Write-Host "Creado $($par.Destino)"
    }
    else {
        Write-Host "No existe $($par.Ejemplo), se omite." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Instalacion terminada. Ejecute .\iniciar.ps1 para arrancar el proyecto." -ForegroundColor Green