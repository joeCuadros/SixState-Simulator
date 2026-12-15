// Resultado final de una ejecucion: canal seguro, intrusion detectada o fallo.
import { UMBRAL_QBER } from "../hooks/useApi.js";
import "./TarjetaResultado.css";

function porcentaje(valor) {
  return valor == null ? "sin dato" : `${(valor * 100).toFixed(2)} %`;
}

export default function TarjetaResultado({ resultado, fallo }) {
  if (fallo) {
    return (
      <section className="resultado resultado--peligro" role="alert">
        <h2>La ejecucion fallo</h2>
        <p>{fallo.error}</p>
      </section>
    );
  }
  if (!resultado) return null;

  const intrusion = resultado.abortado;
  return (
    <section className={`resultado ${intrusion ? "resultado--peligro" : "resultado--ok"}`}>
      <h2>{intrusion ? "Intrusion detectada" : "Canal seguro"}</h2>
      {intrusion && <p>{resultado.motivo_aborto}</p>}

      <dl className="resultado__datos">
        <div>
          <dt>QBER</dt>
          <dd>{porcentaje(resultado.qber)}</dd>
          <small>Umbral {porcentaje(UMBRAL_QBER)}</small>
        </div>
        <div>
          <dt>Qubits enviados</dt>
          <dd>{resultado.n_qubits}</dd>
          <small>{resultado.tamizados} con base coincidente</small>
        </div>
        <div>
          <dt>Clave final</dt>
          <dd>{resultado.longitud_clave} bits</dd>
          <small>{resultado.errores_clave_final} diferencias</small>
        </div>
        {resultado.bits_conocidos_eve > 0 && (
          <div>
            <dt>Bits que Eve conoce</dt>
            <dd>{resultado.bits_conocidos_eve}</dd>
          </div>
        )}
      </dl>

      {!intrusion && (
        <div className="resultado__mensaje">
          <p>
            <span className="texto-suave">Mensaje original:</span> <code>{resultado.mensaje_original}</code>
          </p>
          <p>
            <span className="texto-suave">Descifrado por Bob:</span> <code>{resultado.mensaje_descifrado ?? "clave insuficiente"}</code>
          </p>
        </div>
      )}
    </section>
  );
}
