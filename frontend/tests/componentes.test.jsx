// Pruebas de los componentes reutilizables.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import Aviso from "../src/components/Aviso.jsx";
import EstadoConexion from "../src/components/EstadoConexion.jsx";
import Formulario from "../src/components/Formulario.jsx";
import LineaEtapas from "../src/components/LineaEtapas.jsx";
import Pestanas from "../src/components/Pestanas.jsx";
import TablaDatos from "../src/components/TablaDatos.jsx";
import TarjetaResultado from "../src/components/TarjetaResultado.jsx";
import { formularioInicial } from "../src/hooks/useApi.js";
import { resultadoIntrusion, resultadoSeguro } from "./utilidades.js";

describe("TarjetaResultado", () => {
  // Sin abortar se muestra canal seguro, QBER y el mensaje descifrado.
  it("muestra canal seguro", () => {
    render(<TarjetaResultado resultado={resultadoSeguro} />);
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    expect(screen.getByText("0.00 %")).toBeInTheDocument();
    expect(screen.getAllByText("Hola")).toHaveLength(2);
  });

  // Al abortar se muestra intrusion detectada con el motivo y sin mensaje descifrado.
  it("muestra intrusion detectada", () => {
    render(<TarjetaResultado resultado={resultadoIntrusion} />);
    expect(screen.getByText("Intrusion detectada")).toBeInTheDocument();
    expect(screen.getByText(/supera el umbral/)).toBeInTheDocument();
    expect(screen.queryByText(/Descifrado por Bob/)).toBeNull();
  });

  // Un fallo del trabajo se muestra como alerta con el error.
  it("muestra fallos", () => {
    render(<TarjetaResultado fallo={{ error: "RuntimeError: boom" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("RuntimeError: boom");
  });
});

describe("Formulario", () => {
  const preparar = (extra = {}) => {
    const onCambio = vi.fn();
    const onEnviar = vi.fn();
    render(<Formulario valores={{ ...formularioInicial, ...extra }} onCambio={onCambio} onEnviar={onEnviar} />);
    return { onCambio, onEnviar };
  };

  // Elegir un escenario notifica el cambio con el nuevo valor.
  it("cambia de escenario", async () => {
    const { onCambio } = preparar();
    await userEvent.click(screen.getByLabelText(/Espia total/));
    expect(onCambio).toHaveBeenCalledWith(expect.objectContaining({ escenario: "total" }));
  });

  // El control de probabilidad solo aparece con el escenario parcial.
  it("muestra la probabilidad solo en espia parcial", () => {
    preparar({ escenario: "parcial" });
    expect(screen.getByText(/Probabilidad de intercepcion/)).toBeInTheDocument();
  });

  // Enviar el formulario llama a onEnviar; el boton se deshabilita si hay trabajo en curso.
  it("envia y se deshabilita cuando esta ocupado", async () => {
    const { onEnviar } = preparar();
    await userEvent.click(screen.getByRole("button", { name: "Ejecutar" }));
    expect(onEnviar).toHaveBeenCalledTimes(1);
  });

  it("deshabilita el boton si hay un trabajo en curso", () => {
    render(<Formulario valores={formularioInicial} ocupado onCambio={() => {}} onEnviar={() => {}} />);
    expect(screen.getByRole("button", { name: /en curso/ })).toBeDisabled();
  });

  // Los errores de validacion se muestran junto al campo.
  it("muestra errores de campo", () => {
    render(<Formulario valores={formularioInicial} errores={{ longitud: "Entero entre 1 y 32." }} onCambio={() => {}} onEnviar={() => {}} />);
    expect(screen.getByText("Entero entre 1 y 32.")).toBeInTheDocument();
  });
});

describe("Pestanas", () => {
  // Cada ejecucion tiene su pestana, la activa esta seleccionada y al pulsar se notifica el id.
  it("lista ejecuciones y permite seleccionar", async () => {
    const onSeleccionar = vi.fn();
    render(<Pestanas items={[{ id: "A", estado: "completado" }, { id: "B", estado: "abortado" }]} activa="B" onSeleccionar={onSeleccionar} />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(2);
    expect(tabs[1]).toHaveAttribute("aria-selected", "true");
    await userEvent.click(tabs[0]);
    expect(onSeleccionar).toHaveBeenCalledWith("A");
  });
});

describe("LineaEtapas", () => {
  // La etapa de Eve solo existe cuando hay espia, y la ultima etapa vista esta en curso.
  it("muestra la etapa de Eve segun el escenario", () => {
    const { rerender } = render(<LineaEtapas etapas={["preparacion"]} conEve={false} terminado={false} fallido={false} />);
    expect(screen.queryByText("Eve intercepta")).toBeNull();
    rerender(<LineaEtapas etapas={["preparacion", "interceptacion"]} conEve terminado={false} fallido={false} />);
    expect(screen.getByText("Eve intercepta").closest("li")).toHaveClass("etapa--actual");
    expect(screen.getByText("Alice prepara los qubits").closest("li")).toHaveClass("etapa--lista");
  });
});

describe("TablaDatos, EstadoConexion y Aviso", () => {
  // La tabla pinta cabeceras y filas.
  it("renderiza la tabla", () => {
    render(<TablaDatos titulo="Tamizado" columnas={["#", "Base"]} filas={[[0, "Z"], [2, "X"]]} />);
    expect(screen.getByRole("columnheader", { name: "Base" })).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(3);
  });

  // El indicador distingue sincronizando y reconectando.
  it("describe el estado de conexion", () => {
    const { rerender } = render(<EstadoConexion conexion="conectado" sincronizado={false} />);
    expect(screen.getByRole("status")).toHaveTextContent("Sincronizando");
    rerender(<EstadoConexion conexion="desconectado" intentos={2} />);
    expect(screen.getByRole("status")).toHaveTextContent("Reconectando (intento 2)");
  });

  // El aviso traduce el codigo de error y permite cerrarlo.
  it("muestra y cierra el aviso", async () => {
    const onCerrar = vi.fn();
    render(<Aviso error={{ codigo: "trabajo_en_curso", detalle: "Ya hay un trabajo en ejecucion." }} onCerrar={onCerrar} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Espere a que termine");
    await userEvent.click(screen.getByRole("button", { name: /Cerrar/ }));
    expect(onCerrar).toHaveBeenCalled();
  });
});
