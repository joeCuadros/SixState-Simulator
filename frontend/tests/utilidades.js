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
  n_qubits: 220,
  tamizados: 70,
  muestra: 21,
  qber: 0,
  abortado: false,
  motivo_aborto: null,
  longitud_clave: 49,
  errores_clave_final: 0,
  bits_conocidos_eve: 0,
  mensaje_original: "Hola",
  mensaje_cifrado_bits: "0101",
  mensaje_descifrado: "Hola",
};

export const resultadoIntrusion = {
  ...resultadoSeguro,
  qber: 0.33,
  abortado: true,
  motivo_aborto: "QBER 33.0% supera el umbral 12.6%.",
  longitud_clave: 0,
  mensaje_descifrado: null,
  bits_conocidos_eve: 0,
};
