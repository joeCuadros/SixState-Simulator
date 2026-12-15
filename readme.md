# Six-State QKD

Simulacion del protocolo de distribucion cuantica de claves Six-State sobre Qiskit, con un
backend FastAPI (WebSocket) y un panel Vite + React.

```
six_state/   logica del protocolo (Alice, Bob, Eve, SixState)
backend/     API FastAPI y WebSocket
frontend/    panel Vite + React
```

## Requisitos

- Windows con PowerShell 5.1 o superior.
- Python 3.10 o superior, con `py` o `python` en el PATH (python.org, marcar "Add python.exe to PATH").
- Node.js LTS (incluye npm), desde nodejs.org.

## Instalacion

Abra PowerShell en la carpeta del proyecto y ejecute:

```powershell
.\instalar.ps1
```

El script crea el entorno virtual `.venv` si no existe, instala `requirements.txt`, ejecuta
`npm install` en `frontend/` y copia `.env.example` a `.env` (en la raiz y en `frontend/`) solo si
el `.env` aun no existe. Se puede repetir sin problema.

Si PowerShell bloquea los scripts ("la ejecucion de scripts esta deshabilitada"), habilitelos
solo para el usuario actual:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

o ejecute un script puntual sin cambiar la politica:

```powershell
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

## Ejecucion

```powershell
.\iniciar.ps1
```

Abre el backend y el frontend en dos ventanas. Pulse Ctrl+C en la ventana principal para detener
ambos (tambien se detienen si uno de los dos termina).

| Servicio | URL |
|---|---|
| Panel (frontend) | http://localhost:5173 |
| API y salud | http://localhost:8000/salud |
| Trabajo actual con historial | http://localhost:8000/trabajo |
| WebSocket | ws://localhost:8000/ws |

El puerto y el host del backend salen del `.env` (`SIXSTATE_API_PUERTO`, `SIXSTATE_API_HOST`); si los
cambia, actualice tambien `frontend/.env`.

## Pruebas

Desde la raiz del repositorio, con el entorno virtual (cada suite por separado):

```powershell
.\.venv\Scripts\python.exe -m pytest six_state\test
.\.venv\Scripts\python.exe -m pytest backend\test
cd frontend
npm test
```

Mini ejemplo del protocolo por consola: `.\.venv\Scripts\python.exe six_state\main.py`

## Variables de entorno

`.env` (raiz, usado por `six_state` y el backend):

| Variable | Descripcion |
|---|---|
| `SIXSTATE_MODO` | `fake`: backend simulado por Qiskit. `real`: hardware de IBM (sin probar). |
| `SIXSTATE_BACKEND` | Modo fake: `aer` (sin ruido) o una clase fake como `FakeManilaV2` (con ruido). Modo real: nombre del dispositivo IBM. |
| `SIXSTATE_IBM_TOKEN` | Token de IBM Quantum, solo para el modo real. |
| `SIXSTATE_SEMILLA` | Semilla entera para resultados repetibles; vacio es aleatorio. |
| `SIXSTATE_API_HOST` | Host donde escucha el backend (por defecto `127.0.0.1`). |
| `SIXSTATE_API_PUERTO` | Puerto del backend (por defecto `8000`). |
| `SIXSTATE_DATOS_DIR` | Carpeta del historial de trabajos (`datos_backend`): un archivo `.json` por trabajo. |
| `SIXSTATE_MAX_FILAS_TABLA` | Tope de filas de la tabla de qubits; vacio o 0 = tabla completa. |
| `SIXSTATE_MODO_QUBITS` | `actual`: qubits = bits del mensaje x 6,86 (minimo 200), la clave alcanza. `original`: un qubit por caracter, sin margen; la clave casi nunca alcanza y el resultado indica "clave insuficiente". |
| `SIXSTATE_MODO_ABORTO` | `actual`: aborta si el QBER supera 12,6 %. `original`: aborta con una sola diferencia en la muestra. |
| `SIXSTATE_CORS_ORIGENES` | Origenes permitidos para las rutas HTTP, separados por comas. |

`frontend/.env`:

| Variable | Descripcion |
|---|---|
| `VITE_API_URL` | URL base del backend (por defecto `http://localhost:8000`). |
| `VITE_WS_URL` | URL del WebSocket (por defecto `ws://localhost:8000/ws`). |

Para abrir el panel desde otro dispositivo de la red, ponga la IP de este equipo en esas dos
variables (o dejelas vacias para usar el host con el que se abre el panel) y agregue el origen del
panel, por ejemplo `http://192.168.1.20:5173`, a `SIXSTATE_CORS_ORIGENES`.

## Seguimiento didactico

En el panel, elija un qubit (numero o pulsando su fila en la tabla) para verlo paso a paso: Alice, Eve, Bob,
tamizado, muestra de QBER y clave. Los pasos en rojo marcan donde fallo y por que (por ejemplo, Eve midio en
una base distinta). El panel tambien muestra el modo activo del servidor y un glosario.

Los archivos `.env` no deben subirse al repositorio si contienen un token real.
