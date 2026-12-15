"""
Punto de entrada del backend FastAPI.

Ejecutar desde la raiz del repositorio (la carpeta que contiene backend/ y six_state/):
    python backend/main.py
o bien:
    uvicorn backend.main:app --host 127.0.0.1 --port 8000

Protocolo del WebSocket /ws (mensajes JSON, ver schemas.py):
    Cliente -> servidor: {"accion": "iniciar", "parametros": {...}} o {"accion": "estado"}
    Servidor -> cliente: al conectar reenvia el historial del trabajo actual o del
    ultimo (cada evento con "historial": true), luego {"tipo": "sincronizado"} y
    despues los eventos en vivo. Solo corre un trabajo a la vez; si llega otro se
    responde con un evento "error" y no se encola.

Variables del .env que usa este modulo: SIXSTATE_API_HOST, SIXSTATE_API_PUERTO,
SIXSTATE_DATOS_DIR, SIXSTATE_CORS_ORIGENES y SIXSTATE_MAX_FILAS_TABLA (mas las de six_state).
"""

import asyncio
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)  # permite ejecutar este archivo directamente

import uvicorn  # noqa: E402
from fastapi import FastAPI, WebSocket, WebSocketDisconnect  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from backend.schemas import ComandoCliente, EventoServidor  # noqa: E402
from backend.worker import GestorTrabajos, TrabajoEnCurso  # noqa: E402
from six_state.entorno import cargar_env  # noqa: E402


class Conexion:
    """Un cliente WebSocket y su estado de sincronizacion."""

    def __init__(self, ws: WebSocket, trabajo_id: Optional[str], ultima: int):
        self.ws = ws
        self.trabajo_id = trabajo_id  # trabajo al que pertenece 'ultima'
        self.ultima = ultima          # ultima secuencia ya entregada a este cliente
        self.listo = False            # False mientras se envia el historial
        self.pendientes: List[Dict[str, Any]] = []


class Difusor:
    """Reparte los eventos del hilo de trabajo a todos los WebSockets conectados."""

    def __init__(self):
        self.conexiones: List[Conexion] = []
        self.bucle: Optional[asyncio.AbstractEventLoop] = None

    def desde_hilo(self, evento: Dict[str, Any]) -> None:
        """Callback llamado desde el hilo de trabajo: programa el envio en el bucle."""
        if self.bucle is not None and self.bucle.is_running():
            asyncio.run_coroutine_threadsafe(self.difundir(evento), self.bucle)

    async def difundir(self, evento: Dict[str, Any]) -> None:
        for c in list(self.conexiones):
            # La secuencia se reinicia en cada trabajo, por eso se compara junto al id.
            if evento["trabajo_id"] == c.trabajo_id and evento["secuencia"] <= c.ultima:
                continue  # ya lo recibio dentro del historial
            if not c.listo:
                c.pendientes.append(evento)
                continue
            await self._enviar(c, evento)

    async def _enviar(self, c: Conexion, evento: Dict[str, Any]) -> None:
        try:
            await c.ws.send_json(evento)
            if evento["trabajo_id"] != c.trabajo_id:
                c.trabajo_id, c.ultima = evento["trabajo_id"], 0
            c.ultima = max(c.ultima, evento["secuencia"])
        except Exception:
            self.quitar(c)

    def quitar(self, c: Conexion) -> None:
        if c in self.conexiones:
            self.conexiones.remove(c)


def _efimero(tipo: str, datos: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Evento que no pertenece al historial (secuencia 0), solo para un cliente."""
    return EventoServidor(tipo=tipo, datos=datos or {}).model_dump()


def crear_app(directorio_datos: Optional[str] = None) -> FastAPI:
    """Construye la aplicacion. directorio_datos permite aislar las pruebas."""
    cargar_env()
    if directorio_datos is None:
        directorio_datos = os.path.join(RAIZ, os.environ.get("SIXSTATE_DATOS_DIR", "datos_backend"))
    difusor = Difusor()
    # SIXSTATE_MAX_FILAS_TABLA: tope de filas por tabla; vacio o 0 = sin limite.
    tope = os.environ.get("SIXSTATE_MAX_FILAS_TABLA", "").strip()
    max_filas = int(tope) if tope.isdigit() and int(tope) > 0 else None
    gestor = GestorTrabajos(directorio_datos, difusor.desde_hilo, max_filas)

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        difusor.bucle = asyncio.get_running_loop()
        yield
        difusor.bucle = None

    app = FastAPI(title="Six-State QKD backend", lifespan=ciclo_de_vida)
    origenes = [o.strip() for o in os.environ.get(
        "SIXSTATE_CORS_ORIGENES", "http://localhost:5173").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origenes,
                       allow_methods=["*"], allow_headers=["*"])
    app.state.gestor = gestor
    app.state.difusor = difusor

    @app.get("/salud")
    def salud() -> Dict[str, Any]:
        """Comprobacion de vida y estado del trabajo actual."""
        return {"ok": True, **gestor.resumen_estado()}

    @app.get("/trabajo")
    def trabajo() -> Dict[str, Any]:
        """Estado y historial completo del trabajo actual o del ultimo (via HTTP)."""
        return {**gestor.resumen_estado(), "historial": gestor.snapshot()}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        # Instantanea y registro sin await intermedio: ningun evento se pierde ni se duplica.
        historial = gestor.snapshot()
        conexion = Conexion(ws, historial[-1]["trabajo_id"] if historial else None,
                            historial[-1]["secuencia"] if historial else 0)
        difusor.conexiones.append(conexion)
        try:
            for evento in historial:
                await ws.send_json({**evento, "historial": True})
            while conexion.pendientes:          # eventos que llegaron mientras se enviaba
                await difusor._enviar(conexion, conexion.pendientes.pop(0))
            conexion.listo = True
            await ws.send_json(_efimero("sincronizado", gestor.resumen_estado()))
            while True:
                await _atender(ws, await ws.receive_text(), gestor)
        except WebSocketDisconnect:
            pass
        except Exception:
            logging.getLogger("uvicorn.error").exception("Error en la conexion WebSocket")
        finally:
            difusor.quitar(conexion)

    return app


async def _atender(ws: WebSocket, texto: str, gestor: GestorTrabajos) -> None:
    """Procesa un comando del cliente; los errores se informan sin cerrar la conexion."""
    try:
        comando = ComandoCliente.model_validate(json.loads(texto))
    except json.JSONDecodeError:
        await ws.send_json(_efimero("error", {"codigo": "json_invalido",
                                              "detalle": "El mensaje no es JSON valido."}))
        return
    except ValidationError as error:
        detalle = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]
        await ws.send_json(_efimero("error", {"codigo": "comando_invalido", "detalle": detalle}))
        return
    if comando.accion == "estado":
        await ws.send_json(_efimero("estado", gestor.resumen_estado()))
        return
    try:
        # El trabajo arranca en su hilo; sus eventos llegan por el difusor.
        gestor.iniciar(comando.parametros)
    except TrabajoEnCurso as error:
        await ws.send_json(_efimero("error", {"codigo": "trabajo_en_curso", "detalle": str(error)}))


app = crear_app()


if __name__ == "__main__":
    uvicorn.run("backend.main:app",
                host=os.environ.get("SIXSTATE_API_HOST", "127.0.0.1"),
                port=int(os.environ.get("SIXSTATE_API_PUERTO", "8000")))
