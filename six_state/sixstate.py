"""
Orquestador del protocolo Six-State QKD.

Flujo completo de una sesion:
    1. Alice prepara n qubits (bits y bases aleatorios).
    2. Canal cuantico: ruido opcional y espia opcional (Eve).
    3. Bob mide cada qubit en una base aleatoria.
    4. Tamizado (sifting): por el canal clasico se comparan las bases y se
       conservan las posiciones donde coinciden (esperado: 1/3 del total).
    5. Muestra para QBER: se sacrifica una fraccion de la clave tamizada, se
       compara publicamente y se estima la tasa de error.
    6. Decision: si el QBER supera el umbral (o la muestra es inutil) se aborta.
    7. Si no se aborta, la clave restante cifra y descifra un mensaje (XOR).

Limitaciones deliberadas: no hay correccion de errores ni amplificacion de
privacidad, y el cifrado es una libreta de un solo uso sobre la clave cruda.

Salida para interfaces: todos los metodos print_* pasan por _print_table, que
emite el texto mediante la funcion 'salida' y guarda un evento estructurado en
self.eventos. Un backend WebSocket puede usar ambos: pasar su propia funcion de
salida o leer self.eventos (diccionarios serializables a JSON).
"""

import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .alice import Alice
from .bob import Bob
from .config import OperacionesCuanticas
from .eve import Eve

# Umbral de QBER para Six-State: la literatura da ~12.6 % como tolerancia
# asintotica de seguridad. Se usa como valor por defecto, configurable.
UMBRAL_QBER_POR_DEFECTO = 0.126


@dataclass
class ResultadoSixState:
    """Resultado de una sesion completa del protocolo."""

    n_qubits: int
    indices_tamizados: List[int]
    indices_muestra: List[int]
    qber: Optional[float]
    abortado: bool
    motivo_aborto: Optional[str]
    clave_alice: List[int] = field(default_factory=list)
    clave_bob: List[int] = field(default_factory=list)
    errores_clave_final: int = 0
    bits_conocidos_eve: int = 0
    mensaje_original: Optional[str] = None
    mensaje_cifrado: Optional[List[int]] = None
    mensaje_descifrado: Optional[str] = None


