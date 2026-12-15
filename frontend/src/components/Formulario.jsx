// Formulario controlado para configurar un trabajo: mensaje y escenario de Eve.
import { ESCENARIOS, LIMITES } from "../hooks/useApi.js";
import "./Formulario.css";

export default function Formulario({ valores, errores = {}, ocupado = false, desconectado = false, onCambio, onEnviar }) {
  const cambiar = (campo) => (e) => onCambio({ ...valores, [campo]: e.target.value });
  const enviar = (e) => {
    e.preventDefault();
    onEnviar();
  };

  return (
    <form className="tarjeta formulario" onSubmit={enviar} noValidate>
      <h2>Nueva ejecucion</h2>

      <div className="formulario__segmentos" role="radiogroup" aria-label="Origen del mensaje">
        {[
          ["longitud", "Mensaje aleatorio"],
          ["mensaje", "Mensaje propio"],
        ].map(([valor, etiqueta]) => (
          <button
            key={valor}
            type="button"
            role="radio"
            aria-checked={valores.modo === valor}
            className={valores.modo === valor ? "segmento segmento--activo" : "segmento"}
            onClick={() => onCambio({ ...valores, modo: valor })}
          >
            {etiqueta}
          </button>
        ))}
      </div>

      {valores.modo === "longitud" ? (
        <label className="campo">
          <span>Longitud del mensaje (caracteres)</span>
          <input
            type="number"
            min={LIMITES.minLongitud}
            max={LIMITES.maxLongitud}
            value={valores.longitud}
            onChange={cambiar("longitud")}
          />
          <small className="texto-suave">
            Entre {LIMITES.minLongitud} y {LIMITES.maxLongitud} caracteres (1 qubit por caracter).
          </small>
          {errores.longitud && <small className="campo__error">{errores.longitud}</small>}
        </label>
      ) : (
        <label className="campo">
          <span>Mensaje</span>
          <input type="text" value={valores.mensaje} onChange={cambiar("mensaje")} placeholder="Hola" />
          {errores.mensaje && <small className="campo__error">{errores.mensaje}</small>}
        </label>
      )}

      <fieldset className="formulario__escenarios">
        <legend>Escenario de Eve</legend>
        {ESCENARIOS.map((esc) => (
          <label key={esc.valor} className={valores.escenario === esc.valor ? "opcion opcion--activa" : "opcion"}>
            <input
              type="radio"
              name="escenario"
              value={esc.valor}
              checked={valores.escenario === esc.valor}
              onChange={cambiar("escenario")}
            />
            <span>
              <strong>{esc.etiqueta}</strong>
              <small className="texto-suave">{esc.descripcion}</small>
            </span>
          </label>
        ))}
      </fieldset>

      {valores.escenario === "parcial" && (
        <label className="campo">
          <span>Probabilidad de intercepcion: {Number(valores.probabilidadEve).toFixed(2)}</span>
          <input
            type="range"
            min="0.05"
            max="1"
            step="0.05"
            value={valores.probabilidadEve}
            onChange={cambiar("probabilidadEve")}
          />
          {errores.probabilidadEve && <small className="campo__error">{errores.probabilidadEve}</small>}
        </label>
      )}

      <label className="campo">
        <span>Semilla (opcional)</span>
        <input type="text" inputMode="numeric" value={valores.semilla} onChange={cambiar("semilla")} placeholder="vacio = aleatoria" />
        {errores.semilla && <small className="campo__error">{errores.semilla}</small>}
      </label>

      <button className="formulario__enviar" type="submit" disabled={ocupado || desconectado}>
        {desconectado ? "Sin conexion" : ocupado ? "Hay un trabajo en curso..." : "Ejecutar"}
      </button>
    </form>
  );
}
