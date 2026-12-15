// Glosario plegable con explicaciones breves de los conceptos del protocolo.
import "./Glosario.css";

const TERMINOS = [
  ["Qubit", "La unidad de informacion cuantica. Aqui cada qubit transporta un bit (0 o 1) codificado en una base."],
  ["Base (Z, X, Y)", "La forma de codificar el bit. Si quien mide usa la misma base que quien envio, obtiene el bit correcto; si usa otra, obtiene un resultado al azar."],
  ["Tamizado (sifting)", "Alice y Bob dicen en publico que base usaron (no el bit) y se quedan solo con los qubits donde coincidieron. En Six-State coincide 1 de cada 3."],
  ["Eve", "Una espia que intercepta qubits, los mide y reenvia uno nuevo. Si mide en una base distinta, altera el qubit y puede dejar diferencias que se detectan."],
  ["Ruido del backend", "Los dispositivos cuanticos (y sus simuladores con ruido) leen mal algunos bits. Es otra causa de diferencias, distinta de Eve; el panel las cuenta por separado."],
  ["Muestra y diferencias", "Alice y Bob sacrifican la mitad de los bits coincidentes y los comparan en publico. Cada bit que no coincide es una diferencia."],
  ["Aborto", "Si hay UNA sola diferencia en la muestra se aborta: no se usa la clave. Si la muestra queda vacia tambien se aborta, porque no hay con que comprobar que no hubo espia."],
  ["Clave y cifrado", "Los bits coincidentes que no se revelaron forman la clave. Cada bit del mensaje se cifra con un bit de clave (XOR). Si la clave es mas corta que el mensaje se repite, y eso no es seguro."],
];

export default function Glosario() {
  return (
    <details className="tarjeta glosario">
      <summary>Glosario: que significa cada cosa</summary>
      <dl>
        {TERMINOS.map(([termino, texto]) => (
          <div key={termino}>
            <dt>{termino}</dt>
            <dd>{texto}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
