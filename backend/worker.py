"""
Hilo de trabajo: ejecuta SixState y publica sus eventos.

Reglas:
    - Solo un trabajo a la vez. Si llega otro mientras hay uno corriendo se lanza
      TrabajoEnCurso (sin cola).
    - Cada evento recibe un numero de secuencia creciente por trabajo, se guarda
      en memoria y se agrega a un archivo JSON lineas, y luego se entrega al
      callback 'al_emitir' (que lo reenvia a los WebSockets).

Formato de persistencia (justificacion): un archivo .json por trabajo, valido como
JSON: {"version", "trabajo_id", "estado", "parametros", "configuracion", "eventos"}.
Cada evento nuevo reescribe el archivo completo de forma atomica (se escribe un
temporal y se reemplaza con os.replace), de modo que el archivo nunca queda a medias
ni invalido. Un trabajo tiene decenas de eventos, asi que reescribir es barato.
Al arrancar se recarga el ultimo archivo legible para que un cliente nuevo recupere
el avance; un trabajo que figura como "ejecutando" se marca como fallido.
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
from six_state.config import OperacionesCuanticas
from six_state.sixstate import ResultadoSixState, SixState

_MAX_TRABAJOS_GUARDADOS = 20


class TrabajoEnCurso(Exception):
    """Se intento iniciar un trabajo mientras otro sigue en ejecucion."""


def qubits_necesarios(mensaje: str) -> int:
    """
    Cantidad de qubits de un trabajo: uno por caracter del mensaje, sin margen
    (comportamiento del sistema original). Es muy poco: solo 1 de cada 3 coincide en
    base y la mitad de esos se gasta en la muestra, asi que la clave resulta mucho mas
    corta que el mensaje y la muestra puede quedar vacia. Ambos casos se informan.
    """
    return max(1, len(mensaje))


def _mensaje_aleatorio(longitud: int) -> str:
    alfabeto = string.ascii_letters + string.digits
    return "".join(secrets.choice(alfabeto) for _ in range(longitud))


class GestorTrabajos:
    """Controla el hilo de trabajo, el historial en memoria y la persistencia."""

    def __init__(self, directorio: str, al_emitir: Callable[[Dict[str, Any]], None],
                 max_filas_tabla: Optional[int] = None):
        self.directorio = directorio
        self._al_emitir = al_emitir
        self.max_filas_tabla = max_filas_tabla  # None = tablas completas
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

    def configuracion(self) -> Dict[str, Any]:
        """Configuracion activa del servidor (se muestra en la interfaz), incluido el backend."""
        return {"max_filas_tabla": self.max_filas_tabla,
                "backend": OperacionesCuanticas.info_backend()}

    def resumen_estado(self) -> Dict[str, Any]:
        with self._lock:
            return {"trabajo_id": self.trabajo_id, "estado": self.estado,
                    "parametros": self.parametros, "eventos": len(self._historial),
                    "configuracion": self.configuracion()}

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
                "parametros": self.parametros, "mensaje": mensaje, "n_qubits": n_qubits,
                "configuracion": self.configuracion()})
            probabilidad = 1.0 if solicitud.escenario == "total" else solicitud.probabilidad_eve
            sesion = SixState(
                n_qubits=n_qubits, con_eve=solicitud.escenario != "sin_espia",
                probabilidad_eve=probabilidad, semilla=solicitud.semilla,
                salida=lambda texto: None, al_evento=self._evento_sixstate,
                max_filas_tabla=self.max_filas_tabla)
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
        elif evento["tipo"] == "traza":
            self._emitir("traza", {k: v for k, v in evento.items() if k != "tipo"})
        else:
            self._emitir("tabla", evento)

    @staticmethod
    def _resumen(r: ResultadoSixState) -> ResumenResultado:
        cifrado = None if r.mensaje_cifrado is None else "".join(map(str, r.mensaje_cifrado))
        return ResumenResultado(
            n_qubits=r.n_qubits, tamizados=len(r.indices_tamizados),
            bits_comparados=r.bits_comparados, diferencias_muestra=r.diferencias_muestra,
            abortado=r.abortado, motivo_aborto=r.motivo_aborto,
            longitud_clave=len(r.clave_alice), errores_clave_final=r.errores_clave_final,
            bits_conocidos_eve=r.bits_conocidos_eve, fallos_eve=r.fallos_eve,
            fallos_ruido=r.fallos_ruido, mensaje_original=r.mensaje_original,
            mensaje_cifrado_bits=cifrado, mensaje_descifrado=r.mensaje_descifrado,
            estado_cifrado=r.estado_cifrado, bits_mensaje=r.bits_mensaje)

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
            self._guardar()
        self._al_emitir(evento)

    def _guardar(self) -> None:
        """Escribe el trabajo completo como JSON valido, de forma atomica (temporal + replace)."""
        ruta = self._ruta(self.trabajo_id)
        documento = {"version": 1, "trabajo_id": self.trabajo_id, "estado": self.estado,
                     "parametros": self.parametros, "configuracion": self.configuracion(),
                     "eventos": self._historial}
        temporal = ruta + ".tmp"
        with open(temporal, "w", encoding="utf-8") as archivo:
            json.dump(documento, archivo, ensure_ascii=True)
        os.replace(temporal, ruta)

    def _ruta(self, trabajo_id: Optional[str]) -> str:
        return os.path.join(self.directorio, f"trabajo_{trabajo_id}.json")

    def _archivos(self) -> List[str]:
        nombres = [n for n in os.listdir(self.directorio)
                   if n.startswith("trabajo_") and n.endswith(".json")]
        return sorted(nombres)  # el id empieza con fecha: orden alfabetico = cronologico

    def _podar(self) -> None:
        """Conserva solo los ultimos _MAX_TRABAJOS_GUARDADOS archivos."""
        for nombre in self._archivos()[:-_MAX_TRABAJOS_GUARDADOS]:
            os.remove(os.path.join(self.directorio, nombre))

    def _cargar_ultimo(self) -> None:
        """Recarga el ultimo trabajo legible; si quedo en ejecucion lo marca como fallido."""
        for nombre in reversed(self._archivos()):
            try:
                with open(os.path.join(self.directorio, nombre), encoding="utf-8") as f:
                    doc = json.load(f)
                eventos = doc["eventos"]
                if not eventos:
                    continue
            except (json.JSONDecodeError, KeyError, OSError):
                continue  # archivo danado: se prueba con el anterior
            self._historial = eventos
            self.trabajo_id = doc["trabajo_id"]
            self._secuencia = eventos[-1]["secuencia"]
            self.parametros = doc.get("parametros")
            self.estado = doc.get("estado", "fallido")
            if self.estado == "ejecutando":
                self._emitir("trabajo_fallido",
                             {"error": "El servidor se reinicio durante el trabajo."},
                             estado_final="fallido")
            return
