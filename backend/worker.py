"""
Hilo de trabajo: ejecuta SixState y publica sus eventos.

Reglas:
    - Solo un trabajo a la vez. Si llega otro mientras hay uno corriendo se lanza
      TrabajoEnCurso (sin cola).
    - Cada evento recibe un numero de secuencia creciente por trabajo, se guarda
      en memoria y se agrega a un archivo JSON lineas, y luego se entrega al
      callback 'al_emitir' (que lo reenvia a los WebSockets).

Formato de persistencia (justificacion): un archivo .jsonl por trabajo, una linea
JSON por evento, escrito en modo append y con flush por linea. Los eventos
contienen tablas anidadas que un CSV plano no puede representar sin perder
estructura, y el modo append evita reescribir el archivo y resiste cortes de
energia (a lo sumo se pierde la ultima linea). Al arrancar, el ultimo trabajo se
recarga para que un cliente nuevo recupere el avance.
"""

import json
import math
import os
import secrets
import string
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from backend.schemas import ResumenResultado, SolicitudTrabajo
from six_state.sixstate import ResultadoSixState, SixState

# Fraccion esperada de clave util por qubit: 1/3 de coincidencia de bases por
# (1 - fraccion de muestra 0.3). Se usa para dimensionar n_qubits.
_RENDIMIENTO_CLAVE = (1 / 3) * 0.7
_MARGEN = 1.6
_MIN_QUBITS = 200
_MAX_TRABAJOS_GUARDADOS = 20


class TrabajoEnCurso(Exception):
    """Se intento iniciar un trabajo mientras otro sigue en ejecucion."""


def qubits_necesarios(mensaje: str) -> int:
    """Cantidad de qubits para que la clave alcance, con margen, para cifrar el mensaje."""
    bits = 8 * len(mensaje.encode("utf-8"))
    return max(_MIN_QUBITS, math.ceil(bits / _RENDIMIENTO_CLAVE * _MARGEN))


def _mensaje_aleatorio(longitud: int) -> str:
    alfabeto = string.ascii_letters + string.digits
    return "".join(secrets.choice(alfabeto) for _ in range(longitud))


