"""Experimento sobre el repositorio actual (SixState-Simulator).

Uso: python experimento.py RUTA_REPO BACKEND N_QUBITS REPETICIONES SALIDA.csv
BACKEND: 'aer' (ideal) o una clase fake, p. ej. FakeManilaV2.
Llama a SixState directamente, sin modificarlo. Una fila por ejecución.
"""
import csv, os, sys, time
repo, backend, n, reps, salida = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
os.environ["SIXSTATE_MODO"] = "fake"
os.environ["SIXSTATE_BACKEND"] = backend
os.environ["SIXSTATE_SEMILLA"] = "1000"
sys.path.insert(0, repo)
from six_state.sixstate import SixState
ESCENARIOS = [("sin_espia", 0.0), ("parcial", 0.25), ("parcial", 0.5), ("parcial", 0.75), ("total", 1.0)]
campos = ["backend","n_qubits","escenario","p","rep","semilla","abortado","motivo","coincidentes","bits_comparados",
          "diferencias_muestra","longitud_clave","errores_clave_final","bits_conocidos_eve","fallos_eve","fallos_ruido",
          "estado_cifrado","entregado_integro","segundos"]
msg = "x" * n
with open(salida, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, campos); w.writeheader()
    for esc, p in ESCENARIOS:
        for r in range(reps):
            sem = 1000 * int(p * 100) + r
            t = time.time()
            s = SixState(n_qubits=n, con_eve=esc != "sin_espia", probabilidad_eve=p if p else 1.0,
                         semilla=sem, salida=lambda x: None)
            res = s.ejecutar(mensaje=msg, mostrar=False)
            w.writerow(dict(backend=backend, n_qubits=n, escenario=esc, p=p, rep=r, semilla=sem,
                abortado=int(res.abortado), motivo=("vacia" if res.abortado and not res.indices_muestra else ("diferencias" if res.abortado else "")),
                coincidentes=len(res.indices_tamizados), bits_comparados=res.bits_comparados,
                diferencias_muestra=res.diferencias_muestra, longitud_clave=len(res.clave_alice),
                errores_clave_final=res.errores_clave_final, bits_conocidos_eve=res.bits_conocidos_eve,
                fallos_eve=res.fallos_eve, fallos_ruido=res.fallos_ruido, estado_cifrado=res.estado_cifrado,
                entregado_integro=int(res.mensaje_descifrado == msg), segundos=round(time.time() - t, 2)))
            f.flush()
