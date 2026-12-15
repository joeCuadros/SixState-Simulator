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
import TarjetaResultado, { compararMensajes } from "../src/components/TarjetaResultado.jsx";
import { formularioInicial } from "../src/hooks/useApi.js";
import Glosario from "../src/components/Glosario.jsx";
import BackendActivo from "../src/components/BackendActivo.jsx";
import SeguimientoQubit from "../src/components/SeguimientoQubit.jsx";
import { backendIdeal, backendRuidoso, resultadoDiferencias, resultadoMuestraVacia, resultadoSeguro, trazaEjemplo } from "./utilidades.js";

describe("TarjetaResultado", () => {
  // Sin diferencias se muestra canal seguro, las diferencias de la muestra y el mensaje descifrado.
  it("muestra canal seguro", () => {
    render(<TarjetaResultado resultado={resultadoSeguro} />);
    expect(screen.getByText("Canal seguro")).toBeInTheDocument();
    expect(screen.getByText("0 de 1")).toBeInTheDocument();
    expect(screen.getAllByText("Hola")).toHaveLength(2);
    expect(screen.queryByText(/QBER/)).toBeNull();
  });

  // Con diferencias se aborta, se explica el motivo y se separan los fallos por Eve y por ruido.
  it("muestra diferencias detectadas y las causas", () => {
    render(<TarjetaResultado resultado={resultadoDiferencias} backend={backendRuidoso} />);
    expect(screen.getByText("Diferencias detectadas: protocolo abortado")).toBeInTheDocument();
    expect(screen.getByText("1 de 1")).toBeInTheDocument();
    const causas = screen.getByLabelText("Fallos por causa");
    expect(causas).toHaveTextContent("2fallos por Eve");
    expect(causas).toHaveTextContent("1fallos por ruido del backend");
    expect(screen.queryByText(/Descifrado por Bob/)).toBeNull();
  });

  // Un aborto con muestra vacia se explica como tal, no como intrusion.
  it("explica la muestra vacia", () => {
    render(<TarjetaResultado resultado={resultadoMuestraVacia} />);
    expect(screen.getByText("Protocolo abortado: muestra vacia")).toBeInTheDocument();
    expect(screen.getByText(/no se puede comprobar que no hubo espia/)).toBeInTheDocument();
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
    expect(screen.getByText("2 filas")).toBeInTheDocument();
  });

  // Una tabla grande se renderiza completa dentro del contenedor con scroll.
  it("renderiza todas las filas de una tabla grande", () => {
    const filas = Array.from({ length: 1756 }, (_, i) => [i, "Z", 0, 1, "ok"]);
    render(<TablaDatos titulo="Grande" columnas={["#", "Base", "A", "B", "Estado"]} filas={filas} />);
    expect(screen.getAllByRole("row")).toHaveLength(1757);
    expect(screen.getByText("1756 filas")).toBeInTheDocument();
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


describe("TarjetaResultado: veredicto y descifrado", () => {
  const sinDetectar = {
    ...resultadoSeguro,
    mensaje_original: "Hola",
    mensaje_descifrado: "Ho\uFFFDa",
    errores_clave_final: 2,
    fallos_eve: 2,
    estado_cifrado: "clave_reutilizada",
    longitud_clave: 2,
  };

  // Si la clave final difiere y Bob no recupera el mensaje, no se declara canal seguro.
  it("no declara canal seguro si Bob no recupera el mensaje", () => {
    render(<TarjetaResultado resultado={sinDetectar} />);
    expect(screen.queryByText("Canal seguro")).toBeNull();
    expect(screen.getByText("Sin diferencias en la muestra, pero la clave final difiere")).toBeInTheDocument();
    expect(screen.getByText(/Por que no se detecto/)).toBeInTheDocument();
    expect(screen.getByText(/no forman texto UTF-8 valido/)).toBeInTheDocument();
  });

  // Los caracteres corruptos se marcan en rojo con su clase.
  it("marca en rojo los caracteres corruptos", () => {
    render(<TarjetaResultado resultado={sinDetectar} />);
    expect(screen.getByText("\uFFFD")).toHaveClass("caracter--mal");
  });

  // La comparacion detecta iguales, distintos y faltantes.
  it("compara mensajes", () => {
    expect(compararMensajes("Hola", "Hola").iguales).toBe(true);
    expect(compararMensajes("Hola", "Hxla").erroneos).toBe(1);
    expect(compararMensajes("Hola", "Ho").erroneos).toBe(2);
  });
});

describe("TarjetaResultado: cifrado y ruido", () => {
  // Clave corta: se avisa que se repite y que no es segura, y Bob descifra.
  it("avisa de la clave reutilizada", () => {
    render(<TarjetaResultado resultado={{ ...resultadoSeguro, estado_cifrado: "clave_reutilizada", longitud_clave: 3, bits_mensaje: 32 }} />);
    expect(screen.getByText(/Clave corta: se repitio para cifrar/)).toBeInTheDocument();
    expect(screen.getByText(/La clave tiene 3 bits y el mensaje necesita 32/)).toBeInTheDocument();
    expect(screen.getByText("Descifrado por Bob:")).toBeInTheDocument();
  });

  // Sin ningun bit de clave se informa que no se cifro.
  it("informa de la clave insuficiente", () => {
    render(<TarjetaResultado resultado={{ ...resultadoSeguro, estado_cifrado: "clave_insuficiente", mensaje_descifrado: null }} />);
    expect(screen.getByText(/Clave insuficiente: el mensaje no se cifro/)).toBeInTheDocument();
  });

  // Con un backend ideal se aclara que no puede haber fallos por ruido; con ruido se informa lo esperado.
  it("explica el ruido esperado segun el backend", () => {
    const { rerender } = render(<TarjetaResultado resultado={{ ...resultadoSeguro, tamizados: 100 }} backend={backendIdeal} />);
    expect(screen.getByText(/simulador ideal: no puede haber fallos por ruido/)).toBeInTheDocument();
    rerender(<TarjetaResultado resultado={{ ...resultadoSeguro, tamizados: 100 }} backend={backendRuidoso} />);
    expect(screen.getByText(/se esperaban unos 3\.7 fallos por ruido/)).toBeInTheDocument();
  });
});

describe("SeguimientoQubit", () => {
  // Muestra los pasos del qubit elegido y pinta en rojo el fallo.
  it("muestra el fallo en rojo con su causa", () => {
    render(<SeguimientoQubit traza={trazaEjemplo} seleccionado={2} onSeleccionar={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent("Qubit #2: Este qubit fallo");
    expect(screen.getByRole("status")).toHaveTextContent("causa: Eve");
    const rojos = document.querySelectorAll('[data-estado="fallo"]');
    expect(rojos.length).toBe(3);
    expect(screen.getByText(/Eve midio en la base X en vez de la base Z/)).toBeInTheDocument();
  });

  // Siguiente fallo salta al proximo qubit con fallo; Anterior/Siguiente navegan de uno en uno.
  it("navega entre qubits y fallos", async () => {
    const onSeleccionar = vi.fn();
    render(<SeguimientoQubit traza={trazaEjemplo} seleccionado={2} onSeleccionar={onSeleccionar} />);
    await userEvent.click(screen.getByRole("button", { name: "Siguiente fallo" }));
    expect(onSeleccionar).toHaveBeenLastCalledWith(5);
    await userEvent.click(screen.getByRole("button", { name: "Qubit siguiente" }));
    expect(onSeleccionar).toHaveBeenLastCalledWith(3);
    await userEvent.click(screen.getByRole("button", { name: "#5 ruido" }));
    expect(onSeleccionar).toHaveBeenLastCalledWith(5);
    expect(screen.getByText(/2 qubits con fallo.*1 por Eve y 1 por ruido del backend/)).toBeInTheDocument();
  });

  // Sin fallos el boton de fallos queda deshabilitado.
  it("deshabilita el salto a fallos si no hay ninguno", () => {
    const sinFallos = { ...trazaEjemplo, qubits: trazaEjemplo.qubits.map((q) => ({ ...q, x: 0, causa: null })) };
    render(<SeguimientoQubit traza={sinFallos} seleccionado={0} onSeleccionar={() => {}} />);
    expect(screen.getByRole("button", { name: "Siguiente fallo" })).toBeDisabled();
  });
});

describe("TablaDatos con seleccion", () => {
  // Las filas con error se pintan en rojo y pulsar una fila notifica su numero de qubit.
  it("resalta errores y permite elegir fila", async () => {
    const onFila = vi.fn();
    render(<TablaDatos titulo="T" columnas={["#", "Resultado"]} filas={[[0, "ok"], [7, "error (Eve)"], [9, "error (ruido)"]]} onFila={onFila} filaSeleccionada={7} />);
    expect(screen.getByText("error (ruido)")).toHaveClass("celda--ruido");
    expect(screen.getByText("error (Eve)")).toHaveClass("celda--error");
    const filaError = screen.getByText("error (Eve)").closest("tr");
    expect(filaError).toHaveClass("fila--error");
    expect(filaError).toHaveClass("fila--seleccionada");
    await userEvent.click(filaError);
    expect(onFila).toHaveBeenCalledWith(7);
  });
});

describe("Glosario y BackendActivo", () => {
  // El glosario explica base, tamizado, ruido y aborto, sin hablar de QBER.
  it("lista los conceptos", () => {
    render(<Glosario />);
    for (const t of ["Base (Z, X, Y)", "Tamizado (sifting)", "Ruido del backend", "Muestra y diferencias", "Aborto"]) expect(screen.getByText(t)).toBeInTheDocument();
    expect(screen.queryByText(/QBER/)).toBeNull();
  });

  // Un backend con ruido muestra su error de lectura; el ideal avisa como activar el ruido.
  it("muestra el backend activo y avisa si es ideal", () => {
    const { rerender } = render(<BackendActivo backend={backendRuidoso} />);
    expect(screen.getByLabelText("Backend activo")).toHaveTextContent("FakeManilaV2 con ruido");
    expect(screen.getByLabelText("Backend activo")).toHaveTextContent("error de lectura medio 3.7 %");
    expect(screen.queryByRole("note")).toBeNull();
    rerender(<BackendActivo backend={backendIdeal} />);
    expect(screen.getByLabelText("Backend activo")).toHaveTextContent("aer sin ruido");
    expect(screen.getByRole("note")).toHaveTextContent("SIXSTATE_BACKEND=FakeManilaV2");
    rerender(<BackendActivo backend={null} />);
    expect(screen.queryByLabelText("Backend activo")).toBeNull();
  });
});
