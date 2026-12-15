"""Modelos pydantic de los mensajes que viajan por el WebSocket."""

from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field, model_validator

# Limite de bytes UTF-8 del mensaje: acota la cantidad de qubits que se simulan.
MAX_BYTES_MENSAJE = 128

Escenario = Literal["sin_espia", "parcial", "total"]


class SolicitudTrabajo(BaseModel):
    """
    Parametros de un trabajo.

    Si se entrega 'mensaje' se usa tal cual y 'longitud_mensaje' se ignora. Si no,
    el servidor genera un mensaje alfanumerico aleatorio de esa longitud.
    escenario: sin_espia (sin Eve), parcial (Eve intercepta con probabilidad
    'probabilidad_eve') o total (Eve intercepta todos los qubits).
    """

    longitud_mensaje: int = Field(4, ge=1, le=MAX_BYTES_MENSAJE)
    mensaje: Optional[str] = Field(None, min_length=1)
    escenario: Escenario = "sin_espia"
    probabilidad_eve: float = Field(0.5, gt=0.0, le=1.0)
    semilla: Optional[int] = None

    @model_validator(mode="after")
    def _validar_mensaje(self):
        if self.mensaje is not None and len(self.mensaje.encode("utf-8")) > MAX_BYTES_MENSAJE:
            raise ValueError(f"El mensaje excede {MAX_BYTES_MENSAJE} bytes en UTF-8.")
        return self


class ComandoCliente(BaseModel):
    """Mensaje que envia el cliente: iniciar un trabajo o consultar el estado."""

    accion: Literal["iniciar", "estado"]
    parametros: Optional[SolicitudTrabajo] = None

    @model_validator(mode="after")
    def _iniciar_requiere_parametros(self):
        if self.accion == "iniciar" and self.parametros is None:
            self.parametros = SolicitudTrabajo()
        return self


class EventoServidor(BaseModel):
    """
    Mensaje que envia el servidor.

    tipo: trabajo_iniciado, etapa, tabla, traza, resultado, trabajo_fallido (eventos del
    trabajo, con secuencia > 0 y guardados en el historial); sincronizado, estado,
    error (efimeros, secuencia 0). 'historial' es True cuando el evento se reenvia
    desde el historial al conectarse.
    """

    tipo: str
    trabajo_id: Optional[str] = None
    secuencia: int = 0
    datos: Dict[str, Any] = Field(default_factory=dict)
    historial: bool = False


class ResumenResultado(BaseModel):
    """Resumen final de un trabajo (no incluye los bits de la clave)."""

    n_qubits: int
    tamizados: int                 # qubits con base coincidente
    bits_comparados: int           # tamano de la muestra
    diferencias_muestra: int       # bits de la muestra en que Alice y Bob difieren
    abortado: bool
    motivo_aborto: Optional[str]
    longitud_clave: int
    errores_clave_final: int
    bits_conocidos_eve: int
    fallos_eve: int                # fallos (bases iguales, bits distintos) causados por Eve
    fallos_ruido: int              # fallos causados por ruido del backend o del canal
    mensaje_original: Optional[str]
    mensaje_cifrado_bits: Optional[str]
    mensaje_descifrado: Optional[str]
    estado_cifrado: str  # ok, clave_reutilizada, clave_insuficiente, abortado o sin_mensaje
    bits_mensaje: int
