// Resultado final de una ejecucion: canal seguro, aborto por diferencias, aborto por muestra
// vacia o fallo. Muestra las diferencias de la muestra y los fallos por Eve frente a ruido.
import { describirBackend } from "../hooks/seguimiento.js";
import "./TarjetaResultado.css";

// Compara el mensaje original con el descifrado por Bob, caracter por caracter (puntos de codigo).
// Devuelve cada caracter de Bob con una marca si no coincide o es un caracter de reemplazo (UTF-8 invalido).
export function compararMensajes(original, descifrado) {
  const orig = Array.from(original ?? "");
  const desc = Array.from(descifrado ?? "");
  const caracteres = desc.map((c, i) => ({ c, mal: c === "\uFFFD" || c !== orig[i] }));
  const corrupto = desc.includes("\uFFFD");
  const iguales = orig.length === desc.length && caracteres.every((x) => !x.mal);
  return { caracteres, corrupto, iguales, erroneos: caracteres.filter((x) => x.mal).length + Math.max(0, orig.length - desc.length) };
}

function MensajeBob({ resultado }) {
  const cmp = compararMensajes(resultado.mensaje_original, resultado.mensaje_descifrado);
  return (
    <div className="resultado__mensaje">
      <p>
        <span className="texto-suave">Mensaje original:</span> <code>{resultado.mensaje_original}</code>
      </p>
      <p>
        <span className="texto-suave">Descifrado por Bob:</span>{" "}
        <code className={cmp.iguales ? "" : "mensaje--corrupto"}>
          {cmp.iguales
            ? resultado.mensaje_descifrado
            : cmp.caracteres.map((x, i) => (
                <span key={i} className={x.mal ? "caracter--mal" : undefined}>
                  {x.c}
                </span>
              ))}
        </code>
      </p>
      {!cmp.iguales && (
        <p className="texto-suave">
          Bob no recupero el mensaje: {cmp.erroneos} caracter(es) distinto(s) en rojo
          {cmp.corrupto && "; los simbolos de reemplazo indican bytes que ya no forman texto UTF-8 valido"}.
        </p>
      )}
    </div>
  );
}

// Explica la regla de cifrado: 8 bits por byte UTF-8, un bit de clave por bit de mensaje.
function ReglaCifrado({ resultado }) {
  const bytes = resultado.bits_mensaje / 8;
  return (
    <p className="texto-suave">
      Regla de cifrado: cada byte UTF-8 del mensaje son 8 bits y cada bit se combina (XOR) con un bit de clave. Este
      mensaje tiene {bytes} byte(s) = {resultado.bits_mensaje} bits y la clave final tiene {resultado.longitud_clave} bits.
      Como se envia 1 qubit por caracter, la clave casi nunca alcanza y se repite de forma ciclica.
    </p>
  );
}

// Explica por que la muestra no vio los fallos de Eve cuando la clave final difiere.
function ExplicacionNoDetectado({ resultado }) {
  return (
    <div className="resultado__aviso" role="alert">
      <strong>Por que no se detecto.</strong>
      <p>
        La muestra publica comparo solo {resultado.bits_comparados} bit(s) y no encontro diferencias. Pero hay{" "}
        {resultado.fallos_eve} fallo(s) por Eve y {resultado.fallos_ruido} por ruido entre los {resultado.tamizados} qubits
        con base coincidente. {resultado.errores_clave_final} de ellos cayeron en la clave final (fuera de la muestra), asi
        que Alice y Bob creen compartir una clave que en realidad es distinta.
      </p>
      <p>
        Una muestra pequena no garantiza detectar a Eve: la probabilidad de verla crece con el tamano de la muestra.
      </p>
    </div>
  );
}

