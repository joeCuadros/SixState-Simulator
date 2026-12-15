// Pruebas del reductor de eventos: construccion de ejecuciones y deduplicacion.
import { describe, expect, it } from "vitest";

import { estadoDeEjecucion, estadoInicial, reducer } from "../src/hooks/eventosReducer.js";
import { configuracionRuidosa, evento, resultadoDiferencias, resultadoSeguro, sincronizado, trazaEjemplo } from "./utilidades.js";

const aplicar = (estado, ev) => reducer(estado, { tipo: "evento", evento: ev });

describe("reducer", () => {
  // Una secuencia completa de eventos arma una ejecucion con etapas, tablas y resultado.
  it("construye una ejecucion a partir de sus eventos", () => {
    let s = estadoInicial;
    s = aplicar(s, evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "sin_espia" }, mensaje: "Hola", n_qubits: 220 }));
    s = aplicar(s, evento("etapa", "T1", 2, { nombre: "preparacion" }));
    s = aplicar(s, evento("tabla", "T1", 3, { tipo: "qubits", titulo: "t", columnas: ["a"], filas: [[1]] }));
    s = aplicar(s, evento("resultado", "T1", 4, resultadoSeguro));
    const run = s.runs.T1;
    expect(run.mensaje).toBe("Hola");
    expect(run.etapas).toEqual(["preparacion"]);
    expect(run.tablas).toHaveLength(1);
    expect(estadoDeEjecucion(run)).toBe("completado");
    expect(s.activa).toBe("T1");
  });

  // Un evento repetido (reenvio del historial al reconectar) no se aplica dos veces.
  it("descarta eventos ya vistos", () => {
    let s = aplicar(estadoInicial, evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "x", n_qubits: 1 }));
    s = aplicar(s, evento("etapa", "T1", 2, { nombre: "preparacion" }));
    const repetido = aplicar(s, evento("etapa", "T1", 2, { nombre: "preparacion" }, true));
    expect(repetido).toBe(s);
  });

  // Tras una desconexion, el reenvio completo solo agrega los eventos faltantes.
  it("completa una ejecucion parcial al recibir el historial", () => {
    let s = aplicar(estadoInicial, evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "x", n_qubits: 1 }));
    s = aplicar(s, evento("etapa", "T1", 2, { nombre: "preparacion" }));
    for (const ev of [
      evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "x", n_qubits: 1 }, true),
      evento("etapa", "T1", 2, { nombre: "preparacion" }, true),
      evento("etapa", "T1", 3, { nombre: "medicion" }, true),
    ])
      s = aplicar(s, ev);
    expect(s.runs.T1.etapas).toEqual(["preparacion", "medicion"]);
    expect(s.orden).toEqual(["T1"]);
  });

  // Dos trabajos distintos reinician la secuencia y se guardan por separado.
  it("separa ejecuciones por identificador", () => {
    let s = aplicar(estadoInicial, evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "a", n_qubits: 1 }));
    s = aplicar(s, evento("resultado", "T1", 2, resultadoSeguro));
    s = aplicar(s, evento("trabajo_iniciado", "T2", 1, { parametros: {}, mensaje: "b", n_qubits: 1 }));
    s = aplicar(s, evento("resultado", "T2", 2, resultadoDiferencias));
    expect(s.orden).toEqual(["T1", "T2"]);
    expect(s.activa).toBe("T2");
    expect(estadoDeEjecucion(s.runs.T2)).toBe("abortado");
  });

  // Un trabajo fallido se refleja como estado fallido.
  it("marca ejecuciones fallidas", () => {
    let s = aplicar(estadoInicial, evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "a", n_qubits: 1 }));
    s = aplicar(s, evento("trabajo_fallido", "T1", 2, { error: "boom" }));
    expect(estadoDeEjecucion(s.runs.T1)).toBe("fallido");
  });

  // Los eventos efimeros actualizan sincronizacion, estado del servidor y errores.
  it("procesa sincronizado, estado y error", () => {
    let s = aplicar(estadoInicial, sincronizado({ estado: "completado" }));
    expect(s.sincronizado).toBe(true);
    expect(s.servidor.estado).toBe("completado");
    s = aplicar(s, { tipo: "error", trabajo_id: null, secuencia: 0, datos: { codigo: "trabajo_en_curso", detalle: "x" } });
    expect(s.error.codigo).toBe("trabajo_en_curso");
    s = reducer(s, { tipo: "limpiar_error" });
    expect(s.error).toBeNull();
  });

  // Al desconectarse se pierde el estado de sincronizacion hasta recibir el historial otra vez.
  it("pierde la sincronizacion al desconectarse", () => {
    let s = aplicar(estadoInicial, sincronizado());
    s = reducer(s, { tipo: "conexion", estado: "desconectado", intentos: 1 });
    expect(s.sincronizado).toBe(false);
    expect(s.conexion).toBe("desconectado");
  });

  // Seleccionar una ejecucion inexistente no cambia el estado.
  it("ignora seleccion de ejecuciones desconocidas", () => {
    expect(reducer(estadoInicial, { tipo: "seleccionar", id: "nada" })).toBe(estadoInicial);
  });

  // La traza y la configuracion del trabajo se guardan en la ejecucion.
  it("guarda la traza y la configuracion", () => {
    let s = aplicar(estadoInicial, evento("trabajo_iniciado", "T1", 1, { parametros: {}, mensaje: "x", n_qubits: 6, configuracion: configuracionRuidosa }));
    s = aplicar(s, evento("traza", "T1", 2, trazaEjemplo));
    expect(s.runs.T1.traza.qubits).toHaveLength(6);
    expect(s.runs.T1.configuracion.backend.nombre).toBe("FakeManilaV2");
  });
});
