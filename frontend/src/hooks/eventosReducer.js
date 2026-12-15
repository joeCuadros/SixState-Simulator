// Reductor puro del estado del socket: convierte los eventos del backend en ejecuciones.
// Contrato de eventos: backend/schemas.py (EventoServidor).

export const estadoInicial = {
  conexion: "conectando", // conectando | conectado | desconectado
  intentos: 0,
  sincronizado: false, // true cuando el servidor termino de reenviar el historial
  servidor: null, // ultimo resumen de estado enviado por el servidor
  runs: {}, // ejecuciones por trabajo_id
  orden: [], // ids en orden de aparicion
  activa: null, // id de la ejecucion mostrada
  error: null, // ultimo error efimero { codigo, detalle }
};

function nuevaEjecucion(id) {
  return {
    id,
    parametros: null,
    mensaje: null,
    nQubits: null,
    etapas: [],
    tablas: [],
    configuracion: null,
    traza: null,
    resultado: null,
    fallo: null,
    ultimaSec: 0,
  };
}

/** Estado derivado de una ejecucion: ejecutando | completado | abortado | fallido. */
export function estadoDeEjecucion(run) {
  if (run.fallo) return "fallido";
  if (run.resultado) return run.resultado.abortado ? "abortado" : "completado";
  return "ejecutando";
}

function aplicarAEjecucion(run, ev) {
  const copia = { ...run, ultimaSec: ev.secuencia };
  switch (ev.tipo) {
    case "trabajo_iniciado":
      copia.parametros = ev.datos.parametros;
      copia.mensaje = ev.datos.mensaje;
      copia.nQubits = ev.datos.n_qubits;
      copia.configuracion = ev.datos.configuracion ?? null;
      break;
    case "etapa":
      copia.etapas = [...run.etapas, ev.datos.nombre];
      break;
    case "tabla":
      copia.tablas = [...run.tablas, ev.datos];
      break;
    case "traza":
      copia.traza = ev.datos;
      break;
    case "resultado":
      copia.resultado = ev.datos;
      break;
    case "trabajo_fallido":
      copia.fallo = ev.datos;
      break;
    default:
      break;
  }
  return copia;
}

function aplicarEvento(estado, ev) {
  // Eventos efimeros (secuencia 0): no pertenecen a ninguna ejecucion.
  if (ev.tipo === "sincronizado") return { ...estado, sincronizado: true, servidor: ev.datos, error: null };
  if (ev.tipo === "estado") return { ...estado, servidor: ev.datos };
  if (ev.tipo === "error") return { ...estado, error: ev.datos };

  // Eventos del trabajo: se descartan los ya vistos (reenvio del historial al reconectar).
  const id = ev.trabajo_id;
  if (!id) return estado;
  const existente = estado.runs[id];
  const run = existente ?? nuevaEjecucion(id);
  if (ev.secuencia <= run.ultimaSec) return estado;
  const runs = { ...estado.runs, [id]: aplicarAEjecucion(run, ev) };
  if (existente) return { ...estado, runs };
  return { ...estado, runs, orden: [...estado.orden, id], activa: id, error: null };
}

export function reducer(estado, accion) {
  switch (accion.tipo) {
    case "conexion":
      return {
        ...estado,
        conexion: accion.estado,
        intentos: accion.intentos ?? estado.intentos,
        // Al perder la conexion el historial vuelve a quedar pendiente de sincronizar.
        sincronizado: accion.estado === "conectado" ? estado.sincronizado : false,
      };
    case "evento":
      return aplicarEvento(estado, accion.evento);
    case "seleccionar":
      return estado.runs[accion.id] ? { ...estado, activa: accion.id } : estado;
    case "limpiar_error":
      return { ...estado, error: null };
    default:
      return estado;
  }
}