function EstadoCifrado({ resultado }) {
  switch (resultado.estado_cifrado) {
    case "ok":
      return (
        <>
          <MensajeBob resultado={resultado} />
          <ReglaCifrado resultado={resultado} />
        </>
      );
    case "clave_reutilizada":
      return (
        <div className="resultado__aviso" role="alert">
          <strong>Clave corta: se repitio para cifrar (no es seguro).</strong>
          <p>
            La clave tiene {resultado.longitud_clave} bits y el mensaje necesita {resultado.bits_mensaje}. La clave se
            repite de forma ciclica: Bob puede descifrar si la clave es igual a la de Alice, pero repetir la clave rompe
            la seguridad de la libreta de un solo uso.
          </p>
          <MensajeBob resultado={resultado} />
          <ReglaCifrado resultado={resultado} />
        </div>
      );
    case "clave_insuficiente":
      return (
        <div className="resultado__aviso" role="alert">
          <strong>Clave insuficiente: el mensaje no se cifro.</strong>
          <p>No quedo ningun bit de clave despues de la muestra, asi que no hay con que cifrar.</p>
        </div>
      );
    case "abortado":
      return (
        <div className="resultado__aviso">
          <strong>No se cifro nada.</strong>
          <p>El protocolo se aborto antes de generar la clave, por eso no hay mensaje cifrado.</p>
        </div>
      );
    default:
      return null;
  }
}

export default function TarjetaResultado({ resultado, fallo, backend }) {
  if (fallo) {
    return (
      <section className="resultado resultado--peligro" role="alert">
        <h2>La ejecucion fallo</h2>
        <p>{fallo.error}</p>
      </section>
    );
  }
  if (!resultado) return null;

  const sinMuestra = resultado.abortado && resultado.bits_comparados === 0;
  const porDiferencias = resultado.abortado && !sinMuestra;
  const cifrado = resultado.estado_cifrado === "ok" || resultado.estado_cifrado === "clave_reutilizada";
  const recibido = cifrado && compararMensajes(resultado.mensaje_original, resultado.mensaje_descifrado).iguales;
  const clavesDistintas = !resultado.abortado && resultado.errores_clave_final > 0;
  const noRecuperado = !resultado.abortado && cifrado && !recibido;
  let titulo = "Canal seguro";
  let tono = "resultado--ok";
  if (sinMuestra) {
    titulo = "Protocolo abortado: muestra vacia";
    tono = "resultado--aviso";
  } else if (porDiferencias) {
    titulo = "Diferencias detectadas: protocolo abortado";
    tono = "resultado--peligro";
  } else if (clavesDistintas || noRecuperado) {
    titulo = "Sin diferencias en la muestra, pero la clave final difiere";
    tono = "resultado--peligro";
  } else if (resultado.estado_cifrado === "clave_insuficiente") {
    titulo = "Sin clave para cifrar";
    tono = "resultado--aviso";
  } else if (resultado.estado_cifrado === "clave_reutilizada") {
    titulo = "Mensaje recibido, pero con clave reutilizada";
    tono = "resultado--aviso";
  }
  const info = describirBackend(backend, resultado.tamizados);

  return (
    <section className={`resultado ${tono}`}>
      <h2>{titulo}</h2>
      {resultado.abortado && <p>{resultado.motivo_aborto}</p>}
      {porDiferencias && (
        <p className="texto-suave">
          El protocolo no puede saber si la causa fue Eve o el ruido del backend; abajo se muestra la causa real en esta
          simulacion.
        </p>
      )}

      <dl className="resultado__datos">
        <div>
          <dt>Diferencias en la muestra</dt>
          <dd>
            {resultado.diferencias_muestra} de {resultado.bits_comparados}
          </dd>
          <small>bits comparados en publico</small>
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

      <div className="causas" aria-label="Fallos por causa">
        <div className="causa causa--eve">
          <strong>{resultado.fallos_eve}</strong>
          <span>fallos por Eve</span>
        </div>
        <div className="causa causa--ruido">
          <strong>{resultado.fallos_ruido}</strong>
          <span>fallos por ruido del backend</span>
        </div>
        <p className="texto-suave causas__nota">
          Se cuentan en todos los {resultado.tamizados} qubits con base coincidente (no solo en la muestra).
          {info && !info.ruido && " El backend activo es un simulador ideal: no puede haber fallos por ruido."}
          {info && info.ruido && info.esperados != null &&
            ` Con este backend se esperaban unos ${info.esperados.toFixed(1)} fallos por ruido; con pocos qubits es normal no ver ninguno.`}
        </p>
      </div>

      {(clavesDistintas || noRecuperado) && <ExplicacionNoDetectado resultado={resultado} />}
      <EstadoCifrado resultado={resultado} />
    </section>
  );
}
