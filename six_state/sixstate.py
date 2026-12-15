"""
Orquestador del protocolo Six-State QKD.

Flujo completo de una sesion:
    1. Alice prepara n qubits (bits y bases aleatorios).
    2. Canal cuantico: ruido opcional y espia opcional (Eve).
    3. Bob mide cada qubit en una base aleatoria.
    4. Tamizado (sifting): por el canal clasico se comparan las bases y se
       conservan las posiciones donde coinciden (esperado: 1/3 del total).
    5. Muestra: se sacrifica una fraccion (por defecto la mitad, redondeando hacia
       abajo) de los bits tamizados y se comparan publicamente.
    6. Decision: si en la muestra hay UNA sola diferencia se aborta. Si la muestra
       queda vacia tambien se aborta, porque no hay nada con que comprobar que no
       hubo espia (ocurre con pocos qubits: pocos coinciden en base).
    7. Si no se aborta, los bits tamizados que no se revelaron son la clave, que
       cifra y descifra el mensaje (XOR).

Cifrado con claves cortas (comportamiento del sistema original): si la clave es
mas corta que el mensaje se reutiliza de forma ciclica; el resultado queda como
"clave_reutilizada" (funciona pero NO es seguro). Si no hay ni un bit de clave
queda como "clave_insuficiente" y el mensaje no se cifra.

Fallos: cuando Alice y Bob usan la misma base y sus bits difieren, la simulacion
sabe la causa real: "eve" (Eve midio en una base distinta a la de Alice) o "ruido"
(del backend simulado o del canal). El protocolo real no la conoce; se calcula
solo para explicar y para contar fallos por causa.

Salida para interfaces: todos los metodos print_* pasan por _print_table, que
emite el texto mediante la funcion 'salida' y guarda un evento estructurado en
self.eventos. Un backend WebSocket puede usar ambos: pasar su propia funcion de
salida o leer self.eventos (diccionarios serializables a JSON).
"""

import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .alice import Alice
from .bob import Bob
from .config import OperacionesCuanticas
from .eve import Eve
from .utils import texto_a_bits


@dataclass
class ResultadoSixState:
    """Resultado de una sesion completa del protocolo."""

    n_qubits: int
    indices_tamizados: List[int]
    indices_muestra: List[int]
    diferencias_muestra: int          # bits de la muestra en que Alice y Bob difieren
    abortado: bool
    motivo_aborto: Optional[str]
    clave_alice: List[int] = field(default_factory=list)
    clave_bob: List[int] = field(default_factory=list)
    errores_clave_final: int = 0
    bits_conocidos_eve: int = 0
    mensaje_original: Optional[str] = None
    mensaje_cifrado: Optional[List[int]] = None
    mensaje_descifrado: Optional[str] = None
    indices_clave: List[int] = field(default_factory=list)  # posiciones (qubit) de la clave
    bits_mensaje: int = 0             # bits que necesita el mensaje para cifrarse
    # "ok", "clave_reutilizada", "clave_insuficiente", "sin_mensaje" o "abortado".
    estado_cifrado: str = "sin_mensaje"
    # Conteo de fallos (bases iguales y bits distintos) en TODOS los qubits tamizados.
    fallos_eve: int = 0
    fallos_ruido: int = 0

    @property
    def bits_comparados(self) -> int:
        return len(self.indices_muestra)


