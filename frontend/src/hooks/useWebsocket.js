// Hook del WebSocket: conexion, reconexion con espera creciente, recepcion del historial
// (marcado por el servidor) y eventos en vivo. Toda la logica del socket vive aqui.
import { useCallback, useEffect, useReducer, useRef } from "react";

import { estadoDeEjecucion, estadoInicial, reducer } from "./eventosReducer.js";

const ESPERA_MINIMA_MS = 1000;
const ESPERA_MAXIMA_MS = 15000;

/** Espera antes del reintento numero n (0, 1, 2...): 1 s, 2 s, 4 s... hasta 15 s. */
export function esperaDeReintento(n) {
  return Math.min(ESPERA_MINIMA_MS * 2 ** n, ESPERA_MAXIMA_MS);
}

/**
 * @param {string} url URL ws:// o wss:// del backend.
 * @param {{ WebSocketImpl?: typeof WebSocket }} opciones Permite inyectar un WebSocket falso en pruebas.
 */
export default function useWebsocket(url, { WebSocketImpl } = {}) {
  const [estado, despachar] = useReducer(reducer, estadoInicial);
  const socketRef = useRef(null);

  useEffect(() => {
    const Implementacion = WebSocketImpl ?? globalThis.WebSocket;
    let cerradoPorNosotros = false;
    let intentos = 0;
    let temporizador = null;

    const conectar = () => {
      despachar({ tipo: "conexion", estado: "conectando", intentos });
      const socket = new Implementacion(url);
      socketRef.current = socket;

      socket.onopen = () => {
        intentos = 0;
        despachar({ tipo: "conexion", estado: "conectado", intentos: 0 });
      };
      socket.onmessage = (mensaje) => {
        try {
          despachar({ tipo: "evento", evento: JSON.parse(mensaje.data) });
        } catch {
          // Mensaje que no es JSON: se ignora.
        }
      };
      socket.onclose = () => {
        if (cerradoPorNosotros) return;
        despachar({ tipo: "conexion", estado: "desconectado", intentos });
        temporizador = setTimeout(conectar, esperaDeReintento(intentos));
        intentos += 1;
      };
      socket.onerror = () => socket.close();
    };

    conectar();
    return () => {
      cerradoPorNosotros = true;
      clearTimeout(temporizador);
      socketRef.current?.close();
    };
  }, [url, WebSocketImpl]);

  /** Envia un objeto JSON al servidor; devuelve false si el socket no esta abierto. */
  const enviar = useCallback((objeto) => {
    const socket = socketRef.current;
    if (!socket || socket.readyState !== 1) return false;
    socket.send(JSON.stringify(objeto));
    return true;
  }, []);

  const iniciar = useCallback((comando) => enviar(comando), [enviar]);
  const pedirEstado = useCallback(() => enviar({ accion: "estado" }), [enviar]);
  const seleccionar = useCallback((id) => despachar({ tipo: "seleccionar", id }), []);
  const limpiarError = useCallback(() => despachar({ tipo: "limpiar_error" }), []);

  const ejecuciones = estado.orden.map((id) => ({ ...estado.runs[id], estado: estadoDeEjecucion(estado.runs[id]) }));
  const ultima = ejecuciones[ejecuciones.length - 1];
  // Hay un trabajo en curso si la ultima ejecucion aun no tiene resultado ni fallo.
  const ocupado = estado.conexion === "conectado" && ultima?.estado === "ejecutando";

  return {
    conexion: estado.conexion,
    intentos: estado.intentos,
    sincronizado: estado.sincronizado,
    servidor: estado.servidor,
    error: estado.error,
    ejecuciones,
    activa: estado.activa,
    ocupado,
    iniciar,
    pedirEstado,
    seleccionar,
    limpiarError,
  };
}
