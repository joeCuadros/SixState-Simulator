// Punto de entrada de React: monta la pantalla principal y carga los estilos globales.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import PantallaPrincipal from "./screens/PantallaPrincipal.jsx";
import "./styles/global.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <PantallaPrincipal />
  </StrictMode>,
);
