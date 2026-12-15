"""Bob: receptor del protocolo Six-State."""

import random
from typing import List

from .utils import bits_a_texto
from .config import OperacionesCuanticas, Qubit
from .participante import Participante


class Bob(Participante):
    """Elige bases al azar, mide los qubits recibidos y descifra el mensaje final."""

    def __init__(self, rng: random.Random):
        super().__init__("Bob", rng)

    def medir_qubits(self, qubits: List[Qubit]) -> List[int]:
        """Mide cada qubit en una base aleatoria propia y guarda los resultados."""
        self.bases = self._bases_aleatorias(len(qubits))
        self.bits = OperacionesCuanticas.medir_lote(qubits, self.bases)
        return list(self.bits)

    def descifrar(self, cifrado: List[int], clave: List[int]) -> str:
        """Descifra con XOR usando su version de la clave (reutilizada de forma ciclica si es corta)."""
        if not clave:
            raise ValueError("Clave vacia: no se puede descifrar el mensaje.")
        return bits_a_texto([c ^ clave[i % len(clave)] for i, c in enumerate(cifrado)])
