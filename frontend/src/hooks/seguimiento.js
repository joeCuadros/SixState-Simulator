// Logica pura del seguimiento didactico de un qubit: convierte el registro compacto que
// emite el backend (traza) en pasos con explicacion en lenguaje simple y estado de color.
// Formato del registro: ver six_state/sixstate.py (construir_traza).

/** Indices de los qubits en los que Alice y Bob difieren con bases iguales (los "fallos"). */
export function indicesConFallo(traza) {
  return traza.qubits.filter((q) => q.x === 1).map((q) => q.i);
}

/** Siguiente (o anterior) fallo respecto de un indice; da la vuelta al llegar al final. */
export function fallosVecino(traza, actual, direccion = 1) {
  const fallos = indicesConFallo(traza);
  if (fallos.length === 0) return null;
  if (direccion > 0) return fallos.find((i) => i > actual) ?? fallos[0];
  return [...fallos].reverse().find((i) => i < actual) ?? fallos[fallos.length - 1];
}

/** Texto del error de lectura de un backend con ruido, por ejemplo "3.7 %". */
function porcentajeLectura(backend) {
  return backend?.error_lectura == null ? null : `${(backend.error_lectura * 100).toFixed(1)} %`;
}

const CAUSAS = {
  eve: (q) =>
    `Causa: ERROR POR EVE. Eve midio en la base ${q.e[0]} en vez de la base ${q.a[1]} de Alice. Al medir en una base distinta cambio el estado del qubit, y Bob recibio un estado que ya no era el original (solo acierta la mitad de las veces).`,
  ruido: (q, traza) => {
    const lectura = porcentajeLectura(traza.backend);
    const donde = traza.backend?.ruido
      ? `ruido del backend simulado (${traza.backend.nombre}${lectura ? `, error de lectura medio ${lectura}` : ""})`
      : "ruido del canal";
    return `Causa: ERROR POR RUIDO, no por Eve. Fue ${donde}: el dispositivo leyo el bit equivocado aunque las bases coincidian.`;
  },
};

/**
 * Pasos de la vida de un qubit. Cada paso: { id, titulo, estado, texto }.
 * estado: ok (verde), fallo (rojo), aviso (ambar) u omitido (gris).
 */
