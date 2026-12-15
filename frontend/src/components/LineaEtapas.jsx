// Linea de tiempo de las etapas del protocolo, en vivo.
import "./LineaEtapas.css";

const NOMBRES = {
  preparacion: "Alice prepara los qubits",
  interceptacion: "Eve intercepta",
  medicion: "Bob mide",
  tamizado_y_qber: "Tamizado y estimacion de QBER",
};

export default function LineaEtapas({ etapas, conEve, terminado, fallido }) {
  const esperadas = ["preparacion", ...(conEve ? ["interceptacion"] : []), "medicion", "tamizado_y_qber"];
  return (
    <ol className="etapas" aria-label="Etapas del protocolo">
      {esperadas.map((nombre) => {
        const indice = etapas.indexOf(nombre);
        const vista = indice !== -1;
        const actual = vista && indice === etapas.length - 1 && !terminado && !fallido;
        const clase = actual ? "etapa etapa--actual" : vista ? "etapa etapa--lista" : "etapa";
        return (
          <li key={nombre} className={clase}>
            <span className="etapa__marca" />
            <span>{NOMBRES[nombre]}</span>
          </li>
        );
      })}
    </ol>
  );
}
