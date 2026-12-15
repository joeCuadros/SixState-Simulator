// Seguimiento didactico: elegir un qubit y verlo paso a paso, con el fallo en rojo.
import { construirPasos, fallosVecino, indicesConFallo, resumenDeQubit } from "../hooks/seguimiento.js";
import "./SeguimientoQubit.css";

const TITULOS_RESUMEN = {
  fallo: "Este qubit fallo: Alice y Bob difieren",
  aviso: "Eve altero este qubit, pero Bob acerto por azar",
  descartado: "Este qubit se descarto en el tamizado",
  ok: "Este qubit llego bien",
};

export default function SeguimientoQubit({ traza, seleccionado, onSeleccionar }) {
  const total = traza.qubits.length;
  const q = traza.qubits[seleccionado] ?? traza.qubits[0];
  const fallos = indicesConFallo(traza);
  const pasos = construirPasos(q, traza);
  const resumen = resumenDeQubit(q);
  const causa = q.x === 1 ? (q.causa === "eve" ? " (causa: Eve)" : " (causa: ruido)") : "";
  const ir = (i) => onSeleccionar(Math.min(Math.max(i, 0), total - 1));

  return (
    <section className="tarjeta seguimiento" aria-label="Seguimiento de un qubit">
      <h2>Seguimiento de un qubit</h2>
      <p className="texto-suave">
        Elija un qubit (o pulse una fila de la tabla) para ver que paso en cada etapa. Los pasos en rojo marcan donde
        fallo y por que.
      </p>

      <div className="seguimiento__controles">
        <button type="button" onClick={() => ir(q.i - 1)} disabled={q.i <= 0} aria-label="Qubit anterior">
          Anterior
        </button>
        <label>
          Qubit #
          <input
            type="number"
            min="0"
            max={total - 1}
            value={q.i}
            onChange={(e) => ir(Number(e.target.value) || 0)}
            aria-label="Numero de qubit"
          />
          <span className="texto-suave"> de {total - 1}</span>
        </label>
        <button type="button" onClick={() => ir(q.i + 1)} disabled={q.i >= total - 1} aria-label="Qubit siguiente">
          Siguiente
        </button>
        <button
          type="button"
          className="seguimiento__fallo"
          disabled={fallos.length === 0}
          onClick={() => onSeleccionar(fallosVecino(traza, q.i, 1))}
        >
          Siguiente fallo
        </button>
      </div>
      <p className="texto-suave seguimiento__conteo">
        {fallos.length === 0
          ? "Ningun qubit con fallo en esta ejecucion."
          : `${fallos.length} qubits con fallo (Alice y Bob difieren con bases iguales): ${traza.fallos_eve} por Eve y ${traza.fallos_ruido} por ruido del backend.`}
      </p>
      {fallos.length > 0 && (
        <div className="seguimiento__chips" aria-label="Qubits con fallo">
          {fallos.slice(0, 12).map((i) => (
            <button
              key={i}
              type="button"
              className={`chip chip--${traza.qubits[i].causa}${i === q.i ? " chip--activo" : ""}`}
              onClick={() => onSeleccionar(i)}
              title={traza.qubits[i].causa === "eve" ? "Fallo por Eve" : "Fallo por ruido"}
            >
              #{i} {traza.qubits[i].causa === "eve" ? "Eve" : "ruido"}
            </button>
          ))}
          {fallos.length > 12 && <span className="texto-suave">y {fallos.length - 12} mas</span>}
        </div>
      )}

      <div className={`seguimiento__resumen seguimiento__resumen--${resumen}`} role="status">
        Qubit #{q.i}: {TITULOS_RESUMEN[resumen]}{causa}
      </div>

      <ol className="pasos">
        {pasos.map((paso) => (
          <li key={paso.id} className={`paso paso--${paso.estado}`} data-estado={paso.estado}>
            <span className="paso__marca" aria-hidden="true" />
            <div>
              <strong>{paso.titulo}</strong>
              <p>{paso.texto}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
