"""
Configuracion y operaciones cuanticas del protocolo Six-State.

Toda la fisica cuantica pasa por Qiskit: cada qubit se prepara con un circuito
(compuertas X, H, S) y se mide con otro circuito (cambio de base + medicion)
ejecutado en un backend. No existe ninguna simulacion casera.

La configuracion se lee del archivo .env de la raiz del repositorio (ver
entorno.py y .env.example), sin variables globales por archivo:
    SIXSTATE_MODO=fake  Backend simulado por la libreria. SIXSTATE_BACKEND elige:
                        "aer" (simulador ideal, sin ruido) o el nombre de una clase
                        fake de qiskit-ibm-runtime, p. ej. FakeManilaV2 (simulador
                        Aer con el modelo de ruido de ese dispositivo).
    SIXSTATE_MODO=real  Hardware de IBM. Requiere SIXSTATE_IBM_TOKEN y
                        SIXSTATE_BACKEND con el nombre del dispositivo
                        (implementado, sin probar).
Tambien se puede cambiar por codigo con OperacionesCuanticas.configurar(...).

Bases del protocolo Six-State (los 6 estados son los ejes de la esfera de Bloch):
    Z: |0>  (bit 0)  y |1>  (bit 1)
    X: |+>  (bit 0)  y |-> (bit 1)
    Y: |+i> (bit 0)  y |-i> (bit 1)
"""

import random
from dataclasses import dataclass
from typing import Any, List, Optional

from qiskit import QuantumCircuit, transpile

from .entorno import leer_configuracion

BASES = ("Z", "X", "Y")
MODOS_VALIDOS = ("fake", "real")


@dataclass
class Qubit:
    """
    Qubit en transito por el canal cuantico.

    circuito es el circuito de Qiskit que lo prepara. base y bit documentan el
    estado de preparacion (solo informativos: la medicion usa el circuito).
    """

    base: str
    bit: int
    circuito: QuantumCircuit


