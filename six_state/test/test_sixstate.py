"""Pruebas del protocolo completo."""

import pytest

from six_state.config import OperacionesCuanticas
from six_state.sixstate import SixState


def sesion(**kw):
    return SixState(salida=lambda s: None, **kw)


# Sin Eve ni ruido no hay diferencias, las claves coinciden y Bob descifra el mensaje.
def test_sin_eve_sin_diferencias_y_clave_identica():
    r = sesion(n_qubits=600, semilla=5).ejecutar(mensaje="Hola", mostrar=False)
    assert r.diferencias_muestra == 0 and not r.abortado
    assert r.clave_alice == r.clave_bob and r.mensaje_descifrado == "Hola"
    assert r.estado_cifrado == "ok" and r.fallos_eve == 0 and r.fallos_ruido == 0


# La fraccion de bases coincidentes es cercana a 1/3, como predice Six-State.
def test_tamizado_cerca_de_un_tercio():
    r = sesion(n_qubits=3000, semilla=5).ejecutar(mostrar=False)
    assert 0.30 < len(r.indices_tamizados) / 3000 < 0.37


# La muestra es la mitad (hacia abajo) de los bits tamizados y no esta en la clave.
def test_muestra_es_la_mitad_y_sale_de_la_clave():
    r = sesion(n_qubits=400, semilla=5).ejecutar(mostrar=False)
    assert len(r.indices_muestra) == len(r.indices_tamizados) // 2
    assert not set(r.indices_muestra) & set(r.indices_clave)
    assert len(r.indices_muestra) + len(r.indices_clave) == len(r.indices_tamizados)


# Con Eve interceptando todo hay diferencias en la muestra y el protocolo aborta sin clave.
def test_eve_total_aborta_por_diferencias():
    r = sesion(n_qubits=1000, con_eve=True, semilla=5).ejecutar(mensaje="Hola", mostrar=False)
    assert r.diferencias_muestra > 0 and r.abortado and r.clave_alice == []
    assert "diferencia" in r.motivo_aborto and r.estado_cifrado == "abortado"
    assert r.fallos_eve > 0


# Una sola diferencia en la muestra basta para abortar; sin diferencias continua.
def test_una_sola_diferencia_aborta():
    assert SixState._decidir_aborto([3, 5, 8], 1) is not None
    assert SixState._decidir_aborto([3, 5, 8], 0) is None
    assert "1 diferencia(s) en 3 bit(s)" in SixState._decidir_aborto([3, 5, 8], 1)


# Con muy pocos qubits la muestra queda vacia y se aborta explicando el motivo.
def test_muestra_vacia_aborta_con_motivo():
    s = sesion(n_qubits=1, semilla=1)
    r = s.ejecutar(mensaje="a", mostrar=False)
    assert r.abortado and r.motivo_aborto.startswith("Muestra vacia") and r.indices_muestra == []


# Con una clave mas corta que el mensaje se reutiliza ciclicamente y Bob aun lo descifra.
def test_clave_corta_se_reutiliza_y_se_descifra():
    for semilla in range(60):
        s = sesion(n_qubits=30, semilla=semilla)
        r = s.ejecutar(mensaje="Hola mundo", mostrar=False)
        if r.estado_cifrado == "clave_reutilizada":
            assert 0 < len(r.clave_alice) < r.bits_mensaje
            assert r.mensaje_descifrado == "Hola mundo"
            return
    pytest.fail("No se encontro una semilla con clave corta no vacia.")


# Defensa: sin ningun bit de clave el mensaje no se cifra (con muestra de la mitad no ocurre al correr el protocolo).
def test_clave_vacia_es_insuficiente():
    from six_state.sixstate import ResultadoSixState
    s = sesion(n_qubits=4, semilla=1)
    r = ResultadoSixState(n_qubits=4, indices_tamizados=[], indices_muestra=[], diferencias_muestra=0,
                          abortado=False, motivo_aborto=None, bits_mensaje=32)
    s._procesar_mensaje(r, "Hola")
    assert r.estado_cifrado == "clave_insuficiente" and r.mensaje_cifrado is None


# La misma semilla produce los mismos resultados.
def test_semilla_repetible():
    a = sesion(n_qubits=200, con_eve=True, semilla=9).ejecutar(mostrar=False)
    b = sesion(n_qubits=200, con_eve=True, semilla=9).ejecutar(mostrar=False)
    assert a.diferencias_muestra == b.diferencias_muestra and a.indices_muestra == b.indices_muestra


# Cada tabla impresa genera un evento estructurado y pasa por la funcion de salida.
def test_print_genera_eventos_y_usa_salida():
    textos = []
    s = SixState(n_qubits=100, semilla=2, salida=textos.append)
    s.ejecutar(mensaje="Hi")
    tipos = [e["tipo"] for e in s.eventos]
    assert tipos[:2] == ["qubits", "muestra"] and len(textos) == len(s.eventos)


