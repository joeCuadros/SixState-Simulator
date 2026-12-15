"""Pruebas del WebSocket, el hilo de trabajo y la persistencia."""

import threading

from fastapi.testclient import TestClient

from backend import worker
from backend.main import crear_app
from backend.test.conftest import recibir_hasta


def iniciar(ws, **parametros):
    ws.send_json({"accion": "iniciar", "parametros": parametros})


# Al conectar sin historial se recibe solo el aviso de sincronizacion.
def test_conexion_vacia(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ev = ws.receive_json()
        assert ev["tipo"] == "sincronizado" and ev["datos"]["estado"] == "inactivo"


# Un trabajo sin espia emite etapas y tablas en orden y termina con el mensaje descifrado.
def test_trabajo_sin_espia(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hola", escenario="sin_espia", semilla=5)
        eventos = recibir_hasta(ws)
    tipos = [e["tipo"] for e in eventos]
    assert tipos[0] == "trabajo_iniciado" and "etapa" in tipos and "tabla" in tipos
    assert [e["secuencia"] for e in eventos] == list(range(1, len(eventos) + 1))
    r = eventos[-1]["datos"]
    assert r["qber"] == 0.0 and not r["abortado"] and r["mensaje_descifrado"] == "Hola"


# Con Eve interceptando todo el protocolo aborta y no entrega mensaje.
def test_trabajo_con_espia_total_aborta(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hola", escenario="total", semilla=5)
        r = recibir_hasta(ws)[-1]["datos"]
    assert r["abortado"] and r["qber"] > 0.2 and r["mensaje_descifrado"] is None


# Un escenario parcial es aceptado y produce un resultado.
def test_trabajo_parcial(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, longitud_mensaje=2, escenario="parcial", probabilidad_eve=0.2, semilla=5)
        ev = recibir_hasta(ws)
    assert ev[-1]["tipo"] == "resultado" and ev[0]["datos"]["mensaje"].isalnum()


# Un comando invalido o un JSON roto devuelven error sin cerrar la conexion.
def test_comandos_invalidos(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"accion": "iniciar", "parametros": {"escenario": "otro"}})
        assert ws.receive_json()["datos"]["codigo"] == "comando_invalido"
        ws.send_text("{no es json")
        assert ws.receive_json()["datos"]["codigo"] == "json_invalido"
        ws.send_json({"accion": "estado"})
        assert ws.receive_json()["tipo"] == "estado"


# Si llega un segundo trabajo mientras el primero corre se responde con error y no se encola.
def test_un_solo_trabajo_a_la_vez(cliente, monkeypatch):
    liberar = threading.Event()
    real = worker.SixState.ejecutar

    def lento(self, *a, **k):
        liberar.wait(10)
        return real(self, *a, **k)

    monkeypatch.setattr(worker.SixState, "ejecutar", lento)
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hi", semilla=1)
        assert ws.receive_json()["tipo"] == "trabajo_iniciado"
        iniciar(ws, mensaje="Otro")
        while True:
            ev = ws.receive_json()
            if ev["tipo"] == "error":
                break
        assert ev["datos"]["codigo"] == "trabajo_en_curso"
        liberar.set()
        assert recibir_hasta(ws)[-1]["tipo"] == "resultado"
        iniciar(ws, mensaje="Hi", semilla=2)       # ya liberado: se acepta de nuevo
        assert recibir_hasta(ws)[0]["tipo"] == "trabajo_iniciado"


# Un cliente que se conecta despues recibe el historial completo y marcado como historial.
def test_otro_dispositivo_recupera_historial(cliente):
    with cliente.websocket_connect("/ws") as ws1:
        ws1.receive_json()
        iniciar(ws1, mensaje="Hola", semilla=5)
        originales = recibir_hasta(ws1)
    cliente.app.state.gestor.esperar()
    with cliente.websocket_connect("/ws") as ws2:
        recibidos = []
        while True:
            ev = ws2.receive_json()
            if ev["tipo"] == "sincronizado":
                break
            recibidos.append(ev)
    assert [e["secuencia"] for e in recibidos] == [e["secuencia"] for e in originales]
    assert all(e["historial"] for e in recibidos)
    assert recibidos[-1]["datos"] == originales[-1]["datos"]


# Dos clientes conectados a la vez reciben los mismos eventos en vivo.
def test_difusion_a_varios_clientes(cliente):
    with cliente.websocket_connect("/ws") as a, cliente.websocket_connect("/ws") as b:
        a.receive_json()
        b.receive_json()
        iniciar(a, mensaje="Hi", semilla=3)
        ea, eb = recibir_hasta(a), recibir_hasta(b)
    assert [e["secuencia"] for e in ea] == [e["secuencia"] for e in eb]


# El historial se guarda en disco y un servidor nuevo lo recupera.
def test_persistencia_en_disco(datos):
    with TestClient(crear_app(datos)) as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="Hola", semilla=5)
            recibir_hasta(ws)
        c.app.state.gestor.esperar()
        id_original = c.app.state.gestor.trabajo_id
    with TestClient(crear_app(datos)) as c2:
        resp = c2.get("/trabajo").json()
        assert resp["trabajo_id"] == id_original and resp["estado"] == "completado"
        assert resp["historial"][-1]["tipo"] == "resultado"


# Un trabajo que quedo sin evento final al reiniciar se marca como fallido.
def test_trabajo_interrumpido_se_marca_fallido(datos):
    with TestClient(crear_app(datos)) as c:
        g = c.app.state.gestor
        g._emitir("trabajo_iniciado", {"parametros": {}}) if g.trabajo_id else None
    import os
    os.makedirs(datos, exist_ok=True)
    with open(os.path.join(datos, "trabajo_20990101_000000_aaaa.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"tipo": "trabajo_iniciado", "trabajo_id": "20990101_000000_aaaa", '
                '"secuencia": 1, "datos": {"parametros": {}}, "historial": false}\n{"tipo": "tab')
    with TestClient(crear_app(datos)) as c2:
        r = c2.get("/trabajo").json()
        assert r["estado"] == "fallido" and r["historial"][-1]["tipo"] == "trabajo_fallido"


# Una excepcion dentro del trabajo se informa como trabajo_fallido y libera el sistema.
def test_excepcion_en_trabajo(cliente, monkeypatch):
    def roto(self, *a, **k):
        raise RuntimeError("fallo simulado")
    monkeypatch.setattr(worker.SixState, "ejecutar", roto)
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hi")
        ev = recibir_hasta(ws)[-1]
    assert ev["tipo"] == "trabajo_fallido" and "fallo simulado" in ev["datos"]["error"]


# El dimensionamiento de qubits crece con el largo del mensaje y respeta el minimo.
def test_qubits_necesarios():
    assert worker.qubits_necesarios("a") == 200
    assert worker.qubits_necesarios("a" * 32) > worker.qubits_necesarios("a" * 8) > 200


# Las rutas HTTP de salud y trabajo responden.
def test_rutas_http(cliente):
    assert cliente.get("/salud").json()["ok"] is True
    assert cliente.get("/trabajo").json()["historial"] == []