class SixState:
    """Ejecuta una sesion Six-State coordinando Alice, Bob y (opcional) Eve."""

    def __init__(self, n_qubits: int = 200, con_eve: bool = False,
                 probabilidad_eve: float = 1.0, ruido: float = 0.0,
                 fraccion_muestra: float = 0.3,
                 umbral_qber: float = UMBRAL_QBER_POR_DEFECTO,
                 semilla: Optional[int] = None,
                 salida: Callable[[str], None] = print,
                 al_evento: Optional[Callable[[Dict[str, Any]], None]] = None):
        if n_qubits <= 0:
            raise ValueError("n_qubits debe ser positivo.")
        if not 0.0 < fraccion_muestra < 1.0:
            raise ValueError("fraccion_muestra debe estar entre 0 y 1 (exclusivo).")
        self.n_qubits = n_qubits
        self.ruido = ruido
        self.fraccion_muestra = fraccion_muestra
        self.umbral_qber = umbral_qber
        self._salida = salida
        # Callback opcional que recibe, en el momento en que ocurren, las tablas
        # (mismos diccionarios de self.eventos) y los avisos de etapa
        # ({"tipo": "etapa", "nombre": ...}). Pensado para el backend WebSocket.
        self._al_evento = al_evento
        self.eventos: List[Dict[str, Any]] = []

        # Una sola semilla controla todo: Qiskit, el ruido y los participantes.
        if semilla is not None:
            OperacionesCuanticas.configurar(semilla=semilla)
        self._rng = random.Random(semilla)
        self.alice = Alice(self._rng)
        self.bob = Bob(self._rng)
        self.eve: Optional[Eve] = Eve(self._rng, probabilidad_eve) if con_eve else None

    # ------------------------------------------------------------------
    # Ejecucion
    # ------------------------------------------------------------------
    def ejecutar(self, mensaje: Optional[str] = None,
                 mostrar: bool = True) -> ResultadoSixState:
        """
        Corre el protocolo completo. Si 'mensaje' se entrega y la clave alcanza,
        se cifra con Alice y se descifra con Bob. 'mostrar' controla los print_*.
        """
        self.eventos = []
        self._etapa("preparacion")
        qubits = self.alice.preparar_qubits(self.n_qubits)
        qubits = OperacionesCuanticas.aplicar_ruido(qubits, self.ruido)
        if self.eve is not None:
            self._etapa("interceptacion")
            qubits = self.eve.interceptar(qubits)
        self._etapa("medicion")
        self.bob.medir_qubits(qubits)

        self._etapa("tamizado_y_qber")
        tamizados = self._tamizar()
        muestra, qber = self._muestrear_qber(tamizados)
        resultado = ResultadoSixState(
            n_qubits=self.n_qubits, indices_tamizados=tamizados,
            indices_muestra=muestra, qber=qber, abortado=False, motivo_aborto=None)

        motivo = self._decidir_aborto(muestra, qber)
        if motivo:
            resultado.abortado = True
            resultado.motivo_aborto = motivo
        else:
            self._extraer_clave(resultado, tamizados, muestra)
            if mensaje is not None:
                self._procesar_mensaje(resultado, mensaje)

        if mostrar:
            self._mostrar(resultado)
        return resultado

    # ------------------------------------------------------------------
    # Pasos del protocolo
    # ------------------------------------------------------------------
    def _tamizar(self) -> List[int]:
        """Compara bases publicamente y devuelve las posiciones coincidentes."""
        bases_a = self.alice.revelar_bases()
        bases_b = self.bob.revelar_bases()
        return [i for i in range(self.n_qubits) if bases_a[i] == bases_b[i]]

    def _muestrear_qber(self, tamizados: List[int]):
        """
        Elige al azar una fraccion de las posiciones tamizadas, compara los bits
        de Alice y Bob en ellas y calcula QBER = errores / tamano de la muestra.
        Devuelve (indices_muestra, qber); qber es None si no hay muestra.
        """
        k = int(len(tamizados) * self.fraccion_muestra)
        if k == 0:
            return [], None
        muestra = sorted(self._rng.sample(tamizados, k))
        errores = sum(1 for i in muestra if self.alice.bits[i] != self.bob.bits[i])
        return muestra, errores / k

    def _decidir_aborto(self, muestra: List[int], qber: Optional[float]) -> Optional[str]:
        """Devuelve el motivo de aborto o None si el protocolo puede continuar."""
        if qber is None:
            return "Muestra vacia: no hay datos para estimar el QBER."
        if qber > self.umbral_qber:
            return (f"QBER {qber:.1%} supera el umbral {self.umbral_qber:.1%}: "
                    "posible espionaje o canal demasiado ruidoso.")
        return None

    def _extraer_clave(self, res: ResultadoSixState, tamizados: List[int],
                       muestra: List[int]) -> None:
        """La clave son las posiciones tamizadas que no se revelaron en la muestra."""
        usados = set(muestra)
        clave_idx = [i for i in tamizados if i not in usados]
        res.clave_alice = [self.alice.bits[i] for i in clave_idx]
        res.clave_bob = [self.bob.bits[i] for i in clave_idx]
        res.errores_clave_final = sum(
            1 for a, b in zip(res.clave_alice, res.clave_bob) if a != b)
        if self.eve is not None:
            res.bits_conocidos_eve = self.eve.bits_conocidos(
                clave_idx, self.alice.bits, self.alice.bases)

    def _procesar_mensaje(self, res: ResultadoSixState, mensaje: str) -> None:
        """Cifra con la clave de Alice y descifra con la de Bob si la clave alcanza."""
        res.mensaje_original = mensaje
        try:
            res.mensaje_cifrado = self.alice.cifrar(mensaje, res.clave_alice)
        except ValueError:
            res.mensaje_cifrado = None
            return
        res.mensaje_descifrado = self.bob.descifrar(res.mensaje_cifrado, res.clave_bob)

    def _etapa(self, nombre: str) -> None:
        """Avisa al callback al_evento que comienza una etapa (no se guarda en eventos)."""
        if self._al_evento is not None:
            self._al_evento({"tipo": "etapa", "nombre": nombre})

    # ------------------------------------------------------------------
    # Salida (reutilizable desde un futuro backend WebSocket)
    # ------------------------------------------------------------------
    @staticmethod
    def _formatear_tabla(titulo: str, columnas: List[str], filas: List[List[Any]]) -> str:
        """Construye una tabla de texto con columnas alineadas."""
        celdas = [[str(c) for c in fila] for fila in filas]
        anchos = [max([len(columnas[j])] + [len(f[j]) for f in celdas])
                  for j in range(len(columnas))]
        linea = "+-" + "-+-".join("-" * a for a in anchos) + "-+"
        def fmt(fila):
            return "| " + " | ".join(c.ljust(a) for c, a in zip(fila, anchos)) + " |"
        partes = [titulo, linea, fmt(columnas), linea] + [fmt(f) for f in celdas] + [linea]
        return "\n".join(partes)

    def _print_table(self, tipo: str, titulo: str, columnas: List[str],
                     filas: List[List[Any]]) -> None:
        """Emite una tabla: la imprime/envia por 'salida' y registra el evento estructurado."""
        evento = {"tipo": tipo, "titulo": titulo, "columnas": columnas, "filas": filas}
        self.eventos.append(evento)
        if self._al_evento is not None:
            self._al_evento(evento)
        self._salida(self._formatear_tabla(titulo, columnas, filas))

    def _print_qubits(self, limite: int = 20) -> None:
        """Tabla paso a paso: bits/bases de Alice, Eve (si existe) y Bob."""
        columnas = ["#", "Alice bit", "Alice base"]
        if self.eve is not None:
            columnas += ["Eve base", "Eve bit"]
        columnas += ["Bob base", "Bob bit"]
        filas = []
        for i in range(min(limite, self.n_qubits)):
            fila = [i, self.alice.bits[i], self.alice.bases[i]]
            if self.eve is not None:
                if self.eve.interceptado[i]:
                    fila += [self.eve.bases[i], self.eve.bits[i]]
                else:
                    fila += ["-", "-"]
            fila += [self.bob.bases[i], self.bob.bits[i]]
            filas.append(fila)
        self._print_table("qubits", f"Transmision (primeros {len(filas)} de {self.n_qubits})",
                          columnas, filas)

    def _print_tamizado(self, res: ResultadoSixState, limite: int = 20) -> None:
        """Tabla de posiciones donde las bases de Alice y Bob coinciden."""
        filas = [[i, self.alice.bases[i], self.alice.bits[i], self.bob.bits[i],
                  "error" if self.alice.bits[i] != self.bob.bits[i] else "ok"]
                 for i in res.indices_tamizados[:limite]]
        self._print_table(
            "tamizado",
            f"Tamizado: {len(res.indices_tamizados)} de {self.n_qubits} posiciones coinciden",
            ["#", "Base", "Alice bit", "Bob bit", "Estado"], filas)

    def _print_qber(self, res: ResultadoSixState) -> None:
        """Tabla con la estimacion del QBER y la decision tomada."""
        qber = "n/d" if res.qber is None else f"{res.qber:.2%}"
        decision = f"ABORTADO: {res.motivo_aborto}" if res.abortado else "Continua"
        self._print_table(
            "qber", "Estimacion de QBER", ["Concepto", "Valor"],
            [["Tamano de la muestra", len(res.indices_muestra)],
             ["QBER", qber], ["Umbral", f"{self.umbral_qber:.2%}"],
             ["Decision", decision]])

    def _print_clave(self, res: ResultadoSixState) -> None:
        """Tabla resumen de la clave final obtenida."""
        self._print_table(
            "clave", "Clave final", ["Concepto", "Valor"],
            [["Longitud (bits)", len(res.clave_alice)],
             ["Diferencias Alice/Bob", res.errores_clave_final],
             ["Bits que Eve conoce", res.bits_conocidos_eve if self.eve else "sin Eve"]])

    def _print_mensaje(self, res: ResultadoSixState) -> None:
        """Tabla con el mensaje original, el cifrado y el resultado de Bob."""
        if res.mensaje_cifrado is None:
            valor_cifrado = "clave insuficiente"
        else:
            cifrado = "".join(map(str, res.mensaje_cifrado))
            valor_cifrado = cifrado if len(cifrado) <= 48 else cifrado[:48] + "..."
        self._print_table(
            "mensaje", "Mensaje", ["Concepto", "Valor"],
            [["Original", res.mensaje_original], ["Cifrado (bits)", valor_cifrado],
             ["Descifrado por Bob", res.mensaje_descifrado]])

    def _mostrar(self, res: ResultadoSixState) -> None:
        """Imprime todas las tablas relevantes de una sesion."""
        self._print_qubits()
        self._print_tamizado(res)
        self._print_qber(res)
        if not res.abortado:
            self._print_clave(res)
            if res.mensaje_original is not None:
                self._print_mensaje(res)
