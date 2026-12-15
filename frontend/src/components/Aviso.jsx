// Aviso descartable para errores efimeros del servidor (por ejemplo trabajo en curso).
import "./Aviso.css";

const TEXTOS = {
  trabajo_en_curso: "Ya hay un trabajo en ejecucion. Espere a que termine.",
  comando_invalido: "El servidor rechazo los parametros enviados.",
  json_invalido: "El servidor no pudo leer el mensaje enviado.",
};

export default function Aviso({ error, onCerrar }) {
  if (!error) return null;
  const detalle = Array.isArray(error.detalle) ? error.detalle.join(" | ") : error.detalle;
  return (
    <div className="aviso" role="alert">
      <div>
        <strong>{TEXTOS[error.codigo] ?? "Error del servidor"}</strong>
        {detalle && <div className="texto-suave">{detalle}</div>}
      </div>
      <button type="button" onClick={onCerrar} aria-label="Cerrar aviso">
        Cerrar
      </button>
    </div>
  );
}
