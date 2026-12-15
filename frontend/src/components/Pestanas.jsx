// Pestanas de ejecuciones: una por trabajo recibido en esta sesion.
import "./Pestanas.css";

const ETIQUETAS_ESTADO = {
  ejecutando: "en curso",
  completado: "seguro",
  abortado: "intrusion",
  fallido: "fallo",
};

export default function Pestanas({ items, activa, onSeleccionar }) {
  return (
    <div className="pestanas" role="tablist" aria-label="Ejecuciones">
      {items.map((item, i) => (
        <button
          key={item.id}
          role="tab"
          type="button"
          aria-selected={item.id === activa}
          className={`pestana pestana--${item.estado}${item.id === activa ? " pestana--activa" : ""}`}
          onClick={() => onSeleccionar(item.id)}
        >
          <span>Ejecucion {i + 1}</span>
          <small>{ETIQUETAS_ESTADO[item.estado] ?? item.estado}</small>
        </button>
      ))}
    </div>
  );
}
