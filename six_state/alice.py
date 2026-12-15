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
        Cifra el mensaje con una libreta de un solo uso (XOR bit a bit).
        Exige una clave al menos tan larga como el mensaje en bits (UTF-8).
        """
        bits = texto_a_bits(mensaje)
        if len(clave) < len(bits):
            raise ValueError("Clave insuficiente para cifrar el mensaje.")
        return [m ^ k for m, k in zip(bits, clave)]