class OperacionesCuanticas:
    """Fachada unica de operaciones cuanticas, siempre sobre Qiskit."""

    _rng: random.Random = random.Random()
    _modo: Optional[str] = None   # None hasta cargar la configuracion del entorno
    _backend_nombre: str = "FakeManilaV2"
    _ibm_token: str = ""
    _backend: Any = None          # backend ya construido (cache)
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
            cls._backend_nombre = conf.backend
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
        backend: objeto backend de Qiskit ya construido, o None para no cambiarlo.
        semilla: reinicia el generador aleatorio para obtener resultados repetibles.
        """
        cls._cargar_entorno()
        if modo is not None:
            cls._validar_modo(modo)
            if modo != cls._modo:
                cls._backend = None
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
    def backend_nombre(cls) -> str:
        """Nombre del backend configurado (aer, clase fake o dispositivo IBM)."""
        cls._cargar_entorno()
        return cls._backend_nombre

    @classmethod
    def info_backend(cls) -> dict:
        """
        Describe el backend activo para la interfaz: si tiene ruido y cuanto.

        error_lectura: error medio de medicion (probabilidad de leer el bit equivocado)
        del dispositivo simulado; es la fuente principal de fallos por ruido cuando
        Alice y Bob usan la misma base. None si no se pudo leer.
        """
        cls._cargar_entorno()
        nombre = cls._backend_nombre
        info = {"modo": cls._modo, "nombre": nombre, "ruido": False,
                "error_lectura": 0.0, "error_puerta_1q": 0.0}
        if cls._modo == "real":
            info.update(ruido=True, error_lectura=None, error_puerta_1q=None)
        elif nombre.lower() != "aer":
            info["ruido"] = True
            try:
                from statistics import mean
                from qiskit_ibm_runtime import fake_provider
                destino = getattr(fake_provider, nombre)().target
                qubits = range(destino.num_qubits)
                info["error_lectura"] = mean(destino["measure"][(q,)].error for q in qubits)
                info["error_puerta_1q"] = mean(destino["sx"][(q,)].error for q in qubits)
            except Exception:
                info.update(error_lectura=None, error_puerta_1q=None)
        return info

    @classmethod
    def rng(cls) -> random.Random:
        """Generador aleatorio usado para las semillas de Qiskit y el ruido de canal."""
        return cls._rng

    @classmethod
    def _obtener_backend(cls):
        """Construye (una sola vez) el backend segun modo y nombre configurados."""
        cls._cargar_entorno()
        if cls._backend is not None:
            return cls._backend
        nombre = cls._backend_nombre
        if cls._modo == "fake":
            from qiskit_aer import AerSimulator
            if nombre.lower() == "aer":
                cls._backend = AerSimulator()
            else:
                from qiskit_ibm_runtime import fake_provider
                if not hasattr(fake_provider, nombre):
                    raise ValueError(f"Backend fake desconocido: '{nombre}'.")
                cls._backend = AerSimulator.from_backend(getattr(fake_provider, nombre)())
        else:
            if not cls._ibm_token:
                raise ValueError("Modo real: falta SIXSTATE_IBM_TOKEN en el .env.")
            if not nombre or nombre.lower() == "aer" or nombre.startswith("Fake"):
                raise ValueError("Modo real: SIXSTATE_BACKEND debe ser el nombre de un "
                                 "dispositivo de IBM.")
            from qiskit_ibm_runtime import QiskitRuntimeService
            servicio = QiskitRuntimeService(channel="ibm_quantum_platform",
                                            token=cls._ibm_token)
            cls._backend = servicio.backend(nombre)
        return cls._backend

    # ------------------------------------------------------------------
    # Preparacion
    # ------------------------------------------------------------------
    @staticmethod
    def _circuito_preparacion(bit: int, base: str) -> QuantumCircuit:
        """Circuito de 1 qubit que deja el estado correspondiente a (bit, base)."""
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
    def preparar(cls, bit: int, base: str) -> Qubit:
        """Prepara un qubit con el valor 'bit' codificado en la base 'base'."""
        if base not in BASES:
            raise ValueError(f"Base invalida '{base}'.")
        if bit not in (0, 1):
            raise ValueError("El bit debe ser 0 o 1.")
        return Qubit(base, bit, cls._circuito_preparacion(bit, base))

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

        Cada circuito agrega el cambio de base (H para X; Sdg y H para Y) y la
        medicion en Z, y se ejecuta con un solo tiro. Si se mide en la base de
        preparacion el resultado es determinista (salvo ruido del backend); en
        otra base es 0 o 1 con probabilidad 1/2.
        """
        if len(qubits) != len(bases):
            raise ValueError("qubits y bases deben tener la misma longitud.")
        if not qubits:
            return []
        circuitos = []
        for q, base in zip(qubits, bases):
            if base not in BASES:
                raise ValueError(f"Base invalida '{base}'.")
            qc = q.circuito.copy()
            if base == "X":
                qc.h(0)
            elif base == "Y":
                qc.sdg(0)
                qc.h(0)
            qc.measure(0, 0)
            circuitos.append(qc)
        return cls._ejecutar(circuitos)

    @classmethod
    def _ejecutar(cls, circuitos: List[QuantumCircuit]) -> List[int]:
        """Ejecuta un tiro por circuito en el backend y devuelve los bits medidos."""
        backend = cls._obtener_backend()
        if cls._modo == "real":
            # Hardware de IBM: primitivo Sampler (sin probar).
            from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
            from qiskit_ibm_runtime import SamplerV2
            pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
            res = SamplerV2(mode=backend).run(pm.run(circuitos), shots=cls._shots).result()
            return [int(max(r.data.c.get_counts(), key=r.data.c.get_counts().get)) for r in res]
        trabajo = backend.run(transpile(circuitos, backend), shots=cls._shots,
                              seed_simulator=cls._rng.randint(0, 2**31 - 1))
        resultado = trabajo.result()
        bits = []
        for i in range(len(circuitos)):
            cuentas = resultado.get_counts(i)
            bits.append(int(max(cuentas, key=cuentas.get)))
        return bits

    # ------------------------------------------------------------------
    # Ruido adicional del canal
    # ------------------------------------------------------------------
    @classmethod
    def aplicar_ruido(cls, qubits: List[Qubit], probabilidad: float) -> List[Qubit]:
        """
        Ruido de canal opcional (parametro 'ruido' de SixState), independiente del
        ruido del backend: con la probabilidad dada, el qubit se reemplaza por un
        qubit nuevo preparado (con circuitos Qiskit) en un estado aleatorio.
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
