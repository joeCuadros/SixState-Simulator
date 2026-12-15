"""Pruebas de las operaciones cuanticas sobre Qiskit."""

import pytest

from six_state.config import BASES, OperacionesCuanticas


# Configurar un modo distinto de fake o real debe lanzar ValueError.
def test_modo_invalido():
    with pytest.raises(ValueError):
        OperacionesCuanticas.configurar(modo="otro")


# Con Aer sin ruido, medir en la base de preparacion devuelve siempre el bit original.
def test_misma_base_es_determinista_sin_ruido():
    for base in BASES:
        for bit in (0, 1):
            qs = OperacionesCuanticas.preparar_lote([bit] * 10, [base] * 10)
            assert OperacionesCuanticas.medir_lote(qs, [base] * 10) == [bit] * 10


# Medir en otra base da 0 y 1 con frecuencia cercana al 50 %, para todos los pares de bases.
def test_otra_base_es_aleatoria():
    n = 400
    for prep in BASES:
        for med in BASES:
            if prep == med:
                continue
            qs = OperacionesCuanticas.preparar_lote([0] * n, [prep] * n)
            unos = sum(OperacionesCuanticas.medir_lote(qs, [med] * n))
            assert 140 < unos < 260, (prep, med, unos)


# Cada qubit preparado lleva un circuito real de Qiskit.
def test_los_qubits_son_circuitos_de_qiskit():
    from qiskit import QuantumCircuit
    q = OperacionesCuanticas.preparar(1, "Y")
    assert isinstance(q.circuito, QuantumCircuit) and q.circuito.size() == 3


# Con ruido de probabilidad 1 los qubits dejan de ser el estado original.
def test_ruido_total_cambia_estados():
    qs = OperacionesCuanticas.preparar_lote([0] * 200, ["Z"] * 200)
    ruidosos = OperacionesCuanticas.aplicar_ruido(qs, 1.0)
    assert any(q.base != "Z" or q.bit != 0 for q in ruidosos)


# Una probabilidad de ruido fuera de [0, 1] debe lanzar ValueError.
def test_ruido_invalido():
    with pytest.raises(ValueError):
        OperacionesCuanticas.aplicar_ruido([], 1.5)
