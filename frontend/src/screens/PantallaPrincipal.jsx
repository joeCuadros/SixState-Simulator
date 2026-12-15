// Pantalla principal: solo arma el contenido a partir de los hooks y los componentes.
import { useMemo, useState } from "react";

import Aviso from "../components/Aviso.jsx";
import BackendActivo from "../components/BackendActivo.jsx";
import EstadoConexion from "../components/EstadoConexion.jsx";
import Glosario from "../components/Glosario.jsx";
import Formulario from "../components/Formulario.jsx";
import LineaEtapas from "../components/LineaEtapas.jsx";
import Pestanas from "../components/Pestanas.jsx";
import ResumenTrabajo from "../components/ResumenTrabajo.jsx";
import SeguimientoQubit from "../components/SeguimientoQubit.jsx";
import TablaDatos from "../components/TablaDatos.jsx";
import TarjetaResultado from "../components/TarjetaResultado.jsx";
import useApi, { formularioInicial, resolverUrls } from "../hooks/useApi.js";
import useWebsocket from "../hooks/useWebsocket.js";
import "../styles/pantalla.css";

export default function PantallaPrincipal({ urls, WebSocketImpl }) {
  const direcciones = useMemo(() => urls ?? resolverUrls(import.meta.env), [urls]);
  const api = useApi(direcciones.http);
  const socket = useWebsocket(direcciones.ws, { WebSocketImpl });

  const [formulario, setFormulario] = useState(formularioInicial);
  const [errores, setErrores] = useState({});
  // Qubit seleccionado para el seguimiento, por ejecucion.
  const [seleccion, setSeleccion] = useState({});

  const enviar = () => {
    const { valida, errores: nuevos } = api.validarFormulario(formulario);
    setErrores(nuevos);
    if (valida) socket.iniciar(api.construirComando(formulario));
  };

  const activa = socket.ejecuciones.find((e) => e.id === socket.activa);
  const terminada = activa && activa.estado !== "ejecutando";
  const qubitSel = activa ? (seleccion[activa.id] ?? 0) : 0;
  const elegirQubit = (i) => setSeleccion((previo) => ({ ...previo, [activa.id]: i }));

  return (
    <main className="pantalla">
      <header className="pantalla__cabecera">
        <h1 className="pantalla__titulo">Six-State QKD</h1>
        <EstadoConexion conexion={socket.conexion} intentos={socket.intentos} sincronizado={socket.sincronizado} />
      </header>

      <div className="pantalla__cuadricula">
        <aside className="pantalla__lateral">
          <Formulario
            valores={formulario}
            errores={errores}
            ocupado={socket.ocupado}
            desconectado={socket.conexion !== "conectado"}
            onCambio={setFormulario}
            onEnviar={enviar}
          />
          <BackendActivo backend={socket.servidor?.configuracion?.backend ?? activa?.traza?.backend} />
          <Glosario />
        </aside>

        <section className="pantalla__contenido">
          <Aviso error={socket.error} onCerrar={socket.limpiarError} />

          {socket.ejecuciones.length > 1 && (
            <Pestanas items={socket.ejecuciones} activa={socket.activa} onSeleccionar={socket.seleccionar} />
          )}

          {!activa ? (
            <div className="tarjeta pantalla__vacio">
              <h2>Sin ejecuciones</h2>
              <p className="texto-suave">
                Configure un escenario y pulse Ejecutar. Si hay un trabajo reciente en el servidor, aparecera aqui
                automaticamente al conectarse.
              </p>
            </div>
          ) : (
            <>
              <ResumenTrabajo ejecucion={activa} />
              <section className="tarjeta">
                <LineaEtapas
                  etapas={activa.etapas}
                  conEve={activa.parametros?.escenario !== "sin_espia"}
                  terminado={Boolean(activa.resultado)}
                  fallido={Boolean(activa.fallo)}
                />
              </section>
              {terminada && (
                <TarjetaResultado resultado={activa.resultado} fallo={activa.fallo} backend={activa.traza?.backend ?? activa.configuracion?.backend} />
              )}
              {activa.traza && <SeguimientoQubit traza={activa.traza} seleccionado={qubitSel} onSeleccionar={elegirQubit} />}
              {activa.tablas.map((t, i) => (
                <TablaDatos
                  key={`${t.tipo}-${i}`}
                  titulo={t.titulo}
                  columnas={t.columnas}
                  filas={t.filas}
                  onFila={t.tipo === "qubits" && activa.traza ? elegirQubit : undefined}
                  filaSeleccionada={t.tipo === "qubits" ? qubitSel : undefined}
                />
              ))}
            </>
          )}
        </section>
      </div>
    </main>
  );
}
