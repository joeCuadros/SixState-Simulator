// Hook y utilidades de la API: contratos de los mensajes, validacion del formulario y
// llamadas HTTP al backend. Refleja backend/schemas.py (SolicitudTrabajo, ComandoCliente).
import { useCallback, useMemo } from "react";

// Limites del contrato (deben coincidir con backend/schemas.py).
export const LIMITES = { minLongitud: 1, maxLongitud: 32, maxBytesMensaje: 32 };

// Umbral de QBER del protocolo en six_state (informativo para la interfaz).
export const UMBRAL_QBER = 0.126;

// Escenarios de Eve aceptados por el backend.
export const ESCENARIOS = [
  { valor: "sin_espia", etiqueta: "Sin espia", descripcion: "El canal no tiene a Eve." },
  { valor: "parcial", etiqueta: "Espia parcial", descripcion: "Eve intercepta una parte de los qubits." },
  { valor: "total", etiqueta: "Espia total", descripcion: "Eve intercepta todos los qubits." },
];

// Valores iniciales del formulario.
export const formularioInicial = {
  modo: "longitud", // "longitud" (mensaje aleatorio) o "mensaje" (texto propio)
  longitud: 4,
  mensaje: "",
  escenario: "sin_espia",
  probabilidadEve: 0.5,
  semilla: "",
};

/** Cantidad de bytes UTF-8 de un texto (el backend limita bytes, no caracteres). */
export function bytesUtf8(texto) {
  return new TextEncoder().encode(texto).length;
}

/** Valida el formulario y devuelve { valida, errores } con un texto por campo invalido. */
export function validarFormulario(f) {
  const errores = {};
  if (f.modo === "mensaje") {
    if (f.mensaje.trim().length === 0) errores.mensaje = "Escriba un mensaje.";
    else if (bytesUtf8(f.mensaje) > LIMITES.maxBytesMensaje)
      errores.mensaje = `Maximo ${LIMITES.maxBytesMensaje} bytes (UTF-8).`;
  } else {
    const n = Number(f.longitud);
    if (!Number.isInteger(n) || n < LIMITES.minLongitud || n > LIMITES.maxLongitud)
      errores.longitud = `Entero entre ${LIMITES.minLongitud} y ${LIMITES.maxLongitud}.`;
  }
  if (f.escenario === "parcial") {
    const p = Number(f.probabilidadEve);
    if (!(p > 0 && p <= 1)) errores.probabilidadEve = "Debe ser mayor que 0 y hasta 1.";
  }
  if (f.semilla !== "" && !Number.isInteger(Number(f.semilla)))
    errores.semilla = "La semilla debe ser un entero.";
  return { valida: Object.keys(errores).length === 0, errores };
}

/** Convierte el formulario en el comando JSON que espera el WebSocket del backend. */
export function construirComando(f) {
  const parametros = { escenario: f.escenario };
  if (f.modo === "mensaje") parametros.mensaje = f.mensaje;
  else parametros.longitud_mensaje = Number(f.longitud);
  if (f.escenario === "parcial") parametros.probabilidad_eve = Number(f.probabilidadEve);
  if (f.semilla !== "") parametros.semilla = Number(f.semilla);
  return { accion: "iniciar", parametros };
}

/**
 * Resuelve las URLs del backend. Si las variables de entorno estan vacias se usa el
 * host con el que se abrio el panel y el puerto 8000.
 */
export function resolverUrls(env = {}, ubicacion = globalThis.location) {
  const host = ubicacion?.hostname || "localhost";
  const seguro = ubicacion?.protocol === "https:";
  const http = env.VITE_API_URL || `${seguro ? "https" : "http"}://${host}:8000`;
  const ws = env.VITE_WS_URL || `${seguro ? "wss" : "ws"}://${host}:8000/ws`;
  return { http: http.replace(/\/+$/, ""), ws };
}

/** Hook con las llamadas HTTP: salud del servidor y trabajo actual (con historial). */
export default function useApi(urlBase) {
  const pedir = useCallback(
    async (ruta) => {
      const respuesta = await fetch(`${urlBase}${ruta}`);
      if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status} en ${ruta}`);
      return respuesta.json();
    },
    [urlBase],
  );

  return useMemo(
    () => ({
      salud: () => pedir("/salud"),
      trabajo: () => pedir("/trabajo"),
      validarFormulario,
      construirComando,
    }),
    [pedir],
  );
}
