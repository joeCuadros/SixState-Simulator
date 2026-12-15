"""Alice: emisora del protocolo Six-State."""

import random
from typing import List

from .config import OperacionesCuanticas, Qubit
from .participante import Participante
from .utils import texto_a_bits


class Alice(Participante):
    """Genera bits y bases aleatorios, prepara los qubits y cifra el mensaje final."""

    def __init__(self, rng: random.Random):
        super().__init__("Alice", rng)

    def preparar_qubits(self, n: int) -> List[Qubit]:
        """Genera n bits y n bases al azar y devuelve los n qubits preparados."""
        self.bits = self._bits_aleatorios(n)
        self.bases = self._bases_aleatorias(n)
        return OperacionesCuanticas.preparar_lote(self.bits, self.bases)

    def cifrar(self, mensaje: str, clave: List[int]) -> List[int]:
        """
        Cifra el mensaje con XOR bit a bit usando la clave.

        Si la clave es mas corta que el mensaje se reutiliza de forma ciclica (el
        bit i del mensaje usa el bit i % len(clave) de la clave), como hacia el
        sistema original. Es reversible y coherente (Bob aplica lo mismo) pero NO es
        seguro: repetir la clave rompe la libreta de un solo uso. Con clave vacia
        no se puede cifrar y se lanza ValueError.
        """
        if not clave:
            raise ValueError("Clave vacia: no se puede cifrar el mensaje.")
        bits = texto_a_bits(mensaje)
        return [m ^ clave[i % len(clave)] for i, m in enumerate(bits)]
