"""
Configuracion y operaciones cuanticas del protocolo Six-State.

Este modulo centraliza todo lo que toca "fisica cuantica": preparar un qubit en
una de las seis polarizaciones (tres bases x dos valores) y medirlo en una base.
El resto del paquete (Alice, Bob, Eve, SixState) solo llama a esta clase y nunca
sabe si por debajo hay una simulacion simple o un circuito de Qiskit.

La configuracion no vive en variables globales de archivo: se lee del archivo
.env de la raiz del repositorio (ver entorno.py y .env.example):
    SIXSTATE_MODO=fake: simulacion estadistica propia, sin dependencias (por defecto).
    SIXSTATE_MODO=real: circuitos de Qiskit, ejecutados en el backend elegido con
        SIXSTATE_BACKEND: "aer" (simulador ideal), "fake:<Clase>" (modelo de ruido
        de un backend fake de la libreria, p. ej. fake:FakeManilaV2) o "ibm:<nombre>"
        (hardware de IBM con SIXSTATE_IBM_TOKEN; implementado, sin probar).
Tambien se puede cambiar por codigo con OperacionesCuanticas.configurar(...).

Bases del protocolo Six-State (los 6 estados son los ejes de la esfera de Bloch):
    Z: |0>  (bit 0)  y |1>  (bit 1)
    X: |+>  (bit 0)  y |-> (bit 1)
    Y: |+i> (bit 0)  y |-i> (bit 1)
"""

import random
from dataclasses import dataclass
from typing import Any, List, Optional

from .entorno import leer_configuracion

BASES = ("Z", "X", "Y")
MODOS_VALIDOS = ("fake", "real")


@dataclass
class Qubit:
    """
    Qubit en transito por el canal cuantico.

    base y bit describen el estado con el que fue preparado. En modo "real" se
    guarda ademas el circuito de Qiskit que lo prepara; en modo "fake" circuito
    es None y la informacion de (base, bit) es suficiente para simular.
    """

    base: str
    bit: int
    circuito: Optional[Any] = None


