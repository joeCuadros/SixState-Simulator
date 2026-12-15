"""Configuracion de pytest del backend: entorno aislado y aplicacion con datos temporales."""

import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.main import crear_app  # noqa: E402
from six_state.config import OperacionesCuanticas  # noqa: E402


@pytest.fixture(autouse=True)
def entorno_aislado(monkeypatch):
    """Modo fake con Aer sin ruido y sin depender del .env del usuario."""
    monkeypatch.setenv("SIXSTATE_MODO", "fake")
    monkeypatch.setenv("SIXSTATE_BACKEND", "aer")
    monkeypatch.setenv("SIXSTATE_IBM_TOKEN", "")
    monkeypatch.setenv("SIXSTATE_SEMILLA", "")
    OperacionesCuanticas.recargar_entorno()
    yield
    OperacionesCuanticas.recargar_entorno()


@pytest.fixture
def datos(tmp_path):
    """Carpeta temporal para el historial."""
    return str(tmp_path / "datos")


@pytest.fixture
def cliente(datos):
    """TestClient con la aplicacion en marcha (incluye el ciclo de vida)."""
    with TestClient(crear_app(datos)) as c:
        yield c


def recibir_hasta(ws, tipos_finales=("resultado", "trabajo_fallido"), limite=200):
    """Lee eventos del WebSocket hasta uno terminal; devuelve la lista completa."""
    eventos = []
    for _ in range(limite):
        ev = ws.receive_json()
        eventos.append(ev)
        if ev["tipo"] in tipos_finales:
            return eventos
    raise AssertionError("No llego un evento terminal.")
