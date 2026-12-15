// Resumen de los parametros de una ejecucion (escenario, mensaje, cantidad de qubits).
import { ESCENARIOS } from "../hooks/useApi.js";
import "./ResumenTrabajo.css";

export default function ResumenTrabajo({ ejecucion }) {
  const escenario = ESCENARIOS.find((e) => e.valor === ejecucion.parametros?.escenario);
  const backend = ejecucion.traza?.backend ?? ejecucion.configuracion?.backend;
  return (
    <section className="tarjeta resumen">
      <div>
        <span className="texto-suave">Escenario</span>
        <strong>{escenario?.etiqueta ?? "-"}</strong>
      </div>
      <div>
        <span className="texto-suave">Mensaje</span>
        <strong className="resumen__mensaje">{ejecucion.mensaje ?? "-"}</strong>
      </div>
      <div>
        <span className="texto-suave">Qubits</span>
        <strong>{ejecucion.nQubits ?? "-"}</strong>
      </div>
      {backend && (
        <div>
          <span className="texto-suave">Backend</span>
          <strong>
            {backend.nombre} ({backend.ruido ? "con ruido" : "sin ruido"})
          </strong>
        </div>
      )}
      <div>
        <span className="texto-suave">Identificador</span>
        <strong className="resumen__id">{ejecucion.id}</strong>
      </div>
    </section>
  );
}
