// Tabla generica con scroll interno y cabecera fija, usada para las tablas que emite SixState.
// Las celdas "error (Eve)" se pintan en rojo y "error (ruido)" en naranja; si se entrega onFila, las filas son seleccionables.
import { useEffect, useRef } from "react";

import "./TablaDatos.css";

/** Clase de color de una celda de resultado: error por Eve (rojo) o por ruido (naranja). */
function claseCelda(celda) {
  const texto = String(celda);
  if (texto === "error (ruido)") return "celda--ruido";
  if (texto.startsWith("error")) return "celda--error";
  return undefined;
}

export default function TablaDatos({ titulo, columnas, filas, onFila, filaSeleccionada }) {
  const contenedor = useRef(null);

  // Al seleccionar desde otro lugar, desplaza el contenedor (no la pagina) hasta la fila.
  useEffect(() => {
    const cont = contenedor.current;
    if (filaSeleccionada == null || !cont || typeof cont.scrollTo !== "function") return;
    const fila = cont.querySelector(`[data-fila="${filaSeleccionada}"]`);
    if (fila) cont.scrollTo({ top: Math.max(fila.offsetTop - 60, 0) });
  }, [filaSeleccionada]);

  return (
    <section className="tabla tarjeta">
      <div className="tabla__cabecera">
        <h3>{titulo}</h3>
        <small className="texto-suave">{filas.length} filas{onFila ? " (pulse una fila para seguir ese qubit)" : ""}</small>
      </div>
      <div className="tabla__contenedor" ref={contenedor}>
        <table>
          <thead>
            <tr>
              {columnas.map((c) => (
                <th key={c} scope="col">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((fila, i) => {
              const conError = fila.some((c) => String(c).startsWith("error"));
              const seleccionable = Boolean(onFila);
              const clases = [conError ? "fila--error" : "", filaSeleccionada === fila[0] ? "fila--seleccionada" : "", seleccionable ? "fila--clic" : ""]
                .filter(Boolean)
                .join(" ");
              return (
                <tr
                  key={i}
                  data-fila={fila[0]}
                  className={clases || undefined}
                  onClick={seleccionable ? () => onFila(fila[0]) : undefined}
                  onKeyDown={seleccionable ? (e) => (e.key === "Enter" ? onFila(fila[0]) : null) : undefined}
                  tabIndex={seleccionable ? 0 : undefined}
                >
                  {fila.map((celda, j) => (
                    <td key={j} className={claseCelda(celda)}>
                      {String(celda)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
