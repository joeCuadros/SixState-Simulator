// Pruebas de la logica pura del seguimiento didactico.
import { describe, expect, it } from "vitest";

import { construirPasos, describirBackend, fallosVecino, indicesConFallo, resumenDeQubit } from "../src/hooks/seguimiento.js";
import { backendIdeal, backendRuidoso, trazaEjemplo } from "./utilidades.js";

const q = (i) => trazaEjemplo.qubits[i];
const estados = (i) => Object.fromEntries(construirPasos(q(i), trazaEjemplo).map((p) => [p.id, p.estado]));

describe("seguimiento", () => {
  // Los fallos son los qubits con bases iguales y bits distintos.
  it("detecta los qubits con fallo y navega entre ellos", () => {
    expect(indicesConFallo(trazaEjemplo)).toEqual([2, 5]);
    expect(fallosVecino(trazaEjemplo, 2, 1)).toBe(5);
    expect(fallosVecino(trazaEjemplo, 5, 1)).toBe(2); // da la vuelta
    expect(fallosVecino(trazaEjemplo, 5, -1)).toBe(2);
    expect(fallosVecino({ qubits: [] }, 0)).toBeNull();
  });

  // Un fallo por Eve marca en rojo a Eve, a Bob y a la muestra, y explica la causa.
  it("marca en rojo donde fallo y explica que Eve midio en otra base", () => {
    const pasos = construirPasos(q(2), trazaEjemplo);
    expect(estados(2)).toMatchObject({ eve: "fallo", bob: "fallo", tamizado: "ok", muestra: "fallo", clave: "omitido" });
    const bob = pasos.find((p) => p.id === "bob").texto;
    expect(bob).toMatch(/FALLO/);
    expect(bob).toMatch(/ERROR POR EVE/);
    expect(bob).toMatch(/Eve midio en la base X en vez de la base Z/);
  });

  // Un fallo por ruido no culpa a Eve.
  it("explica el ruido como causa", () => {
    const bob = construirPasos(q(5), trazaEjemplo).find((p) => p.id === "bob");
    expect(bob.estado).toBe("fallo");
    expect(bob.texto).toMatch(/ERROR POR RUIDO, no por Eve/);
    expect(bob.texto).toMatch(/FakeManilaV2.*3\.7 %/);
    expect(estados(5).clave).toBe("fallo");
  });

  // Un qubit con bases distintas se descarta y el resto de pasos no aplica.
  it("descarta los qubits con bases distintas", () => {
    expect(estados(1)).toMatchObject({ bob: "ok", tamizado: "omitido", muestra: "omitido", clave: "omitido" });
    expect(resumenDeQubit(q(1))).toBe("descartado");
  });

  // Eve que midio en otra base pero no causo error es un aviso, y la misma base es un aviso silencioso.
  it("avisa cuando Eve altero o espio sin causar error", () => {
    expect(estados(4)).toMatchObject({ eve: "aviso", bob: "aviso" });
    expect(estados(3)).toMatchObject({ eve: "aviso", bob: "ok" });
    expect(resumenDeQubit(q(4))).toBe("aviso");
  });

  // Un qubit de la clave indica su posicion y el bit del mensaje que cifra.
  it("indica la posicion en la clave y el bit cifrado", () => {
    const clave = construirPasos(q(0), trazaEjemplo).find((p) => p.id === "clave");
    expect(clave.texto).toMatch(/bit 1 de la clave/);
    expect(clave.texto).toMatch(/bit 1 del mensaje/);
    expect(resumenDeQubit(q(0))).toBe("ok");
  });

  // Sin espia el paso de Eve se reemplaza por el canal sin interferencia.
  it("describe el canal sin espia", () => {
    const pasos = construirPasos({ ...q(0), e: null }, { ...trazaEjemplo, con_eve: false });
    expect(pasos[1]).toMatchObject({ id: "eve", titulo: "Canal", estado: "ok" });
  });

  // Con clave insuficiente se explica por que el bit de clave no cifra nada.
  it("explica la clave insuficiente", () => {
    const traza = { ...trazaEjemplo, estado_cifrado: "clave_insuficiente" };
    const clave = construirPasos({ ...q(0), k: null }, traza).find((p) => p.id === "clave");
    expect(clave.texto).toMatch(/no hay clave suficiente/);
  });

  // Tras abortar no hay clave para los qubits con base coincidente.
  it("indica que no hay clave si se aborto", () => {
    const clave = construirPasos({ ...q(0), d: "sin_clave" }, { ...trazaEjemplo, abortado: true }).find((p) => p.id === "clave");
    expect(clave.estado).toBe("aviso");
  });

  // Con clave reutilizada se explica que un bit de clave cifra varios bits del mensaje.
  it("explica la reutilizacion de clave", () => {
    const clave = construirPasos({ ...q(0), u: 3, k: 0 }, { ...trazaEjemplo, estado_cifrado: "clave_reutilizada" }).find((p) => p.id === "clave");
    expect(clave.texto).toMatch(/Cifra \(XOR\) 3 bits del mensaje/);
    expect(clave.texto).toMatch(/no es seguro/);
  });

  // El backend se describe con y sin ruido, y se calcula cuantos fallos de ruido se esperan.
  it("describe el backend activo", () => {
    expect(describirBackend(null)).toBeNull();
    const r = describirBackend(backendRuidoso, 100);
    expect(r.ruido).toBe(true);
    expect(r.texto).toMatch(/error de lectura medio 3\.7 %/);
    expect(r.esperados).toBeCloseTo(3.73, 1);
    const i = describirBackend(backendIdeal, 100);
    expect(i.ruido).toBe(false);
    expect(i.texto).toMatch(/SIN ruido/);
  });
});
