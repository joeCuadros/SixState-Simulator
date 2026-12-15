// Linea de tiempo de las etapas del protocolo, en vivo.
import "./LineaEtapas.css";

const NOMBRES = {
  preparacion: "Alice prepara los qubits",
  interceptacion: "Eve intercepta",
  medicion: "Bob mide",
  tamizado_y_muestra: "Tamizado y comparacion de la muestra",
};

// Explicacion corta de cada etapa para quien esta aprendiendo.
const AYUDAS = {
  preparacion: "Alice elige bits y bases al azar y los codifica en qubits.",
  interceptacion: "Eve mide algunos qubits y reenvia copias; si usa otra base, los altera.",
  medicion: "Bob mide cada qubit en una base elegida al azar.",
  tamizado_y_muestra: "Se descartan las bases distintas y se compara una muestra: una diferencia aborta.",
};

export default function LineaEtapas({ etapas, conEve, terminado, fallido }) {
  const esperadas = ["preparacion", ...(conEve ? ["interceptacion"] : []), "medicion", "tamizado_y_muestra"];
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
            <span>
              {NOMBRES[nombre]}
              <small className="etapa__ayuda">{AYUDAS[nombre]}</small>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
