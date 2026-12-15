// Prueba de integracion de la pantalla con un WebSocket falso.
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import PantallaPrincipal from "../src/screens/PantallaPrincipal.jsx";
import { WebSocketFalso, configuracionIdeal, evento, resultadoDiferencias, resultadoSeguro, sincronizado, trazaEjemplo } from "./utilidades.js";

const urls = { http: "http://prueba", ws: "ws://prueba/ws" };
const montar = () => render(<PantallaPrincipal urls={urls} WebSocketImpl={WebSocketFalso} />);

beforeEach(() => WebSocketFalso.reiniciar());

describe("PantallaPrincipal", () => {
  // Sin historial se muestra el estado vacio y el boton queda habilitado al sincronizar.
  it("muestra el estado vacio tras sincronizar", () => {
    montar();
    act(() => {
      WebSocketFalso.ultima().abrir();
      WebSocketFalso.ultima().recibir(sincronizado());
    });
    expect(screen.getByText("Sin ejecuciones")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ejecutar" })).toBeEnabled();
  });

  // Pulsar Ejecutar envia el comando del contrato y los eventos en vivo llenan la pantalla.
  it("ejecuta un trabajo y muestra canal seguro", async () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(sincronizado());
    });
    await userEvent.click(screen.getByRole("button", { name: "Ejecutar" }));
    expect(ws.enviados[0]).toEqual({ accion: "iniciar", parametros: { escenario: "sin_espia", longitud_mensaje: 4 } });

    act(() => {
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "sin_espia" }, mensaje: "Hola", n_qubits: 220 }));
      ws.recibir(evento("etapa", "T1", 2, { nombre: "preparacion" }));
    });
    expect(screen.getByRole("button", { name: /en curso/ })).toBeDisabled();
    expect(screen.queryByText("Canal seguro")).toBeNull();

    act(() => {
      ws.recibir(evento("tabla", "T1", 3, { tipo: "muestra", titulo: "Comparacion de la muestra", columnas: ["Concepto", "Valor"], filas: [["Diferencias", 0]] }));
      ws.recibir(evento("resultado", "T1", 4, resultadoSeguro));
    });
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    expect(screen.getByText("Comparacion de la muestra")).toBeInTheDocument();
  });

  // Una validacion fallida no envia nada y muestra el error del campo.
  it("no envia si el formulario es invalido", async () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(sincronizado());
    });
    const campo = screen.getByLabelText(/Longitud del mensaje/);
    await userEvent.clear(campo);
    await userEvent.type(campo, "999");
    await userEvent.click(screen.getByRole("button", { name: "Ejecutar" }));
    expect(ws.enviados).toHaveLength(0);
    expect(screen.getByText(/Entero entre 1 y 128/)).toBeInTheDocument();
  });

  // Un dispositivo nuevo recibe el historial, muestra la intrusion y permite cambiar entre ejecuciones.
  it("recupera el avance y muestra pestanas cuando hay varias ejecuciones", async () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "total" }, mensaje: "Hola", n_qubits: 220 }, true));
      ws.recibir(evento("resultado", "T1", 2, resultadoDiferencias, true));
      ws.recibir(sincronizado({ estado: "abortado" }));
    });
    expect(screen.getByText("Diferencias detectadas: protocolo abortado")).toBeInTheDocument();
    expect(screen.queryByRole("tab")).toBeNull();

    act(() => {
      ws.recibir(evento("trabajo_iniciado", "T2", 1, { parametros: { escenario: "sin_espia" }, mensaje: "Otro", n_qubits: 200 }));
      ws.recibir(evento("resultado", "T2", 2, resultadoSeguro));
    });
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("tab")[0]);
    expect(screen.getByText("Diferencias detectadas: protocolo abortado")).toBeInTheDocument();
  });

  // Un error efimero del servidor se muestra como aviso.
  it("muestra el aviso de trabajo en curso", () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir({ tipo: "error", trabajo_id: null, secuencia: 0, datos: { codigo: "trabajo_en_curso", detalle: "Ya hay un trabajo en ejecucion." }, historial: false });
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Espere a que termine");
  });

  // Pulsar una fila de la tabla de qubits selecciona ese qubit en el seguimiento, con el fallo en rojo.
  it("sigue un qubit al pulsar su fila", async () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "total" }, mensaje: "Hi", n_qubits: 6 }));
      ws.recibir(
        evento("tabla", "T1", 2, {
          tipo: "qubits",
          titulo: "Todos los qubits: 6 enviados",
          columnas: ["#", "Resultado"],
          filas: [[0, "ok"], [1, "-"], [2, "error"], [3, "ok"], [4, "ok"], [5, "error"]],
        }),
      );
      ws.recibir(evento("traza", "T1", 3, trazaEjemplo));
      ws.recibir(evento("resultado", "T1", 4, resultadoSeguro));
      ws.recibir(sincronizado());
    });
    expect(screen.getByRole("region", { name: "Seguimiento de un qubit" })).toHaveTextContent("Qubit #0: Este qubit llego bien");
    await userEvent.click(screen.getAllByRole("row")[6]); // fila del qubit 5 (error por ruido)
    expect(screen.getByRole("region", { name: "Seguimiento de un qubit" })).toHaveTextContent(/Qubit #5: Este qubit fallo.*causa: ruido/);
    expect(screen.getByText(/ERROR POR RUIDO, no por Eve/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Siguiente fallo" }));
    expect(screen.getByRole("region", { name: "Seguimiento de un qubit" })).toHaveTextContent("Qubit #2: Este qubit fallo");
  });

  // El backend activo se muestra con su aviso si es ideal, y la clave corta se explica en el resultado.
  it("muestra el backend activo y la clave reutilizada", () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(sincronizado({ estado: "inactivo", configuracion: configuracionIdeal }));
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "sin_espia" }, mensaje: "Hola", n_qubits: 4, configuracion: configuracionIdeal }));
      ws.recibir(evento("resultado", "T1", 2, { ...resultadoSeguro, estado_cifrado: "clave_reutilizada", longitud_clave: 2 }));
    });
    expect(screen.getByLabelText("Backend activo")).toHaveTextContent("aer sin ruido");
    expect(screen.getByRole("note")).toHaveTextContent("FakeManilaV2");
    expect(screen.getByText(/Clave corta: se repitio para cifrar/)).toBeInTheDocument();
    expect(screen.getByText("aer (sin ruido)")).toBeInTheDocument();
  });
});
