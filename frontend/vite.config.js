// Configuracion de Vite y de Vitest (las pruebas usan jsdom y un archivo de preparacion).
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    // Escucha en la red local para abrir el panel desde otro dispositivo.
    host: true,
    port: 5173,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.js"],
    include: ["tests/**/*.test.{js,jsx}"],
  },
});
