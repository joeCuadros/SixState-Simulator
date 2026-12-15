"""Pruebas del WebSocket, el hilo de trabajo y la persistencia."""

import threading

from fastapi.testclient import TestClient

from backend import worker
from backend.main import crear_app
from backend.test.conftest import recibir_hasta
from six_state.config import OperacionesCuanticas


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
    assert r["diferencias_muestra"] == 0 and not r["abortado"] and r["mensaje_descifrado"] == "Hola"


# Con Eve interceptando todo el protocolo aborta y no entrega mensaje.
def test_trabajo_con_espia_total_aborta(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hola", escenario="total", semilla=5)
        r = recibir_hasta(ws)[-1]["datos"]
    assert r["abortado"] and r["diferencias_muestra"] > 0 and r["fallos_eve"] > 0 and r["mensaje_descifrado"] is None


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


# Un trabajo que quedo en ejecucion al reiniciar se marca como fallido y el archivo sigue siendo JSON valido.
def test_trabajo_interrumpido_se_marca_fallido(datos):
    import json
    import os
    os.makedirs(datos, exist_ok=True)
    ruta = os.path.join(datos, "trabajo_20990101_000000_aaaa.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "trabajo_id": "20990101_000000_aaaa", "estado": "ejecutando",
                   "parametros": {}, "configuracion": {},
                   "eventos": [{"tipo": "trabajo_iniciado", "trabajo_id": "20990101_000000_aaaa",
                                "secuencia": 1, "datos": {"parametros": {}}, "historial": False}]}, f)
    with TestClient(crear_app(datos)) as c2:
        r = c2.get("/trabajo").json()
        assert r["estado"] == "fallido" and r["historial"][-1]["tipo"] == "trabajo_fallido"
    with open(ruta, encoding="utf-8") as f:
        assert json.load(f)["estado"] == "fallido"


# Un archivo danado se ignora y se recupera el trabajo anterior.
def test_archivo_danado_se_ignora(datos):
    import os
    with TestClient(crear_app(datos)) as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="Hola", semilla=5)
            recibir_hasta(ws)
        c.app.state.gestor.esperar()
        bueno = c.app.state.gestor.trabajo_id
    with open(os.path.join(datos, "trabajo_99990101_000000_zzzz.json"), "w", encoding="utf-8") as f:
        f.write('{"version": 1, "eventos": [')
    with TestClient(crear_app(datos)) as c2:
        assert c2.get("/trabajo").json()["trabajo_id"] == bueno


# El archivo de cada trabajo es un unico JSON valido con todos sus eventos.
def test_archivo_json_valido_por_trabajo(datos):
    import json
    import os
    with TestClient(crear_app(datos)) as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="Hi", semilla=2)
            eventos = recibir_hasta(ws)
        c.app.state.gestor.esperar()
    archivos = [n for n in os.listdir(datos) if n.endswith(".json")]
    assert len(archivos) == 1 and not [n for n in os.listdir(datos) if n.endswith(".tmp")]
    with open(os.path.join(datos, archivos[0]), encoding="utf-8") as f:
        doc = json.load(f)
    assert len(doc["eventos"]) == len(eventos) and doc["estado"] in ("completado", "abortado")


# El trabajo emite una traza con un registro por qubit para el seguimiento didactico.
def test_emite_traza_por_qubit(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hola", escenario="total", semilla=5)
        ev = recibir_hasta(ws)
    traza = [e for e in ev if e["tipo"] == "traza"][0]["datos"]
    assert len(traza["qubits"]) == ev[0]["datos"]["n_qubits"] and traza["con_eve"]
    assert any(q["causa"] == "eve" for q in traza["qubits"])


# Un qubit por caracter, sin margen: la cantidad de qubits es el largo del mensaje.
def test_un_qubit_por_caracter(cliente):
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        iniciar(ws, mensaje="Hola mundo", semilla=5)
        ev = recibir_hasta(ws)
    assert ev[0]["datos"]["n_qubits"] == 10
    assert len([q for q in [e for e in ev if e["tipo"] == "traza"][0]["datos"]["qubits"]]) == 10


# Con pocos qubits el resultado siempre es consistente: aborta (muestra vacia o diferencia) o informa el estado de cifrado.
def test_resultado_con_pocos_qubits_es_consistente(cliente):
    estados = set()
    with cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        for semilla in range(8):
            iniciar(ws, mensaje="Hola mundo!", semilla=semilla)
            r = recibir_hasta(ws)[-1]["datos"]
            estados.add(r["estado_cifrado"])
            if r["abortado"]:
                assert r["estado_cifrado"] == "abortado" and r["motivo_aborto"]
            else:
                assert r["estado_cifrado"] in ("ok", "clave_reutilizada") and r["mensaje_descifrado"] == "Hola mundo!"
    assert estados <= {"abortado", "ok", "clave_reutilizada"}


# El estado del servidor informa el backend activo y si tiene ruido.
def test_configuracion_informa_backend(cliente, monkeypatch):
    conf = cliente.get("/salud").json()["configuracion"]
    assert conf["backend"]["nombre"] == "aer" and conf["backend"]["ruido"] is False


# Con FakeManilaV2 el estado informa ruido y el resultado separa los fallos por Eve y por ruido.
def test_backend_con_ruido_se_informa(datos, monkeypatch):
    monkeypatch.setenv("SIXSTATE_BACKEND", "FakeManilaV2")
    OperacionesCuanticas.recargar_entorno()
    with TestClient(crear_app(datos)) as c:
        conf = c.get("/salud").json()["configuracion"]["backend"]
        assert conf["ruido"] is True and 0.01 < conf["error_lectura"] < 0.1
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="a" * 32, semilla=5)
            ev = recibir_hasta(ws)
    traza = [e for e in ev if e["tipo"] == "traza"][0]["datos"]
    assert traza["backend"]["ruido"] is True and traza["fallos_eve"] == 0
    assert ev[-1]["datos"]["fallos_ruido"] == traza["fallos_ruido"]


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
    assert worker.qubits_necesarios("Hola") == 4 and worker.qubits_necesarios("a" * 32) == 32
    assert worker.qubits_necesarios("") == 1


# Las rutas HTTP de salud y trabajo responden.
def test_rutas_http(cliente):
    assert cliente.get("/salud").json()["ok"] is True
    assert cliente.get("/trabajo").json()["historial"] == []


# Por defecto las tablas llegan completas (todas las filas) y con SIXSTATE_MAX_FILAS_TABLA se recortan.
def test_tablas_completas_y_tope_por_entorno(datos, monkeypatch):
    with TestClient(crear_app(datos + "_a")) as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="a" * 32, semilla=5)
            ev = recibir_hasta(ws)
    qubits = [e for e in ev if e["tipo"] == "tabla" and e["datos"]["tipo"] == "qubits"][0]
    assert len(qubits["datos"]["filas"]) == ev[0]["datos"]["n_qubits"]
    monkeypatch.setenv("SIXSTATE_MAX_FILAS_TABLA", "15")
    with TestClient(crear_app(datos + "_b")) as c:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
            iniciar(ws, mensaje="a" * 32, semilla=5)
            ev = recibir_hasta(ws)
    qubits = [e for e in ev if e["tipo"] == "tabla" and e["datos"]["tipo"] == "qubits"][0]
    assert len(qubits["datos"]["filas"]) == 15
