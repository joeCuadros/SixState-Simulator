// Indicador del estado de la conexion con el backend.
import "./EstadoConexion.css";

const ETIQUETAS = {
  conectando: "Conectando...",
  conectado: "Conectado",
  desconectado: "Desconectado",
};

export default function EstadoConexion({ conexion, intentos = 0, sincronizado = false }) {
  let texto = ETIQUETAS[conexion] ?? conexion;
  if (conexion === "conectado" && !sincronizado) texto = "Sincronizando...";
  if (conexion === "desconectado" && intentos > 0) texto = `Reconectando (intento ${intentos})`;
  return (
    <span className={`conexion conexion--${conexion}`} role="status" aria-live="polite">
      <span className="conexion__punto" />
      {texto}
    </span>
  );
}
