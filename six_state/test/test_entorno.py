"""Pruebas de la configuracion por entorno y de los backends del modo real."""

import pytest

from six_state.config import OperacionesCuanticas
from six_state.entorno import cargar_env, leer_configuracion


# Un .env se lee en el entorno sin pisar variables ya definidas.
def test_cargar_env_no_pisa_existentes(tmp_path, monkeypatch):
    archivo = tmp_path / ".env"
    archivo.write_text("# comentario\nSIXSTATE_PRUEBA_A=1\nSIXSTATE_PRUEBA_B=\"x\"\n", encoding="utf-8")
    monkeypatch.setenv("SIXSTATE_PRUEBA_A", "9")
    monkeypatch.delenv("SIXSTATE_PRUEBA_B", raising=False)
    cargar_env(str(archivo))
    import os
    assert os.environ["SIXSTATE_PRUEBA_A"] == "9" and os.environ["SIXSTATE_PRUEBA_B"] == "x"
    monkeypatch.delenv("SIXSTATE_PRUEBA_B")


# Las variables de entorno determinan modo, backend, token y semilla.
def test_leer_configuracion(monkeypatch):
    monkeypatch.setenv("SIXSTATE_MODO", "REAL")
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    monkeypatch.setenv("SIXSTATE_SEMILLA", "42")
    conf = leer_configuracion()
    assert (conf.modo, conf.backend, conf.semilla) == ("real", "FakeManilaV2", 42)


# Un modo invalido en el entorno debe lanzar ValueError al cargar.
def test_modo_invalido_en_entorno(monkeypatch):
    monkeypatch.setenv("SIXSTATE_MODO", "otro")
    with pytest.raises(ValueError):
        OperacionesCuanticas.recargar_entorno()
    monkeypatch.setenv("SIXSTATE_MODO", "fake")
    OperacionesCuanticas.recargar_entorno()


# Con el backend fake con ruido (FakeManilaV2) medir en la misma base falla poco, con tolerancia.
def test_backend_fake_con_ruido_con_tolerancia(monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    OperacionesCuanticas.configurar(semilla=1)
    qs = OperacionesCuanticas.preparar_lote([1] * 100, ["Z"] * 100)
    bits = OperacionesCuanticas.medir_lote(qs, ["Z"] * 100)
    assert len(bits) == 100 and set(bits) <= {0, 1} and 85 <= sum(bits)


# Un nombre de backend fake inexistente debe lanzar ValueError.
def test_backend_fake_inexistente(monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeNoExiste")
    OperacionesCuanticas.recargar_entorno()
    with pytest.raises(ValueError):
        OperacionesCuanticas.medir_lote(OperacionesCuanticas.preparar_lote([0], ["Z"]), ["Z"])


# El modo real sin token debe fallar con un mensaje claro, sin conectarse a la red.
def test_modo_real_sin_token(monkeypatch):
    monkeypatch.setenv("SIXSTATE_MODO", "real")
    monkeypatch.setenv("SIXSTATE_BACKEND", "ibm_brisbane")
    OperacionesCuanticas.recargar_entorno()
    with pytest.raises(ValueError, match="SIXSTATE_IBM_TOKEN"):
        OperacionesCuanticas.medir_lote(OperacionesCuanticas.preparar_lote([0], ["Z"]), ["Z"])
