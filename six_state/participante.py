"""Clase base con las funciones comunes de Alice, Bob y Eve."""

import random
from typing import List, Sequence

from .config import BASES


class Participante:
    """
    Funciones compartidas por todos los participantes del protocolo.

    Cada participante guarda su propia lista de bases y de bits; lo que otros
    participantes puedan conocer de ella solo se obtiene por los metodos
    "revelar_*", que modelan la comunicacion por el canal clasico publico.
    """

    def __init__(self, nombre: str, rng: random.Random):
        self.nombre = nombre
        self._rng = rng
        self.bases: List[str] = []
        self.bits: List[int] = []

    def _bases_aleatorias(self, n: int) -> List[str]:
        """Elige n bases al azar entre Z, X e Y con probabilidad 1/3 cada una."""
        return [self._rng.choice(BASES) for _ in range(n)]

    def _bits_aleatorios(self, n: int) -> List[int]:
        """Genera n bits aleatorios."""
        return [self._rng.randint(0, 1) for _ in range(n)]

    def revelar_bases(self) -> List[str]:
        """Publica la lista de bases usadas (paso de tamizado, canal clasico)."""
        return list(self.bases)

    @staticmethod
    def _seleccionar(valores: Sequence, indices: Sequence[int]) -> list:
        """Devuelve los elementos de 'valores' en las posiciones indicadas."""
        return [valores[i] for i in indices]

    def conservar(self, indices: Sequence[int]) -> None:
        """Descarta bases y bits salvo los de las posiciones indicadas (tamizado)."""
        self.bases = self._seleccionar(self.bases, indices)
        self.bits = self._seleccionar(self.bits, indices)
