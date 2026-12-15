// Utilidades compartidas por las pruebas: WebSocket falso y fabricas de eventos del backend.

/** WebSocket falso que permite simular apertura, mensajes y cierre desde la prueba. */
export class WebSocketFalso {
  static instancias = [];

  constructor(url) {
    this.url = url;
    this.readyState = 0;
    this.enviados = [];
    WebSocketFalso.instancias.push(this);
  }

  send(texto) {
    this.enviados.push(JSON.parse(texto));
  }

  close() {
    if (this.readyState === 3) return;
    this.readyState = 3;
    this.onclose?.();
  }

  // Metodos de la prueba (no existen en el WebSocket real).
  abrir() {
    this.readyState = 1;
    this.onopen?.();
  }

  recibir(evento) {
    this.onmessage?.({ data: JSON.stringify(evento) });
  }

  static ultima() {
    return WebSocketFalso.instancias[WebSocketFalso.instancias.length - 1];
  }

  static reiniciar() {
    WebSocketFalso.instancias = [];
  }
}

export const evento = (tipo, trabajoId, secuencia, datos = {}, historial = false) => ({
  tipo,
  trabajo_id: trabajoId,
  secuencia,
  datos,
  historial,
});

export const sincronizado = (datos = { estado: "inactivo" }) => ({
  tipo: "sincronizado",
  trabajo_id: null,
  secuencia: 0,
  datos,
  historial: false,
});

export const resultadoSeguro = {
  n_qubits: 4,
  tamizados: 3,
  bits_comparados: 1,
  diferencias_muestra: 0,
  abortado: false,
  motivo_aborto: null,
  longitud_clave: 2,
  errores_clave_final: 0,
  bits_conocidos_eve: 0,
  fallos_eve: 0,
  fallos_ruido: 0,
  mensaje_original: "Hola",
  mensaje_cifrado_bits: "0101",
  mensaje_descifrado: "Hola",
  estado_cifrado: "ok",
  bits_mensaje: 32,
};

export const resultadoDiferencias = {
  ...resultadoSeguro,
  diferencias_muestra: 1,
  abortado: true,
  motivo_aborto: "1 diferencia(s) en 1 bit(s) comparados: con una sola diferencia se aborta (puede ser Eve o ruido).",
  longitud_clave: 0,
  fallos_eve: 2,
  fallos_ruido: 1,
  mensaje_descifrado: null,
  estado_cifrado: "abortado",
};

export const resultadoMuestraVacia = {
  ...resultadoSeguro,
  tamizados: 1,
  bits_comparados: 0,
  abortado: true,
  motivo_aborto: "Muestra vacia: casi ningun qubit coincidio en base, asi que no hay bits para comparar y no se puede comprobar que no hubo espia.",
  longitud_clave: 0,
  mensaje_descifrado: null,
  estado_cifrado: "abortado",
};

// Traza de ejemplo con seis casos: normal, descartado, fallo por Eve, Eve sin rastro,
// Eve que altero pero Bob acerto, y fallo por ruido.
export const trazaEjemplo = {
  n_qubits: 6,
  con_eve: true,
  bits_mensaje: 2,
  abortado: false,
  estado_cifrado: "ok",
  diferencias_muestra: 1,
  bits_comparados: 1,
  fallos_eve: 1,
  fallos_ruido: 1,
  coincidentes: 5,
  backend: { modo: "fake", nombre: "FakeManilaV2", ruido: true, error_lectura: 0.037, error_puerta_1q: 0.0004 },
  qubits: [
    { i: 0, a: [1, "Z"], e: null, b: ["Z", 1], c: 1, d: "clave", x: 0, causa: null, k: 0, u: 1, j: 0 },
    { i: 1, a: [0, "X"], e: null, b: ["Y", 1], c: 0, d: "descartado", x: 0, causa: null, k: null, u: null, j: null },
    { i: 2, a: [0, "Z"], e: ["X", 1, 1], b: ["Z", 1], c: 1, d: "muestra", x: 1, causa: "eve", k: null, u: null, j: null },
    { i: 3, a: [1, "Y"], e: ["Y", 1, 0], b: ["Y", 1], c: 1, d: "clave", x: 0, causa: null, k: 1, u: 1, j: 1 },
    { i: 4, a: [0, "X"], e: ["Z", 0, 1], b: ["X", 0], c: 1, d: "clave", x: 0, causa: null, k: null, u: null, j: 2 },
    { i: 5, a: [0, "Z"], e: null, b: ["Z", 1], c: 1, d: "clave", x: 1, causa: "ruido", k: null, u: null, j: 3 },
  ],
};

export const backendRuidoso = { modo: "fake", nombre: "FakeManilaV2", ruido: true, error_lectura: 0.0373, error_puerta_1q: 0.0004 };
export const backendIdeal = { modo: "fake", nombre: "aer", ruido: false, error_lectura: 0, error_puerta_1q: 0 };
export const configuracionRuidosa = { max_filas_tabla: null, backend: backendRuidoso };
export const configuracionIdeal = { max_filas_tabla: null, backend: backendIdeal };
