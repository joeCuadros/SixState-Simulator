// Tabla generica con desplazamiento horizontal, usada para las tablas que emite SixState.
import "./TablaDatos.css";

export default function TablaDatos({ titulo, columnas, filas }) {
  return (
    <section className="tabla tarjeta">
      <h3>{titulo}</h3>
      <div className="tabla__contenedor">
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
            {filas.map((fila, i) => (
              <tr key={i}>
                {fila.map((celda, j) => (
                  <td key={j}>{String(celda)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
