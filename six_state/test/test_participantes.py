"""Pruebas de Alice, Bob y Eve."""

import random

import pytest

from six_state.alice import Alice
from six_state.utils import bits_a_texto, texto_a_bits
from six_state.bob import Bob
from six_state.eve import Eve


# Convertir texto a bits y de vuelta recupera el texto original, incluidos caracteres no ASCII (por escape Unicode).
def test_texto_bits_ida_y_vuelta():
    assert bits_a_texto(texto_a_bits("Qubit \u00f1")) == "Qubit \u00f1"


# Cifrar con Alice y descifrar con Bob usando la misma clave recupera el mensaje.
def test_cifrado_y_descifrado():
    clave = [random.Random(3).randint(0, 1) for _ in range(64)]
    cifrado = Alice(random.Random(0)).cifrar("Hola", clave)
    assert Bob(random.Random(0)).descifrar(cifrado, clave) == "Hola"


# Una clave corta se reutiliza ciclicamente y Bob la descifra igual; una clave vacia falla.
def test_clave_corta_ciclica_y_vacia_falla():
    clave = [1, 0, 1]
    cifrado = Alice(random.Random(0)).cifrar("Hola", clave)
    assert len(cifrado) == 32 and Bob(random.Random(0)).descifrar(cifrado, clave) == "Hola"
    with pytest.raises(ValueError):
        Alice(random.Random(0)).cifrar("Hola", [])
    with pytest.raises(ValueError):
        Bob(random.Random(0)).descifrar([0, 1], [])


# Alice genera exactamente n qubits, n bits y n bases.
def test_alice_prepara_n_qubits():
    a = Alice(random.Random(0))
    assert len(a.preparar_qubits(30)) == 30 and len(a.bits) == len(a.bases) == 30


# Sin espia ni ruido, Bob obtiene el bit de Alice en todas las posiciones con bases iguales.
def test_bob_sin_interferencia_coincide_en_bases_iguales():
    a, b = Alice(random.Random(1)), Bob(random.Random(2))
    b.medir_qubits(a.preparar_qubits(100))
    assert all(a.bits[i] == b.bits[i] for i in range(100) if a.bases[i] == b.bases[i])


# Con probabilidad de intercepcion 0 Eve no modifica ningun qubit.
def test_eve_sin_intercepcion_no_toca_nada():
    a, e = Alice(random.Random(1)), Eve(random.Random(2), 0.0)
    qs = a.preparar_qubits(20)
    assert e.interceptar(qs) == qs and not any(e.interceptado)


# Una probabilidad de intercepcion fuera de [0, 1] debe lanzar ValueError.
def test_eve_probabilidad_invalida():
    with pytest.raises(ValueError):
        Eve(random.Random(0), 2.0)