class GestorTrabajos:
    """Controla el hilo de trabajo, el historial en memoria y la persistencia."""

    def __init__(self, directorio: str, al_emitir: Callable[[Dict[str, Any]], None]):
        self.directorio = directorio
        self._al_emitir = al_emitir
        self._lock = threading.Lock()
        self._hilo: Optional[threading.Thread] = None
        self.trabajo_id: Optional[str] = None
        self.estado: str = "inactivo"   # inactivo, ejecutando, completado, abortado, fallido
        self.parametros: Optional[Dict[str, Any]] = None
        self._historial: List[Dict[str, Any]] = []
        self._secuencia = 0
        os.makedirs(self.directorio, exist_ok=True)
        self._cargar_ultimo()

    # ------------------------------------------------------------------
    # Consulta
    # ------------------------------------------------------------------
    def ocupado(self) -> bool:
        return self._hilo is not None and self._hilo.is_alive()

    def snapshot(self) -> List[Dict[str, Any]]:
        """Copia del historial del trabajo actual o del ultimo."""
        with self._lock:
            return list(self._historial)

    def resumen_estado(self) -> Dict[str, Any]:
        with self._lock:
            return {"trabajo_id": self.trabajo_id, "estado": self.estado,
                    "parametros": self.parametros, "eventos": len(self._historial)}

    def esperar(self, timeout: float = 60.0) -> None:
        """Bloquea hasta que termine el hilo actual (uso en pruebas)."""
        hilo = self._hilo
        if hilo is not None:
            hilo.join(timeout)

    # ------------------------------------------------------------------
    # Ejecucion
    # ------------------------------------------------------------------
    def iniciar(self, solicitud: SolicitudTrabajo) -> str:
        """Arranca un trabajo en un hilo nuevo; lanza TrabajoEnCurso si hay otro activo."""
        hilo = self._hilo
        if hilo is not None and hilo.is_alive() and self.estado != "ejecutando":
            hilo.join(2.0)  # el hilo ya emitio su evento final y esta cerrando
        with self._lock:
            if self.ocupado():
                raise TrabajoEnCurso("Ya hay un trabajo en ejecucion.")
            self.trabajo_id = time.strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(2)
            self.estado = "ejecutando"
            self.parametros = solicitud.model_dump()
            self._historial = []
            self._secuencia = 0
            self._hilo = threading.Thread(target=self._correr, args=(solicitud,),
                                          name=f"trabajo-{self.trabajo_id}", daemon=True)
            trabajo_id = self.trabajo_id
        self._podar()
        self._hilo.start()
        return trabajo_id

    def _correr(self, solicitud: SolicitudTrabajo) -> None:
        """Cuerpo del hilo: ejecuta SixState y emite cada evento."""
        try:
            mensaje = solicitud.mensaje or _mensaje_aleatorio(solicitud.longitud_mensaje)
            n_qubits = qubits_necesarios(mensaje)
            self._emitir("trabajo_iniciado", {
                "parametros": self.parametros, "mensaje": mensaje, "n_qubits": n_qubits})
            probabilidad = 1.0 if solicitud.escenario == "total" else solicitud.probabilidad_eve
            sesion = SixState(
                n_qubits=n_qubits, con_eve=solicitud.escenario != "sin_espia",
                probabilidad_eve=probabilidad, semilla=solicitud.semilla,
                salida=lambda texto: None, al_evento=self._evento_sixstate)
            resultado = sesion.ejecutar(mensaje=mensaje, mostrar=True)
            self._emitir("resultado", self._resumen(resultado).model_dump(),
                         estado_final="abortado" if resultado.abortado else "completado")
        except Exception as error:  # el hilo nunca debe morir sin avisar
            self._emitir("trabajo_fallido", {"error": f"{type(error).__name__}: {error}"},
                         estado_final="fallido")

    def _evento_sixstate(self, evento: Dict[str, Any]) -> None:
        """Traduce un evento de SixState a un evento del backend."""
        if evento["tipo"] == "etapa":
            self._emitir("etapa", {"nombre": evento["nombre"]})
        else:
            self._emitir("tabla", evento)

    @staticmethod
    def _resumen(r: ResultadoSixState) -> ResumenResultado:
        cifrado = None if r.mensaje_cifrado is None else "".join(map(str, r.mensaje_cifrado))
        return ResumenResultado(
            n_qubits=r.n_qubits, tamizados=len(r.indices_tamizados),
            muestra=len(r.indices_muestra), qber=r.qber, abortado=r.abortado,
            motivo_aborto=r.motivo_aborto, longitud_clave=len(r.clave_alice),
            errores_clave_final=r.errores_clave_final,
            bits_conocidos_eve=r.bits_conocidos_eve, mensaje_original=r.mensaje_original,
            mensaje_cifrado_bits=cifrado, mensaje_descifrado=r.mensaje_descifrado)

    # ------------------------------------------------------------------
    # Eventos y persistencia
    # ------------------------------------------------------------------
    def _emitir(self, tipo: str, datos: Dict[str, Any],
                estado_final: Optional[str] = None) -> None:
        """
        Asigna secuencia, guarda en memoria y disco, y entrega al callback. Si se
        indica estado_final (evento terminal) el estado cambia en el mismo paso,
        para que un cliente que ve el resultado ya pueda iniciar otro trabajo.
        """
        with self._lock:
            if estado_final is not None:
                self.estado = estado_final
            self._secuencia += 1
            evento = {"tipo": tipo, "trabajo_id": self.trabajo_id,
                      "secuencia": self._secuencia, "datos": datos, "historial": False}
            self._historial.append(evento)
            with open(self._ruta(self.trabajo_id), "a", encoding="utf-8") as archivo:
                archivo.write(json.dumps(evento, ensure_ascii=True) + "\n")
                archivo.flush()
        self._al_emitir(evento)

    def _ruta(self, trabajo_id: Optional[str]) -> str:
        return os.path.join(self.directorio, f"trabajo_{trabajo_id}.jsonl")

    def _archivos(self) -> List[str]:
        nombres = [n for n in os.listdir(self.directorio)
                   if n.startswith("trabajo_") and n.endswith(".jsonl")]
        return sorted(nombres)  # el id empieza con fecha: orden alfabetico = cronologico

    def _podar(self) -> None:
        """Conserva solo los ultimos _MAX_TRABAJOS_GUARDADOS archivos."""
        for nombre in self._archivos()[:-_MAX_TRABAJOS_GUARDADOS]:
            os.remove(os.path.join(self.directorio, nombre))

    def _cargar_ultimo(self) -> None:
        """Recarga el ultimo trabajo guardado; si quedo a medias lo marca como fallido."""
        archivos = self._archivos()
        if not archivos:
            return
        eventos = []
        with open(os.path.join(self.directorio, archivos[-1]), encoding="utf-8") as f:
            for linea in f:
                try:
                    eventos.append(json.loads(linea))
                except json.JSONDecodeError:
                    break  # ultima linea truncada por un corte
        if not eventos:
            return
        self._historial = eventos
        self.trabajo_id = eventos[0]["trabajo_id"]
        self._secuencia = eventos[-1]["secuencia"]
        self.parametros = eventos[0]["datos"].get("parametros")
        tipos = [e["tipo"] for e in eventos]
        if "trabajo_fallido" in tipos:
            self.estado = "fallido"
        elif "resultado" in tipos:
            self.estado = "abortado" if eventos[tipos.index("resultado")]["datos"]["abortado"] \
                else "completado"
        else:
            self._emitir("trabajo_fallido", {"error": "El servidor se reinicio durante el trabajo."},
                         estado_final="fallido")
