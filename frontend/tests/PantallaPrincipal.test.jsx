// Prueba de integracion de la pantalla con un WebSocket falso.
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import PantallaPrincipal from "../src/screens/PantallaPrincipal.jsx";
import { WebSocketFalso, evento, resultadoIntrusion, resultadoSeguro, sincronizado } from "./utilidades.js";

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
      ws.recibir(evento("tabla", "T1", 3, { tipo: "qber", titulo: "Estimacion de QBER", columnas: ["Concepto", "Valor"], filas: [["QBER", "0.00%"]] }));
      ws.recibir(evento("resultado", "T1", 4, resultadoSeguro));
    });
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    expect(screen.getByText("Estimacion de QBER")).toBeInTheDocument();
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
    await userEvent.type(campo, "99");
    await userEvent.click(screen.getByRole("button", { name: "Ejecutar" }));
    expect(ws.enviados).toHaveLength(0);
    expect(screen.getByText(/Entero entre 1 y 32/)).toBeInTheDocument();
  });

  // Un dispositivo nuevo recibe el historial, muestra la intrusion y permite cambiar entre ejecuciones.
  it("recupera el avance y muestra pestanas cuando hay varias ejecuciones", async () => {
    montar();
    const ws = WebSocketFalso.ultima();
    act(() => {
      ws.abrir();
      ws.recibir(evento("trabajo_iniciado", "T1", 1, { parametros: { escenario: "total" }, mensaje: "Hola", n_qubits: 220 }, true));
      ws.recibir(evento("resultado", "T1", 2, resultadoIntrusion, true));
      ws.recibir(sincronizado({ estado: "abortado" }));
    });
    expect(screen.getByText("Intrusion detectada")).toBeInTheDocument();
    expect(screen.queryByRole("tab")).toBeNull();

    act(() => {
      ws.recibir(evento("trabajo_iniciado", "T2", 1, { parametros: { escenario: "sin_espia" }, mensaje: "Otro", n_qubits: 200 }));
      ws.recibir(evento("resultado", "T2", 2, resultadoSeguro));
    });
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("tab")[0]);
    expect(screen.getByText("Intrusion detectada")).toBeInTheDocument();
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
});