export function construirPasos(q, traza) {
  const [aBit, aBase] = q.a;
  const [bBase, bBit] = q.b;
  const coincide = q.c === 1;
  const error = q.x === 1;
  const pasos = [];

  pasos.push({
    id: "alice",
    titulo: "Alice prepara",
    estado: "ok",
    texto: `Alice eligio el bit ${aBit} y lo guardo en el qubit usando la base ${aBase}. La base es la "direccion" en la que se codifica el bit.`,
  });

  if (!traza.con_eve) {
    pasos.push({ id: "eve", titulo: "Canal", estado: "ok", texto: "No hay espia en este escenario: el qubit viaja sin ser tocado." });
  } else if (!q.e) {
    pasos.push({ id: "eve", titulo: "Eve", estado: "ok", texto: "Eve no intercepto este qubit; llego intacto a Bob." });
  } else if (q.e[2] === 1) {
    pasos.push({
      id: "eve",
      titulo: "Eve",
      estado: error ? "fallo" : "aviso",
      texto: `Eve intercepto y midio en la base ${q.e[0]}, distinta de la de Alice (${aBase}). Medir en otra base da un resultado al azar (obtuvo ${q.e[1]}) y destruye el estado original; despues reenvio un qubit nuevo en su propia base.`,
    });
  } else {
    pasos.push({
      id: "eve",
      titulo: "Eve",
      estado: "aviso",
      texto: `Eve intercepto y midio en la misma base que Alice (${aBase}): conocio el bit ${q.e[1]} sin alterar nada. Este es el caso en que espia sin dejar rastro.`,
    });
  }

  let textoBob = `Bob midio en la base ${bBase} y obtuvo ${bBit}.`;
  let estadoBob = "ok";
  if (!coincide) {
    textoBob += " Su base no coincide con la de Alice, asi que este resultado es solo azar.";
  } else if (error) {
    estadoBob = "fallo";
    textoBob = `FALLO: Bob obtuvo ${bBit} pero Alice envio ${aBit}. ${CAUSAS[q.causa]?.(q, traza) ?? ""}`;
  } else if (q.e && q.e[2] === 1) {
    estadoBob = "aviso";
    textoBob += " Aunque Eve altero el estado, Bob acerto por azar (50 %): este qubit no delata a Eve.";
  }
  pasos.push({ id: "bob", titulo: "Bob mide", estado: estadoBob, texto: textoBob });

  pasos.push(
    coincide
      ? { id: "tamizado", titulo: "Tamizado", estado: "ok", texto: `Las bases coinciden (${aBase} y ${bBase}): Alice y Bob conservan este bit.` }
      : {
          id: "tamizado",
          titulo: "Tamizado",
          estado: "omitido",
          texto: "Las bases son distintas: se descarta este qubit. Se pierden en promedio 2 de cada 3 qubits.",
        },
  );

  if (!coincide) {
    pasos.push({ id: "muestra", titulo: "Muestra", estado: "omitido", texto: "No aplica: el qubit fue descartado." });
    pasos.push({ id: "clave", titulo: "Clave y cifrado", estado: "omitido", texto: "No aplica: el qubit fue descartado." });
    return pasos;
  }

  if (q.d === "muestra") {
    pasos.push({
      id: "muestra",
      titulo: "Muestra",
      estado: error ? "fallo" : "ok",
      texto: error
        ? "Este bit se uso para comprobar el canal: Alice y Bob lo compararon en publico y NO coincidieron. Una sola diferencia en la muestra basta para abortar el protocolo."
        : "Este bit se uso para comprobar el canal: Alice y Bob lo compararon en publico y coincidieron.",
    });
    pasos.push({ id: "clave", titulo: "Clave y cifrado", estado: "omitido", texto: "Este bit se revelo en la muestra, asi que ya no puede formar parte de la clave secreta." });
    return pasos;
  }

  pasos.push({ id: "muestra", titulo: "Muestra", estado: "ok", texto: "No fue elegido para la muestra." });
  if (q.d === "sin_clave") {
    pasos.push({ id: "clave", titulo: "Clave y cifrado", estado: "aviso", texto: "El protocolo se aborto, por lo que no se genero clave." });
    return pasos;
  }

  let textoClave = `Es el bit ${q.j + 1} de la clave secreta compartida.`;
  if (q.k !== null && q.k !== undefined) {
    textoClave +=
      q.u > 1
        ? ` Cifra (XOR) ${q.u} bits del mensaje, empezando por el bit ${q.k + 1}: como la clave es mas corta que el mensaje, se repite (no es seguro).`
        : ` Cifra (XOR) el bit ${q.k + 1} del mensaje.`;
  } else if (traza.estado_cifrado === "clave_insuficiente") textoClave += " No se uso para cifrar: no hay clave suficiente.";
  else if (traza.bits_mensaje > 0) textoClave += " No hizo falta: el mensaje ya quedo cifrado con bits anteriores.";
  if (error) textoClave += " Pero Alice y Bob difieren aqui, asi que su clave quedo distinta en esta posicion.";
  pasos.push({ id: "clave", titulo: "Clave y cifrado", estado: error ? "fallo" : "ok", texto: textoClave });
  return pasos;
}

/** Estado global de un qubit para el encabezado: fallo, aviso, descartado u ok. */
export function resumenDeQubit(q) {
  if (q.x === 1) return "fallo";
  if (q.c === 0) return "descartado";
  if (q.e && q.e[2] === 1) return "aviso";
  return "ok";
}

/**
 * Describe el backend activo: nombre, si tiene ruido y cuantos errores de lectura
 * se esperan por cada `coincidentes` qubits con base coincidente.
 */
export function describirBackend(info, coincidentes = null) {
  if (!info) return null;
  const lectura = porcentajeLectura(info);
  const esperados = info.ruido && info.error_lectura != null && coincidentes != null ? info.error_lectura * coincidentes : null;
  let texto;
  if (info.modo === "real") texto = `Hardware real de IBM (${info.nombre}): el ruido es el del dispositivo.`;
  else if (info.ruido)
    texto = `${info.nombre}: simulador con ruido${lectura ? ` (error de lectura medio ${lectura})` : ""}. Por cada 100 qubits con base coincidente se esperan alrededor de ${info.error_lectura != null ? Math.round(info.error_lectura * 100) : "algunos"} lecturas equivocadas por ruido.`;
  else texto = "aer: simulador ideal SIN ruido. No habra fallos por ruido; solo los que cause Eve.";
  return { nombre: info.nombre, ruido: Boolean(info.ruido), texto, esperados };
}
