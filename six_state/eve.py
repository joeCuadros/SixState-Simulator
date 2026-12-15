"""Eve: espia con ataque de interceptacion y reenvio."""

import random
from typing import List

from .config import OperacionesCuanticas, Qubit
from .participante import Participante


class Eve(Participante):
    """
    Intercepta cada qubit con cierta probabilidad, lo mide en una base aleatoria
    y reenvia a Bob un qubit nuevo preparado con lo que midio (el original se
    destruye al medirlo, por el teorema de no clonacion). Si no lo intercepta,
    el qubit pasa sin cambios.
    """

    def __init__(self, rng: random.Random, probabilidad_intercepcion: float = 1.0):
        super().__init__("Eve", rng)
        if not 0.0 <= probabilidad_intercepcion <= 1.0:
            raise ValueError("La probabilidad de intercepcion debe estar entre 0 y 1.")
        self.probabilidad = probabilidad_intercepcion
        self.interceptado: List[bool] = []

    def interceptar(self, qubits: List[Qubit]) -> List[Qubit]:
        """Aplica el ataque y devuelve los qubits que llegaran a Bob."""
        n = len(qubits)
        self.interceptado = [self._rng.random() < self.probabilidad for _ in range(n)]
        self.bases = self._bases_aleatorias(n)
        self.bits = [-1] * n  # -1 indica "no medido por Eve"

        idx = [i for i in range(n) if self.interceptado[i]]
        medidos = OperacionesCuanticas.medir_lote(
            [qubits[i] for i in idx], [self.bases[i] for i in idx])
        for i, bit in zip(idx, medidos):
            self.bits[i] = bit

        # Reenvio: nuevo qubit con el bit medido en la base elegida por Eve.
        reenviados = list(qubits)
        nuevos = OperacionesCuanticas.preparar_lote(medidos, [self.bases[i] for i in idx])
        for i, q in zip(idx, nuevos):
            reenviados[i] = q
        return reenviados

    def bits_conocidos(self, indices: List[int], bits_alice: List[int],
                       bases_alice: List[str]) -> int:
        """
        Cuenta en cuantas de las posiciones dadas Eve conoce con certeza el bit
        de Alice (interceptado y con la misma base). Es una metrica de
        evaluacion de la simulacion; Eve real no tiene acceso a bits_alice.
        """
        return sum(
            1 for i in indices
            if self.interceptado[i] and self.bases[i] == bases_alice[i]
            and self.bits[i] == bits_alice[i]
        )
