// Pruebas de contratos, validacion y llamadas HTTP de useApi.
import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import useApi, { construirComando, formularioInicial, resolverUrls, validarFormulario } from "../src/hooks/useApi.js";

describe("validarFormulario", () => {
  // El formulario inicial es valido.
  it("acepta los valores iniciales", () => {
    expect(validarFormulario(formularioInicial).valida).toBe(true);
  });

  // Longitudes fuera de rango o no enteras se rechazan.
  it("rechaza longitudes invalidas", () => {
    for (const longitud of [0, 129, 2.5, "abc"])
      expect(validarFormulario({ ...formularioInicial, longitud }).errores.longitud).toBeTruthy();
  });

  // El mensaje propio no puede estar vacio ni superar 128 bytes UTF-8.
  it("valida el mensaje propio en bytes", () => {
    const base = { ...formularioInicial, modo: "mensaje" };
    expect(validarFormulario({ ...base, mensaje: "  " }).errores.mensaje).toBeTruthy();
    expect(validarFormulario({ ...base, mensaje: "a".repeat(129) }).errores.mensaje).toBeTruthy();
    expect(validarFormulario({ ...base, mensaje: "\u00f1".repeat(65) }).errores.mensaje).toBeTruthy(); // 130 bytes
    expect(validarFormulario({ ...base, mensaje: "Hola" }).valida).toBe(true);
  });

  // La probabilidad y la semilla se validan solo cuando aplican.
  it("valida probabilidad parcial y semilla", () => {
    expect(validarFormulario({ ...formularioInicial, escenario: "parcial", probabilidadEve: 0 }).errores.probabilidadEve).toBeTruthy();
    expect(validarFormulario({ ...formularioInicial, escenario: "total", probabilidadEve: 0 }).valida).toBe(true);
    expect(validarFormulario({ ...formularioInicial, semilla: "x" }).errores.semilla).toBeTruthy();
  });
});

describe("construirComando", () => {
  // Mensaje aleatorio: envia longitud_mensaje y no envia mensaje.
  it("arma el comando con longitud", () => {
    expect(construirComando({ ...formularioInicial, longitud: "6" })).toEqual({
      accion: "iniciar",
      parametros: { escenario: "sin_espia", longitud_mensaje: 6 },
    });
  });

  // Mensaje propio con espia parcial y semilla: incluye todos los campos del contrato.
  it("arma el comando con mensaje, probabilidad y semilla", () => {
    const comando = construirComando({ ...formularioInicial, modo: "mensaje", mensaje: "Hola", escenario: "parcial", probabilidadEve: "0.3", semilla: "7" });
    expect(comando.parametros).toEqual({ escenario: "parcial", mensaje: "Hola", probabilidad_eve: 0.3, semilla: 7 });
  });
});

describe("resolverUrls", () => {
  // Las variables de entorno tienen prioridad y se normaliza la barra final.
  it("usa las variables de entorno", () => {
    const u = resolverUrls({ VITE_API_URL: "http://api:9000/", VITE_WS_URL: "ws://api:9000/ws" }, { hostname: "x", protocol: "http:" });
    expect(u).toEqual({ http: "http://api:9000", ws: "ws://api:9000/ws" });
  });

  // Sin variables se usa el host de la pagina, con wss bajo https.
  it("deriva las URLs del host de la pagina", () => {
    expect(resolverUrls({}, { hostname: "192.168.1.5", protocol: "http:" })).toEqual({ http: "http://192.168.1.5:8000", ws: "ws://192.168.1.5:8000/ws" });
    expect(resolverUrls({}, { hostname: "ejemplo.com", protocol: "https:" }).ws).toBe("wss://ejemplo.com:8000/ws");
  });
});

describe("useApi (HTTP)", () => {
  afterEach(() => vi.unstubAllGlobals());

  // salud y trabajo consultan las rutas correctas y devuelven el JSON.
  it("consulta /salud y /trabajo", async () => {
    const fetchFalso = vi.fn(async () => ({ ok: true, json: async () => ({ ok: true }) }));
    vi.stubGlobal("fetch", fetchFalso);
    const { result } = renderHook(() => useApi("http://h:8000"));
    await result.current.salud();
    await result.current.trabajo();
    expect(fetchFalso.mock.calls.map((c) => c[0])).toEqual(["http://h:8000/salud", "http://h:8000/trabajo"]);
  });

  // Una respuesta HTTP de error lanza una excepcion con la ruta.
  it("lanza error si la respuesta no es ok", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 500 })));
    const { result } = renderHook(() => useApi("http://h:8000"));
    await expect(result.current.salud()).rejects.toThrow("HTTP 500 en /salud");
  });
});