# Parametros fuera de rango en el constructor deben lanzar ValueError.
def test_parametros_invalidos():
    with pytest.raises(ValueError):
        SixState(n_qubits=0)
    with pytest.raises(ValueError):
        SixState(fraccion_muestra=1.0)


# Con el backend fake con ruido aparecen fallos por ruido sin Eve y se cuentan como ruido.
def test_backend_fake_con_ruido_produce_fallos_de_ruido(monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    r = sesion(n_qubits=3000, semilla=3).ejecutar(mostrar=False)
    assert r.fallos_ruido > 0 and r.fallos_eve == 0
    tasa = r.fallos_ruido / len(r.indices_tamizados)
    assert 0.01 < tasa < 0.12   # el error de lectura medio de FakeManilaV2 es ~3.7 %


# Con Aer sin ruido y sin Eve no hay fallos de ningun tipo.
def test_aer_sin_ruido_no_tiene_fallos():
    r = sesion(n_qubits=1500, semilla=3).ejecutar(mostrar=False)
    assert r.fallos_ruido == 0 and r.fallos_eve == 0


# El callback al_evento recibe avisos de etapa, todas las tablas en orden y la traza al final.
def test_al_evento_recibe_etapas_y_tablas():
    recibidos = []
    s = SixState(n_qubits=100, con_eve=True, semilla=2, salida=lambda x: None,
                 al_evento=recibidos.append)
    s.ejecutar(mensaje="Hi")
    etapas = [e["nombre"] for e in recibidos if e["tipo"] == "etapa"]
    tablas = [e["tipo"] for e in recibidos if e["tipo"] not in ("etapa", "traza")]
    assert etapas[0] == "preparacion" and "interceptacion" in etapas and etapas[-1] == "tamizado_y_muestra"
    assert tablas == [e["tipo"] for e in s.eventos]
    assert recibidos[-1]["tipo"] == "traza" and len(recibidos[-1]["qubits"]) == 100


# Sin tope la tabla incluye todos los qubits; con tope se recorta.
def test_tabla_completa_o_con_tope():
    s = sesion(n_qubits=150, semilla=4)
    r = s.ejecutar(mostrar=True)
    qubits = {e["tipo"]: e for e in s.eventos}["qubits"]["filas"]
    assert len(qubits) == 150
    assert sum(1 for f in qubits if f[-2] != "descartado") == len(r.indices_tamizados)
    c = sesion(n_qubits=150, semilla=4, max_filas_tabla=10)
    c.ejecutar(mostrar=True)
    assert len({e["tipo"]: e for e in c.eventos}["qubits"]["filas"]) == 10


# La tabla distingue los errores por Eve de los de ruido.
def test_tabla_distingue_error_eve_y_ruido(monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    s = sesion(n_qubits=1500, con_eve=True, probabilidad_eve=0.5, semilla=6)
    s.ejecutar(mostrar=True)
    resultados = {f[-1] for f in {e["tipo"]: e for e in s.eventos}["qubits"]["filas"]}
    assert {"ok", "-", "error (Eve)", "error (ruido)"} <= resultados


# La traza es coherente: destinos, causas separadas, cifrado de cada bit de clave y datos del backend.
def test_traza_por_qubit_causas_y_cifrado():
    s = sesion(n_qubits=900, con_eve=True, probabilidad_eve=0.05, semilla=8)
    r = s.ejecutar(mensaje="Hi", mostrar=False)
    t = s.construir_traza(r)
    assert len(t["qubits"]) == 900 and t["con_eve"] and t["backend"]["ruido"] is False
    errores = [q for q in t["qubits"] if q["x"]]
    assert all(q["c"] == 1 and q["causa"] in ("eve", "ruido") for q in errores)
    assert all(q["causa"] == "eve" and q["e"][2] == 1 for q in errores)   # Aer: sin ruido de backend
    assert {q["d"] for q in t["qubits"] if not q["c"]} == {"descartado"}
    assert t["fallos_eve"] == len(errores) and t["fallos_ruido"] == 0
    if not r.abortado:
        usos = sum(q["u"] or 0 for q in t["qubits"])
        assert usos == r.bits_mensaje
        assert sum(1 for q in t["qubits"] if q["d"] == "clave") == len(r.indices_clave)


# info_backend informa si el backend activo tiene ruido y cuanto.
def test_info_backend(monkeypatch):
    assert OperacionesCuanticas.info_backend()["ruido"] is False
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    info = OperacionesCuanticas.info_backend()
    assert info["ruido"] is True and 0.01 < info["error_lectura"] < 0.1 and info["nombre"] == "FakeManilaV2"