class OperacionesCuanticas:
    """Fachada unica de operaciones cuanticas; delega en el modo global activo."""

    _rng: random.Random = random.Random()
    _backend: Any = None          # backend de Qiskit usado en modo "real"
    _modo: Optional[str] = None   # None hasta cargar la configuracion del entorno
    _backend_spec: str = "aer"
    _ibm_token: str = ""
    _shots: int = 1               # cada qubit se mide una sola vez (no se puede clonar)

    # ------------------------------------------------------------------
    # Configuracion
    # ------------------------------------------------------------------
    @classmethod
    def _cargar_entorno(cls) -> None:
        """Lee .env/entorno la primera vez que se necesita la configuracion."""
        if cls._modo is None:
            conf = leer_configuracion()
            cls._validar_modo(conf.modo)
            cls._modo = conf.modo
            cls._backend_spec = conf.backend
            cls._ibm_token = conf.ibm_token
            if conf.semilla is not None:
                cls._rng = random.Random(conf.semilla)

    @staticmethod
    def _validar_modo(modo: str) -> None:
        if modo not in MODOS_VALIDOS:
            raise ValueError(f"Modo invalido '{modo}'. Use uno de {MODOS_VALIDOS}.")

    @classmethod
    def configurar(cls, modo: Optional[str] = None, backend: Any = None,
                   semilla: Optional[int] = None) -> None:
        """
        Cambia la configuracion por codigo (tiene prioridad sobre el .env).

        modo:    "fake" o "real". Si es None se conserva el actual.
        backend: objeto backend de Qiskit para el modo real.
        semilla: reinicia el generador aleatorio para obtener resultados repetibles.
        """
        cls._cargar_entorno()
        if modo is not None:
            cls._validar_modo(modo)
            cls._modo = modo
        if backend is not None:
            cls._backend = backend
        if semilla is not None:
            cls._rng = random.Random(semilla)

    @classmethod
    def recargar_entorno(cls) -> None:
        """Descarta la configuracion actual y vuelve a leer el .env."""
        cls._modo = None
        cls._backend = None
        cls._cargar_entorno()

    @classmethod
    def modo(cls) -> str:
        """Devuelve el modo activo ("fake" o "real")."""
        cls._cargar_entorno()
        return cls._modo

    @classmethod
    def rng(cls) -> random.Random:
        """Generador aleatorio compartido por el modo fake y por el ruido de canal."""
        return cls._rng

    # ------------------------------------------------------------------
    # Preparacion
    # ------------------------------------------------------------------
    @classmethod
    def preparar(cls, bit: int, base: str) -> Qubit:
        """Prepara un qubit con el valor 'bit' codificado en la base 'base'."""
        if base not in BASES:
            raise ValueError(f"Base invalida '{base}'.")
        if bit not in (0, 1):
            raise ValueError("El bit debe ser 0 o 1.")
        if cls.modo() == "real":
            return Qubit(base, bit, cls._circuito_preparacion(bit, base))
        return Qubit(base, bit)

    @classmethod
    def preparar_lote(cls, bits: List[int], bases: List[str]) -> List[Qubit]:
        """Prepara una lista de qubits (bits[i] codificado en bases[i])."""
        if len(bits) != len(bases):
            raise ValueError("bits y bases deben tener la misma longitud.")
        return [cls.preparar(b, ba) for b, ba in zip(bits, bases)]

    # ------------------------------------------------------------------
    # Medicion
    # ------------------------------------------------------------------
    @classmethod
    def medir_lote(cls, qubits: List[Qubit], bases: List[str]) -> List[int]:
        """
        Mide cada qubit en la base indicada y devuelve los bits obtenidos.

        La medicion es destructiva: tras medir, el qubit original deja de ser
        util. Si se mide en la misma base de preparacion el resultado es
        determinista; en otra base es 0 o 1 con probabilidad 1/2.
        """
        if len(qubits) != len(bases):
            raise ValueError("qubits y bases deben tener la misma longitud.")
        if cls.modo() == "real":
            return cls._medir_real(qubits, bases)
        return [cls._medir_fake(q, b) for q, b in zip(qubits, bases)]

    @classmethod
    def _medir_fake(cls, qubit: Qubit, base: str) -> int:
        """Simulacion estadistica: misma base devuelve el bit, otra base es azar."""
        if base not in BASES:
            raise ValueError(f"Base invalida '{base}'.")
        if qubit.base == base:
            return qubit.bit
        return cls._rng.randint(0, 1)

    # ------------------------------------------------------------------
    # Ruido del canal
    # ------------------------------------------------------------------
    @classmethod
    def aplicar_ruido(cls, qubits: List[Qubit], probabilidad: float) -> List[Qubit]:
        """
        Canal despolarizante simplificado: con la probabilidad dada, cada qubit
        es reemplazado por un estado aleatorio (base y bit al azar). Genera
        errores observables en el QBER aun sin espia.
        """
        if not 0.0 <= probabilidad <= 1.0:
            raise ValueError("La probabilidad de ruido debe estar entre 0 y 1.")
        if probabilidad == 0.0:
            return qubits
        resultado = []
        for q in qubits:
            if cls._rng.random() < probabilidad:
                q = cls.preparar(cls._rng.randint(0, 1), cls._rng.choice(BASES))
            resultado.append(q)
        return resultado

    # ------------------------------------------------------------------
    # Modo real (Qiskit)
    # ------------------------------------------------------------------
    @staticmethod
    def _circuito_preparacion(bit: int, base: str):
        """Circuito de 1 qubit que deja el estado correspondiente a (bit, base)."""
        from qiskit import QuantumCircuit  # importacion diferida: solo modo real

        qc = QuantumCircuit(1, 1)
        if bit == 1:
            qc.x(0)          # |0> -> |1>
        if base == "X":
            qc.h(0)          # |0>,|1> -> |+>,|->
        elif base == "Y":
            qc.h(0)
            qc.s(0)          # |+>,|-> -> |+i>,|-i>
        return qc

    @classmethod
    def _obtener_backend(cls):
        """
        Devuelve el backend de Qiskit segun la configuracion:
        "aer" simulador ideal; "fake:<Clase>" simulador Aer con el modelo de ruido
        del backend fake de la libreria; "ibm:<nombre>" hardware de IBM.
        """
        if cls._backend is not None:
            return cls._backend
        tipo, _, nombre = cls._backend_spec.partition(":")
        if tipo == "aer":
            from qiskit_aer import AerSimulator
            cls._backend = AerSimulator()
        elif tipo == "fake":
            from qiskit_aer import AerSimulator
            from qiskit_ibm_runtime import fake_provider
            cls._backend = AerSimulator.from_backend(getattr(fake_provider, nombre)())
        elif tipo == "ibm":
            from qiskit_ibm_runtime import QiskitRuntimeService
            servicio = QiskitRuntimeService(channel="ibm_quantum_platform",
                                            token=cls._ibm_token or None)
            cls._backend = servicio.backend(nombre)
        else:
            raise ValueError(f"SIXSTATE_BACKEND invalido: '{cls._backend_spec}'.")
        return cls._backend

    @classmethod
    def _ejecutar_circuitos(cls, circuitos: list) -> list:
        """Ejecuta un tiro por circuito y devuelve los bits medidos."""
        backend = cls._obtener_backend()
        if cls._backend_spec.startswith("ibm:") and cls._backend is backend:
            # Hardware de IBM: se usa el primitivo Sampler (sin probar).
            from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
            from qiskit_ibm_runtime import SamplerV2
            pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
            res = SamplerV2(mode=backend).run(pm.run(circuitos), shots=cls._shots).result()
            return [int(max(r.data.c.get_counts(), key=r.data.c.get_counts().get)) for r in res]
        from qiskit import transpile
        trabajo = backend.run(transpile(circuitos, backend), shots=cls._shots,
                              seed_simulator=cls._rng.randint(0, 2**31 - 1))
        resultado = trabajo.result()
        bits = []
        for i in range(len(circuitos)):
            cuentas = resultado.get_counts(i)
            bits.append(int(max(cuentas, key=cuentas.get)))
        return bits

    @classmethod
    def _medir_real(cls, qubits: List[Qubit], bases: List[str]) -> List[int]:
        """Ejecuta en el backend un circuito por qubit con el cambio de base y la medicion."""
        if not qubits:
            return []
        circuitos = []
        for q, base in zip(qubits, bases):
            if base not in BASES:
                raise ValueError(f"Base invalida '{base}'.")
            if q.circuito is None:
                raise ValueError("Qubit sin circuito: fue creado en modo fake.")
            qc = q.circuito.copy()
            # Rotacion que lleva la base de medicion a la base Z.
            if base == "X":
                qc.h(0)
            elif base == "Y":
                qc.sdg(0)
                qc.h(0)
            qc.measure(0, 0)
            circuitos.append(qc)
        return cls._ejecutar_circuitos(circuitos)
