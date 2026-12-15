"""Pruebas del protocolo completo."""

import pytest

from six_state.config import OperacionesCuanticas
from six_state.sixstate import SixState



# Sin Eve ni ruido el QBER es 0, las claves coinciden y Bob descifra el mensaje.
def test_sin_eve_qber_cero_y_clave_identica():
    s = SixState(n_qubits=600, semilla=5, salida=lambda s: None)
    r = s.ejecutar(mensaje="Hola", mostrar=False)
    assert r.qber == 0.0 and not r.abortado
    assert r.clave_alice == r.clave_bob and r.mensaje_descifrado == "Hola"


# La fraccion de bases coincidentes es cercana a 1/3, como predice Six-State.
def test_tamizado_cerca_de_un_tercio():
    r = SixState(n_qubits=3000, semilla=5, salida=lambda s: None).ejecutar(mostrar=False)
    assert 0.30 < len(r.indices_tamizados) / 3000 < 0.37


# Eve interceptando todo produce un QBER cercano a 1/3 y el protocolo aborta sin clave.
def test_eve_total_da_qber_cerca_de_un_tercio_y_aborta():
    r = SixState(n_qubits=3000, con_eve=True, semilla=5,
                 salida=lambda s: None).ejecutar(mostrar=False)
    assert 0.28 < r.qber < 0.39
    assert r.abortado and r.motivo_aborto and r.clave_alice == []


# Con Eve interceptando el 30 % el QBER es cercano a 0.3 * 1/3.
def test_eve_parcial_da_qber_proporcional():
    r = SixState(n_qubits=4000, con_eve=True, probabilidad_eve=0.3, semilla=5,
                 umbral_qber=0.5, salida=lambda s: None).ejecutar(mostrar=False)
    assert 0.06 < r.qber < 0.14  # esperado ~ 0.3 * 1/3 = 0.10


# Si la clave es mas corta que el mensaje no se cifra ni se descifra.
def test_clave_insuficiente_no_descifra():
    r = SixState(n_qubits=30, semilla=5, salida=lambda s: None).ejecutar(
        mensaje="mensaje demasiado largo para la clave", mostrar=False)
    assert r.mensaje_cifrado is None and r.mensaje_descifrado is None


# La misma semilla produce el mismo QBER y la misma muestra.
def test_semilla_repetible():
    a = SixState(n_qubits=200, con_eve=True, semilla=9, salida=lambda s: None).ejecutar(mostrar=False)
    b = SixState(n_qubits=200, con_eve=True, semilla=9, salida=lambda s: None).ejecutar(mostrar=False)
    assert a.qber == b.qber and a.indices_muestra == b.indices_muestra


# Cada tabla impresa genera un evento estructurado y pasa por la funcion de salida.
def test_print_genera_eventos_y_usa_salida():
    textos = []
    s = SixState(n_qubits=100, semilla=2, salida=textos.append)
    s.ejecutar(mensaje="Hi")
    tipos = [e["tipo"] for e in s.eventos]
    assert tipos[:3] == ["qubits", "tamizado", "qber"] and len(textos) == len(s.eventos)


# Parametros fuera de rango en el constructor deben lanzar ValueError.
def test_parametros_invalidos():
    with pytest.raises(ValueError):
        SixState(n_qubits=0)
    with pytest.raises(ValueError):
        SixState(fraccion_muestra=1.0)


# Con el backend fake con ruido el QBER sin Eve es pequeno pero el protocolo continua.
def test_sesion_con_backend_fake_con_ruido(monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    r = SixState(n_qubits=300, semilla=3, salida=lambda s: None).ejecutar(mostrar=False)
    assert r.qber is not None and r.qber < 0.126 and not r.abortado


# El callback al_evento recibe avisos de etapa y todas las tablas en orden.
def test_al_evento_recibe_etapas_y_tablas():
    recibidos = []
    s = SixState(n_qubits=100, con_eve=True, semilla=2, salida=lambda x: None,
                 al_evento=recibidos.append)
    s.ejecutar(mensaje="Hi")
    etapas = [e["nombre"] for e in recibidos if e["tipo"] == "etapa"]
    tablas = [e["tipo"] for e in recibidos if e["tipo"] != "etapa"]
    assert etapas[0] == "preparacion" and "interceptacion" in etapas
    assert tablas == [e["tipo"] for e in s.eventos]
