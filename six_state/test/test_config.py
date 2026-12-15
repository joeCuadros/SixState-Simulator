"""Pruebas de las operaciones cuanticas (modos fake y real)."""

import pytest

from six_state.config import BASES, OperacionesCuanticas


# Configurar un modo distinto de fake o real debe lanzar ValueError.
def test_modo_invalido():
    with pytest.raises(ValueError):
        OperacionesCuanticas.configurar(modo="otro")


# Medir en la misma base de preparacion devuelve siempre el bit original, en ambos modos.
@pytest.mark.parametrize("modo", ["fake", "real"])
def test_misma_base_es_determinista(modo):
    pytest.importorskip("qiskit_aer") if modo == "real" else None
    OperacionesCuanticas.configurar(modo=modo)
    for base in BASES:
        for bit in (0, 1):
            qs = OperacionesCuanticas.preparar_lote([bit] * 10, [base] * 10)
            assert OperacionesCuanticas.medir_lote(qs, [base] * 10) == [bit] * 10


# Medir en otra base da 0 y 1 con frecuencia cercana al 50 %, en ambos modos.
@pytest.mark.parametrize("modo", ["fake", "real"])
def test_otra_base_es_aleatoria(modo):
    pytest.importorskip("qiskit_aer") if modo == "real" else None
    OperacionesCuanticas.configurar(modo=modo)
    n = 400
    qs = OperacionesCuanticas.preparar_lote([0] * n, ["Z"] * n)
    unos = sum(OperacionesCuanticas.medir_lote(qs, ["X"] * n))
    assert 140 < unos < 260


# Con ruido de probabilidad 1 los qubits dejan de ser el estado original.
def test_ruido_total_cambia_estados():
    qs = OperacionesCuanticas.preparar_lote([0] * 200, ["Z"] * 200)
    ruidosos = OperacionesCuanticas.aplicar_ruido(qs, 1.0)
    assert any(q.base != "Z" or q.bit != 0 for q in ruidosos)


# Una probabilidad de ruido fuera de [0, 1] debe lanzar ValueError.
def test_ruido_invalido():
    with pytest.raises(ValueError):
        OperacionesCuanticas.aplicar_ruido([], 1.5)
