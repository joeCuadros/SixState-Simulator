// Pruebas del hook del WebSocket: conexion, historial, reconexion y envio de comandos.
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import useWebsocket, { esperaDeReintento } from "../src/hooks/useWebsocket.js";
import { WebSocketFalso, evento, resultadoSeguro, sincronizado } from "./utilidades.js";

const montar = () => renderHook(() => useWebsocket("ws://prueba/ws", { WebSocketImpl: WebSocketFalso }));

beforeEach(() => {
  vi.useFakeTimers();
  WebSocketFalso.reiniciar();
});
afterEach(() => vi.useRealTimers());

describe("useWebsocket", () => {
  // Al abrir el socket el estado pasa a conectado y espera la sincronizacion.
  it("conecta y espera el historial", () => {
    const { result } = montar();
    expect(result.current.conexion).toBe("conectando");
    act(() => WebSocketFalso.ultima().abrir());
    expect(result.current.conexion).toBe("conectado");
    expect(result.current.sincronizado).toBe(false);
    act(() => WebSocketFalso.ultima().recibir(sincronizado()));
    expect(result.current.sincronizado).toBe(true);
  });

  // El historial reenviado crea la ejecucion del ultimo trabajo (recuperacion desde otro dispositivo).
  it("recupera el historial al conectarse", () => {
    const { result } = montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "total" }, mensaje: "Hola", n_qubits: 220 }, true));
      ws.recibir(evento("resultado", "T1", 2, { ...resultadoSeguro, abortado: true }, true));
      ws.recibir(sincronizado({ estado: "abortado" }));
    });
    expect(result.current.ejecuciones).toHaveLength(1);
    expect(result.current.ejecuciones[0].estado).toBe("abortado");
    expect(result.current.activa).toBe("T1");
    expect(result.current.ocupado).toBe(false);
  });

  // Mientras la ultima ejecucion no termina, el hook indica que hay un trabajo en curso.
  it("marca ocupado durante un trabajo", () => {
    const { result } = montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "a", n_qubits: 1 }));
    });
    expect(result.current.ocupado).toBe(true);
    act(() => ws.recibir(evento("resultado", "T1", 2, resultadoSeguro)));
    expect(result.current.ocupado).toBe(false);
  });

  // Los comandos se envian como JSON solo si el socket esta abierto.
  it("envia comandos solo con el socket abierto", () => {
    const { result } = montar();
    expect(result.current.iniciar({ accion: "iniciar", parametros: {} })).toBe(false);
    act(() => WebSocketFalso.ultima().abrir());
    expect(result.current.iniciar({ accion: "iniciar", parametros: { escenario: "total" } })).toBe(true);
    result.current.pedirEstado();
    expect(WebSocketFalso.ultima().enviados).toEqual([
      { accion: "iniciar", parametros: { escenario: "total" } },
      { accion: "estado" },
    ]);
  });

  // Tras perder la conexion se reintenta con espera creciente y se reciben eventos sin duplicar.
  it("reconecta y no duplica eventos", () => {
    const { result } = montar();
    const primero = WebSocketFalso.ultima();
    act(() => {
      primero.abrir();
      primero.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "a", n_qubits: 1 }));
      primero.recibir(evento("etapa", "T1", 2, { nombre: "preparacion" }));
    });
    act(() => primero.close());
    expect(result.current.conexion).toBe("desconectado");
    expect(WebSocketFalso.instancias).toHaveLength(1);

    act(() => vi.advanceTimersByTime(esperaDeReintento(0)));
    expect(WebSocketFalso.instancias).toHaveLength(2);
    const segundo = WebSocketFalso.ultima();
    act(() => {
      segundo.abrir();
      segundo.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "a", n_qubits: 1 }, true));
      segundo.recibir(evento("etapa", "T1", 2, { nombre: "preparacion" }, true));
      segundo.recibir(evento("etapa", "T1", 3, { nombre: "medicion" }, true));
      segundo.recibir(sincronizado({ estado: "ejecutando" }));
    });
    expect(result.current.conexion).toBe("conectado");
    expect(result.current.ejecuciones[0].etapas).toEqual(["preparacion", "medicion"]);
  });

  // La espera de reconexion se duplica y se limita a 15 segundos.
  it("calcula la espera de reintento", () => {
    expect([0, 1, 2, 3, 10].map(esperaDeReintento)).toEqual([1000, 2000, 4000, 8000, 15000]);
  });

  // Al desmontar el hook se cierra el socket y no se reintenta.
  it("cierra al desmontar sin reintentar", () => {
    const { unmount } = montar();
    act(() => WebSocketFalso.ultima().abrir());
    unmount();
    act(() => vi.advanceTimersByTime(60000));
    expect(WebSocketFalso.instancias).toHaveLength(1);
    expect(WebSocketFalso.ultima().readyState).toBe(3);
  });

  // Un mensaje que no es JSON se ignora sin romper el hook.
  it("ignora mensajes invalidos", () => {
    const { result } = montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.onmessage({ data: "no es json" });
    });
    expect(result.current.ejecuciones).toEqual([]);
  });
});
