// Muestra el backend cuantico activo y avisa si es un simulador ideal sin ruido.
import { describirBackend } from "../hooks/seguimiento.js";
import "./BackendActivo.css";

export default function BackendActivo({ backend }) {
  const info = describirBackend(backend);
  if (!info) return null;
  return (
    <section className={`tarjeta backend${info.ruido ? " backend--ruido" : " backend--ideal"}`} aria-label="Backend activo">
      <h3>
        Backend: {info.nombre}{" "}
        <span className="backend__etiqueta">{info.ruido ? "con ruido" : "sin ruido"}</span>
      </h3>
      <p>{info.texto}</p>
      {!info.ruido && (
        <p className="backend__aviso" role="note">
          Para ver fallos por ruido use un backend fake, por ejemplo SIXSTATE_BACKEND=FakeManilaV2 en el .env, y reinicie
          el backend.
        </p>
      )}
    </section>
  );
}