class SixState:
    """Ejecuta una sesion Six-State coordinando Alice, Bob y (opcional) Eve."""

    def __init__(self, n_qubits: int = 200, con_eve: bool = False,
                 probabilidad_eve: float = 1.0, ruido: float = 0.0,
                 fraccion_muestra: float = 0.5,
                 semilla: Optional[int] = None,
                 salida: Callable[[str], None] = print,
                 al_evento: Optional[Callable[[Dict[str, Any]], None]] = None,
                 max_filas_tabla: Optional[int] = None):
        if n_qubits <= 0:
            raise ValueError("n_qubits debe ser positivo.")
        if not 0.0 < fraccion_muestra < 1.0:
            raise ValueError("fraccion_muestra debe estar entre 0 y 1 (exclusivo).")
        self.n_qubits = n_qubits
        self.ruido = ruido
        self.fraccion_muestra = fraccion_muestra
        self._salida = salida
        # Callback opcional que recibe, en el momento en que ocurren, las tablas
        # (mismos diccionarios de self.eventos), los avisos de etapa
        # ({"tipo": "etapa", "nombre": ...}) y la traza por qubit ({"tipo": "traza", ...}).
        self._al_evento = al_evento
        # Tope de filas de la tabla de qubits. None = sin limite (se envia completa);
        # la consola de main.py usa un tope para legibilidad.
        self.max_filas_tabla = max_filas_tabla
        self.eventos: List[Dict[str, Any]] = []

        # Una sola semilla controla todo: Qiskit, el ruido y los participantes.
        if semilla is not None:
            OperacionesCuanticas.configurar(semilla=semilla)
        self._rng = random.Random(semilla)
        self.alice = Alice(self._rng)
        self.bob = Bob(self._rng)
        self.eve: Optional[Eve] = Eve(self._rng, probabilidad_eve) if con_eve else None

    # ------------------------------------------------------------------
    # Ejecucion
    # ------------------------------------------------------------------
    def ejecutar(self, mensaje: Optional[str] = None,
                 mostrar: bool = True) -> ResultadoSixState:
        """
        Corre el protocolo completo. Si 'mensaje' se entrega y hay clave se cifra con
        Alice y se descifra con Bob. 'mostrar' controla los print_*.
        """
        self.eventos = []
        self._etapa("preparacion")
        qubits = self.alice.preparar_qubits(self.n_qubits)
        qubits = OperacionesCuanticas.aplicar_ruido(qubits, self.ruido)
        if self.eve is not None:
            self._etapa("interceptacion")
            qubits = self.eve.interceptar(qubits)
        self._etapa("medicion")
        self.bob.medir_qubits(qubits)

        self._etapa("tamizado_y_muestra")
        tamizados = self._tamizar()
        muestra, diferencias = self._comparar_muestra(tamizados)
        resultado = ResultadoSixState(
            n_qubits=self.n_qubits, indices_tamizados=tamizados,
            indices_muestra=muestra, diferencias_muestra=diferencias,
            abortado=False, motivo_aborto=None)
        self._contar_fallos(resultado)
        if mensaje is not None:
            resultado.mensaje_original = mensaje
            resultado.bits_mensaje = len(texto_a_bits(mensaje))

        motivo = self._decidir_aborto(muestra, diferencias)
        if motivo:
            resultado.abortado = True
            resultado.motivo_aborto = motivo
            resultado.estado_cifrado = "abortado"
        else:
            self._extraer_clave(resultado, tamizados, muestra)
            if mensaje is not None:
                self._procesar_mensaje(resultado, mensaje)

        if mostrar:
            self._mostrar(resultado)
        self._emitir_traza(resultado)
        return resultado

    # ------------------------------------------------------------------
    # Pasos del protocolo
    # ------------------------------------------------------------------
    def _tamizar(self) -> List[int]:
        """Compara bases publicamente y devuelve las posiciones coincidentes."""
        bases_a = self.alice.revelar_bases()
        bases_b = self.bob.revelar_bases()
        return [i for i in range(self.n_qubits) if bases_a[i] == bases_b[i]]

    def _comparar_muestra(self, tamizados: List[int]):
        """
        Elige al azar una fraccion de las posiciones tamizadas (hacia abajo), compara
        los bits de Alice y Bob en ellas y cuenta las diferencias.
        Devuelve (indices_muestra, diferencias).
        """
        k = int(len(tamizados) * self.fraccion_muestra)
        if k == 0:
            return [], 0
        muestra = sorted(self._rng.sample(tamizados, k))
        return muestra, sum(1 for i in muestra if self.alice.bits[i] != self.bob.bits[i])

    @staticmethod
    def _decidir_aborto(muestra: List[int], diferencias: int) -> Optional[str]:
        """Devuelve el motivo de aborto o None si el protocolo puede continuar."""
        if not muestra:
            return ("Muestra vacia: casi ningun qubit coincidio en base, asi que no hay bits "
                    "para comparar y no se puede comprobar que no hubo espia.")
        if diferencias > 0:
            return (f"{diferencias} diferencia(s) en {len(muestra)} bit(s) comparados: "
                    "con una sola diferencia se aborta (puede ser Eve o ruido).")
        return None

    def _contar_fallos(self, res: ResultadoSixState) -> None:
        """Cuenta, sobre todos los qubits tamizados, los fallos por Eve y por ruido."""
        for i in res.indices_tamizados:
            if self.alice.bits[i] == self.bob.bits[i]:
                continue
            if self._causa(i) == "eve":
                res.fallos_eve += 1
            else:
                res.fallos_ruido += 1

    def _causa(self, i: int) -> str:
        """Causa real de un fallo: Eve midio en otra base que Alice, o ruido."""
        eve = self.eve
        if eve is not None and eve.interceptado[i] and eve.bases[i] != self.alice.bases[i]:
            return "eve"
        return "ruido"

    def _extraer_clave(self, res: ResultadoSixState, tamizados: List[int],
                       muestra: List[int]) -> None:
        """La clave son las posiciones tamizadas que no se revelaron en la muestra."""
        usados = set(muestra)
        clave_idx = [i for i in tamizados if i not in usados]
        res.indices_clave = clave_idx
        res.clave_alice = [self.alice.bits[i] for i in clave_idx]
        res.clave_bob = [self.bob.bits[i] for i in clave_idx]
        res.errores_clave_final = sum(
            1 for a, b in zip(res.clave_alice, res.clave_bob) if a != b)
        if self.eve is not None:
            res.bits_conocidos_eve = self.eve.bits_conocidos(
                clave_idx, self.alice.bits, self.alice.bases)

    def _procesar_mensaje(self, res: ResultadoSixState, mensaje: str) -> None:
        """
        Cifra con la clave de Alice y descifra con la de Bob.

        Coherencia: Alice y Bob aplican la misma regla (bit i del mensaje con el bit
        i % len(clave) de la clave), asi que si sus claves son iguales Bob recupera el
        texto aunque la clave sea corta. Estados: "ok" (clave >= mensaje),
        "clave_reutilizada" (clave corta repetida, NO segura) y "clave_insuficiente"
        (sin ningun bit de clave: no se cifra).
        """
        if not res.clave_alice:
            res.estado_cifrado = "clave_insuficiente"
            return
        res.mensaje_cifrado = self.alice.cifrar(mensaje, res.clave_alice)
        res.mensaje_descifrado = self.bob.descifrar(res.mensaje_cifrado, res.clave_bob)
        res.estado_cifrado = "ok" if len(res.clave_alice) >= res.bits_mensaje else "clave_reutilizada"

    def _etapa(self, nombre: str) -> None:
        """Avisa al callback al_evento que comienza una etapa (no se guarda en eventos)."""
        if self._al_evento is not None:
            self._al_evento({"tipo": "etapa", "nombre": nombre})

    # ------------------------------------------------------------------
    # Salida (reutilizable desde un futuro backend WebSocket)
    # ------------------------------------------------------------------
    @staticmethod
    def _formatear_tabla(titulo: str, columnas: List[str], filas: List[List[Any]]) -> str:
        """Construye una tabla de texto con columnas alineadas."""
        celdas = [[str(c) for c in fila] for fila in filas]
        anchos = [max([len(columnas[j])] + [len(f[j]) for f in celdas])
                  for j in range(len(columnas))]
        linea = "+-" + "-+-".join("-" * a for a in anchos) + "-+"
        def fmt(fila):
            return "| " + " | ".join(c.ljust(a) for c, a in zip(fila, anchos)) + " |"
        partes = [titulo, linea, fmt(columnas), linea] + [fmt(f) for f in celdas] + [linea]
        return "\n".join(partes)

    def _print_table(self, tipo: str, titulo: str, columnas: List[str],
                     filas: List[List[Any]]) -> None:
        """Emite una tabla: la imprime/envia por 'salida' y registra el evento estructurado."""
        evento = {"tipo": tipo, "titulo": titulo, "columnas": columnas, "filas": filas}
        self.eventos.append(evento)
        if self._al_evento is not None:
            self._al_evento(evento)
        self._salida(self._formatear_tabla(titulo, columnas, filas))

    def _destino(self, i: int, muestra: set, clave: set) -> str:
        """Destino de un qubit: clave, muestra, sin_clave (abortado) o descartado."""
        if self.alice.bases[i] != self.bob.bases[i]:
            return "descartado"
        if i in muestra:
            return "muestra"
        if i in clave:
            return "clave"
        return "sin_clave"

    def _print_qubits(self, res: ResultadoSixState, limite: Optional[int] = None) -> None:
        """
        Tabla unica con todos los qubits: lo que hizo Alice, Eve (si existe) y Bob,
        si las bases coincidieron, a donde fue cada qubit y si Alice y Bob difieren
        (con la causa: Eve o ruido).
        """
        muestra, clave = set(res.indices_muestra), set(res.indices_clave)
        columnas = ["#", "Alice bit", "Alice base"]
        if self.eve is not None:
            columnas += ["Eve base", "Eve bit"]
        columnas += ["Bob base", "Bob bit", "Base coincide", "Destino", "Resultado"]
        total = self.n_qubits if limite is None else min(limite, self.n_qubits)
        etiquetas = {"descartado": "descartado", "muestra": "muestra",
                     "clave": "clave", "sin_clave": "sin clave (aborto)"}
        filas = []
        for i in range(total):
            fila = [i, self.alice.bits[i], self.alice.bases[i]]
            if self.eve is not None:
                if self.eve.interceptado[i]:
                    fila += [self.eve.bases[i], self.eve.bits[i]]
                else:
                    fila += ["-", "-"]
            coincide = self.alice.bases[i] == self.bob.bases[i]
            if not coincide:
                resultado = "-"
            elif self.alice.bits[i] != self.bob.bits[i]:
                resultado = "error (Eve)" if self._causa(i) == "eve" else "error (ruido)"
            else:
                resultado = "ok"
            fila += [self.bob.bases[i], self.bob.bits[i], "si" if coincide else "no",
                     etiquetas[self._destino(i, muestra, clave)], resultado]
            filas.append(fila)
        n_t = len(res.indices_tamizados)
        titulo = (f"Todos los qubits: {self.n_qubits} enviados, {n_t} con base coincidente, "
                  f"{self.n_qubits - n_t} descartados")
        if total < self.n_qubits:
            titulo += f" (se muestran los primeros {total})"
        self._print_table("qubits", titulo, columnas, filas)

    def construir_traza(self, res: ResultadoSixState) -> Dict[str, Any]:
        """
        Seguimiento qubit por qubit, en formato compacto y serializable a JSON.

        Cada qubit: i (posicion), a=[bit, base] de Alice, e=None o [base, bit, distinta]
        de Eve (distinta=1 si midio en base distinta a la de Alice), b=[base, bit] de
        Bob, c=1 si las bases coinciden, d=destino (descartado, muestra, clave,
        sin_clave), x=1 si Alice y Bob difieren con bases iguales, causa=None,
        "eve" o "ruido", j=posicion en la clave (o None), k=primer bit del mensaje
        que cifra este bit de clave (o None) y u=cuantos bits del mensaje cifra
        (mas de uno si la clave se reutiliza).
        """
        muestra, clave = set(res.indices_muestra), set(res.indices_clave)
        posicion_clave = {q: j for j, q in enumerate(res.indices_clave)}
        largo = len(res.indices_clave)
        cifra = res.estado_cifrado in ("ok", "clave_reutilizada")
        qubits = []
        for i in range(self.n_qubits):
            a_bit, a_base = self.alice.bits[i], self.alice.bases[i]
            e = None
            if self.eve is not None and self.eve.interceptado[i]:
                e = [self.eve.bases[i], self.eve.bits[i], int(self.eve.bases[i] != a_base)]
            coincide = a_base == self.bob.bases[i]
            error = coincide and a_bit != self.bob.bits[i]
            j = posicion_clave.get(i)
            k = u = None
            if j is not None and cifra:
                usos = len(range(j, res.bits_mensaje, largo))
                if usos:
                    k, u = j, usos
            qubits.append({"i": i, "a": [a_bit, a_base], "e": e,
                           "b": [self.bob.bases[i], self.bob.bits[i]],
                           "c": int(coincide), "d": self._destino(i, muestra, clave),
                           "x": int(error), "causa": self._causa(i) if error else None,
                           "j": j, "k": k, "u": u})
        return {"n_qubits": self.n_qubits, "con_eve": self.eve is not None,
                "bits_mensaje": res.bits_mensaje, "abortado": res.abortado,
                "estado_cifrado": res.estado_cifrado,
                "diferencias_muestra": res.diferencias_muestra,
                "bits_comparados": res.bits_comparados,
                "fallos_eve": res.fallos_eve, "fallos_ruido": res.fallos_ruido,
                "coincidentes": len(res.indices_tamizados),
                "backend": OperacionesCuanticas.info_backend(), "qubits": qubits}

    def _emitir_traza(self, res: ResultadoSixState) -> None:
        """Entrega la traza al callback al_evento (no se guarda en self.eventos)."""
        if self._al_evento is not None:
            self._al_evento({"tipo": "traza", **self.construir_traza(res)})

    def _print_muestra(self, res: ResultadoSixState) -> None:
        """Tabla con la comparacion de la muestra y la decision tomada."""
        decision = f"ABORTADO: {res.motivo_aborto}" if res.abortado else "Continua"
        self._print_table(
            "muestra", "Comparacion de la muestra", ["Concepto", "Valor"],
            [["Bits comparados", res.bits_comparados],
             ["Diferencias", res.diferencias_muestra],
             ["Decision", decision]])

    def _print_clave(self, res: ResultadoSixState) -> None:
        """Tabla resumen de la clave final obtenida."""
        self._print_table(
            "clave", "Clave final", ["Concepto", "Valor"],
            [["Longitud (bits)", len(res.clave_alice)],
             ["Diferencias Alice/Bob", res.errores_clave_final],
             ["Bits que Eve conoce", res.bits_conocidos_eve if self.eve else "sin Eve"]])

    def _print_mensaje(self, res: ResultadoSixState) -> None:
        """Tabla con el mensaje original, el cifrado y el resultado de Bob."""
        if res.mensaje_cifrado is None:
            valor_cifrado = (f"clave insuficiente ({len(res.clave_alice)} bits de clave, "
                             f"{res.bits_mensaje} necesarios)")
        else:
            cifrado = "".join(map(str, res.mensaje_cifrado))
            valor_cifrado = cifrado if len(cifrado) <= 48 else cifrado[:48] + "..."
            if res.estado_cifrado == "clave_reutilizada":
                valor_cifrado += f" (clave de {len(res.clave_alice)} bits repetida: no es segura)"
        self._print_table(
            "mensaje", "Mensaje", ["Concepto", "Valor"],
            [["Original", res.mensaje_original], ["Cifrado (bits)", valor_cifrado],
             ["Descifrado por Bob", res.mensaje_descifrado]])

    def _mostrar(self, res: ResultadoSixState) -> None:
        """Imprime todas las tablas relevantes de una sesion."""
        self._print_qubits(res, self.max_filas_tabla)
        self._print_muestra(res)
        if not res.abortado:
            self._print_clave(res)
            if res.mensaje_original is not None:
                self._print_mensaje(res)
