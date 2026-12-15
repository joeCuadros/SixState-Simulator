"""Pruebas de validacion de los modelos de mensajes."""

import pytest
from pydantic import ValidationError

from backend.schemas import ComandoCliente, SolicitudTrabajo


# Los valores por defecto de una solicitud son validos.
def test_solicitud_por_defecto():
    s = SolicitudTrabajo()
    assert s.escenario == "sin_espia" and s.longitud_mensaje == 4


# Una longitud fuera de rango se rechaza.
def test_longitud_fuera_de_rango():
    with pytest.raises(ValidationError):
        SolicitudTrabajo(longitud_mensaje=0)
    with pytest.raises(ValidationError):
        SolicitudTrabajo(longitud_mensaje=999)


# Un escenario desconocido se rechaza.
def test_escenario_invalido():
    with pytest.raises(ValidationError):
        SolicitudTrabajo(escenario="otro")


# Un mensaje de mas de 128 bytes UTF-8 se rechaza.
def test_mensaje_demasiado_largo():
    with pytest.raises(ValidationError):
        SolicitudTrabajo(mensaje="a" * 129)


# Iniciar sin parametros usa la solicitud por defecto.
def test_iniciar_sin_parametros():
    assert ComandoCliente(accion="iniciar").parametros == SolicitudTrabajo()
