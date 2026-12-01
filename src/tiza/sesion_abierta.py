"""La sesión abierta: su estado y la interfaz que atiende las peticiones del buzón.

Tras el login, la sesión del docente no trabaja con variables sueltas: aquí vive
el aula ya autenticada, la configuración capturada al abrir (alterar ``tiza.toml``
después no puede redirigir la publicación), la presencia, los nombres de curso
(solo para la presencia, nunca a ``.tiza``) y lo que solo existe mientras la
sesión está abierta: el cupo de pruebas, el registro de verificados en memoria y
el directorio privado de las vistas previas.

``SesionAbierta.atender`` valida la petición con el esquema del buzón y devuelve
el informe del esquema cerrado de :mod:`tiza.informe`; es la superficie de la
sesión abierta, la usan ``tiza sesion`` (``sesion._servir``) y los tests.

Lo común con la terminal directa vive en
:func:`tiza.publicacion.publicar_en_cursos`; aquí quedan la lectura de la petición
y lo que solo existe en una sesión: la vigencia de la petición, el cupo y el
registro de verificados en memoria.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import buzon, contenido, estado, informe, publicacion, publicar, rutas, tipos
from .calificacion import ponderacion
from .calificacion.carpeta import cargar_calificacion
from .calificacion.esquema import ErrorCalificacion
from .calificacion.ponderacion_esquema import cargar_ponderacion, es_ponderacion
from .config import Config
from .contenido import Documento, ErrorContenido
from .estructura import Estructura
from .publicacion import Presencia
from .publicar import AulaVirtual, ErrorPublicacion, autenticar_con

__all__ = [
    "Conexion",
    "SesionAbierta",
    "estructura_con",
    "registrar",
]


def registrar(documento: dict, carpeta: Path, presencia: Presencia) -> dict:
    """Escribe ``.tiza/informe.json`` y se lo cuenta al docente."""
    try:
        informe.escribir(documento, Path(carpeta) / rutas.CARPETA_TRABAJO)
    except (informe.ErrorInforme, OSError):
        presencia.informar(publicacion.Aviso.informe_no_escrito())
    presencia.informar(publicacion.Aviso.resultado(documento))
    return documento


def _calificador_para_estructura(
    arbol: ponderacion.ArbolPonderacion, secciones: Estructura
) -> dict:
    """El árbol de categorías de ``tiza estructura --calificador``: nombres y porcentajes, sin notas."""
    seccion_de_cmid = {
        actividad.cmid: seccion.nombre for seccion in secciones for actividad in seccion.actividades
    }
    categorias: list[dict] = []
    for nodo in arbol.nodos:
        if nodo.clase != "categoria":
            continue
        hijos: list[dict] = []
        for hijo in arbol.hijos(nodo.eid):
            porcentaje = ponderacion.porcentaje_efectivo(hijo, arbol)
            if hijo.clase == "actividad":
                tipo = tipos.de_modulo(hijo.tipo or "") or hijo.tipo or "desconocido"
                hijos.append(
                    {
                        "tipo": "actividad",
                        "actividad": tipo,
                        "nombre": estado.texto_guardado(hijo.nombre),
                        "seccion": (
                            estado.texto_guardado(seccion_de_cmid[hijo.cmid])
                            if hijo.cmid is not None and hijo.cmid in seccion_de_cmid
                            else None
                        ),
                        "porcentaje": porcentaje,
                    }
                )
            elif hijo.clase == "manual":
                hijos.append(
                    {
                        "tipo": "elemento",
                        "nombre": estado.texto_guardado(hijo.nombre),
                        "porcentaje": porcentaje,
                    }
                )
            elif hijo.clase == "categoria":
                hijos.append(
                    {
                        "tipo": "categoria",
                        "nombre": estado.texto_guardado(hijo.nombre),
                        "porcentaje": porcentaje,
                    }
                )
        categorias.append(
            {
                "nombre": estado.texto_guardado(nodo.nombre),
                "ruta": [estado.texto_guardado(nombre) for nombre in arbol.ruta(nodo.eid)],
                "calculo": {
                    ponderacion.MEDIA_PONDERADA: "media_ponderada",
                    ponderacion.NATURAL: "natural",
                }.get(nodo.agregacion if nodo.agregacion is not None else -1, "otro"),
                "solo_no_vacias": nodo.solo_no_vacias,
                "bloqueada": nodo.bloqueado,
                "tiene_notas": nodo.tiene_notas,
                "porcentaje": ponderacion.porcentaje_efectivo(nodo, arbol),
                "hijos": hijos,
            }
        )
    return {"categorias": categorias}


def estructura_con(
    aula: AulaVirtual,
    cfg: Config,
    carpeta: Path,
    *,
    ficheros: Sequence[Documento] = (),
    calificador: bool = False,
    debug: bool = False,
) -> dict:
    """Con el aula ya abierta: lee y guarda la estructura de los cursos configurados.

    Con ``ficheros``, el informe lleva además un ``Fichero`` por documento y curso real que dice
    si el docente retocó la actividad a mano (``cambiada``, ``sin_cambios`` o ``sin_registro``).
    Sin ellos no se lee nada más. El curso de pruebas no se comprueba. Con ``calificador`` se
    lee también el árbol de categorías (método, «solo no vacías», bloqueo, notas y porcentajes)
    y ``estructura.json`` pasa a la versión 3.
    """
    borrador = informe.Borrador("estructura")
    borrador.paso("LOGIN")
    cursos: dict[str, Any] = {}
    reales: list[tuple[int, Estructura]] = []  # las secciones de cada curso real, para --cambios
    try:
        destinos: list[tuple[str, int]] = []
        if "pruebas" in cfg.cursos:
            destinos.append(("pruebas", cfg.cursos["pruebas"]))
        destinos += [("real", curso_id) for curso_id in cfg.reales]
        for nombre, curso_id in destinos:
            secciones = aula.estructura(curso_id)
            curso = {
                "id": curso_id,
                "secciones": [seccion.para_fichero() for seccion in secciones],
            }
            if calificador:
                curso["calificador"] = _calificador_para_estructura(
                    aula.arbol_ponderacion(curso_id, None), secciones
                )
            if nombre == "real":
                cursos.setdefault("real", []).append(curso)
                reales.append((curso_id, secciones))
            else:
                cursos[nombre] = curso
            borrador.paso("ESTRUCTURA", detalle=f"{nombre}: {len(secciones)} secciones")
    except ErrorPublicacion as exc:
        borrador.fallo("ESTRUCTURA", exc.codigo)
        borrador.error(exc.codigo)
        publicacion.depurar(exc, debug)
        return borrador.documento("error")
    try:
        estado.escribir_estructura(
            Path(carpeta) / rutas.CARPETA_TRABAJO, cursos, version=3 if calificador else 2
        )
    except estado.ErrorEstado as exc:
        borrador.fallo("ESTRUCTURA", exc.codigo)
        borrador.error(exc.codigo)
        return borrador.documento("error")
    # Después de escribir: un ``copia.json`` que no vale solo impide el informe de cambios.
    cambios: list[informe.Fichero] = []
    try:
        for curso_id, secciones in reales if ficheros else []:
            cambios += publicacion.cambios_en_el_aula(
                aula, secciones, ficheros, curso_id, Path(carpeta) / rutas.CARPETA_TRABAJO
            )
    except estado.ErrorEstado as exc:  # ``copia.json`` que no vale
        borrador.fallo("ESTRUCTURA", exc.codigo)
        borrador.error(exc.codigo)
        return borrador.documento("error")
    except ErrorPublicacion as exc:
        borrador.fallo("ESTRUCTURA", exc.codigo)
        borrador.error(exc.codigo)
        publicacion.depurar(exc, debug)
        return borrador.documento("error")
    for fichero in cambios:
        borrador.fichero(fichero)
    return borrador.documento()


def _ruta_dentro(base: Path, nombre: str) -> Path | None:
    try:
        ruta = (base / nombre).resolve()
    except (OSError, RuntimeError):
        return None
    if not ruta.is_relative_to(base):
        return None
    return ruta


@dataclass
class Conexion:
    """El aula viva y la contraseña en memoria para volver a entrar (solo la sesión).

    Sin contraseña (el docente entró por la ventana) no se comprueba ni se reconecta.
    La contraseña no sale de aquí: ``repr`` la oculta y no se escribe en ningún sitio.
    """

    aula: AulaVirtual
    url: str
    usuario: str
    contrasena: publicar.Contrasena | None = field(default=None, repr=False)
    entrar: Callable[[str, str, publicar.Acreditacion], AulaVirtual] = autenticar_con

    @property
    def puede_reconectar(self) -> bool:
        return self.contrasena is not None

    def asegurar(self, presencia: Presencia) -> AulaVirtual:
        """El aula para esta petición: vuelve a entrar como mucho una vez si hace falta."""
        if self.contrasena is None:
            return self.aula
        try:
            viva = self.aula.sesion_viva()
        except Exception:  # noqa: BLE001 - la comprobación nunca debe romper la sesión
            viva = True
        if viva:
            return self.aula
        try:
            self.aula = self.entrar(self.url, self.usuario, self.contrasena)
        except ErrorPublicacion:
            self.contrasena = None  # un fallo de credenciales no se repite
            presencia.informar(publicacion.Aviso.aula_no_reconectada())
            return self.aula
        presencia.informar(publicacion.Aviso.aula_reconectada())
        return self.aula


@dataclass
class SesionAbierta:
    """El aula abierta y lo que se acumula entre peticiones de la misma sesión."""

    aula: AulaVirtual
    cfg: Config
    carpeta: Path
    presencia: Presencia
    nombres: Mapping[int, str] = field(default_factory=dict)
    dir_vistas: Path | None = None
    debug: bool = False
    # Solo lo publicado en pruebas en esta sesión: la puerta de real lo lee de aquí,
    # nunca de verificados.json (el agente puede escribir ese fichero).
    verificados: dict[str, estado.Verificado] = field(default_factory=dict)
    cupo: dict = field(default_factory=lambda: {"pruebas": 0, "copias": 0, "copias_actividad": 0})
    conexion: Conexion | None = None  # el aula viva y la contraseña en memoria

    def _calificador(self, peticion: dict, base: Path, entorno: str, curso: int | None) -> dict:
        """``tiza calificador``: el esquema y todas las actividades de la carpeta, no solo los
        ficheros de la petición. Un ``.yaml`` con la raíz ``ponderacion`` va a la ponderación. Lo que se puede saber sin el aula (el esquema, los ``evalua`` y que
        sus pesos cuadren) se comprueba antes de gastar cupo o leer nada del aula."""
        comando = peticion["comando"]
        nombre = peticion["ficheros"][0]
        ruta = _ruta_dentro(base, nombre)
        if ruta is None:
            return informe.crear(
                comando, "error", [], [], ["RUTA_FUERA_DE_CARPETA"], entorno, curso
            )
        dir_tiza = base / rutas.CARPETA_TRABAJO
        if es_ponderacion(ruta, base):
            try:
                ponderacion = cargar_ponderacion(ruta, base)
            except ErrorCalificacion as exc:  # también ErrorPonderacion
                return informe.crear(comando, "error", [], [], [exc.codigo], entorno, curso)
            documento = publicacion.ponderacion_en_cursos(
                self.aula,
                self.cfg,
                ponderacion,
                base,
                self.presencia,
                entorno=entorno,
                nombre_esquema=nombre,
                vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
                cupo=self.cupo,
                avisar_en_pruebas=True,
                nombres=self.nombres,
                debug=self.debug,
            )
            return registrar(documento, base, self.presencia)
        try:
            esquema, documentos = cargar_calificacion(ruta, base)
        except ErrorCalificacion as exc:
            return informe.crear(comando, "error", [], [], [exc.codigo], entorno, curso)
        documento = publicacion.calificador_en_cursos(
            self.aula,
            self.cfg,
            esquema,
            documentos,
            base,
            self.presencia,
            entorno=entorno,
            nombre_esquema=nombre,
            vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
            cupo=self.cupo,
            avisar_en_pruebas=True,
            nombres=self.nombres,
            debug=self.debug,
        )
        return registrar(documento, base, self.presencia)

    def atender(self, peticion: dict) -> dict:
        """Atiende una petición del buzón y devuelve su informe.

        Valida la petición con el esquema del buzón (``buzon.validar_peticion``):
        la interfaz solo acepta lo que garantiza el protocolo, también cuando la
        llama un test.
        """
        buzon.validar_peticion(peticion)
        if self.conexion is not None:
            self.aula = self.conexion.asegurar(self.presencia)
        comando = peticion["comando"]
        base = Path(self.carpeta).resolve()
        if comando == "estructura":
            if not self.cfg.reales:
                return informe.crear(comando, "error", [], [], ["CURSO_NO_CONFIGURADO"])
            pedidos: list[Documento] = []
            for nombre in peticion["ficheros"]:
                ruta = _ruta_dentro(base, nombre)
                if ruta is None:
                    return informe.crear(comando, "error", [], [], ["RUTA_FUERA_DE_CARPETA"])
                try:
                    pedidos.append(contenido.cargar(ruta, raiz=base))
                except ErrorContenido as exc:
                    return informe.crear(comando, "error", [], [], [exc.codigo])
            documento = estructura_con(
                self.aula,
                self.cfg,
                base,
                ficheros=pedidos,
                calificador=bool(peticion.get("calificador", False)),
                debug=self.debug,
            )
            return registrar(documento, base, self.presencia)
        if comando == "copia":
            dir_tiza = base / rutas.CARPETA_TRABAJO
            if peticion["ficheros"]:
                documento = publicacion.copiar_actividades(
                    self.aula,
                    self.cfg,
                    peticion["curso"],
                    peticion["ficheros"],
                    base,
                    self.presencia,
                    self.cupo,
                    nombres=self.nombres,
                    vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
                    debug=self.debug,
                )
            else:
                documento = publicacion.copiar_curso(
                    self.aula,
                    self.cfg,
                    peticion["curso"],
                    base,
                    self.presencia,
                    self.cupo,
                    nombres=self.nombres,
                    vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
                    debug=self.debug,
                )
            return registrar(documento, base, self.presencia)
        entorno = peticion["entorno"]
        cursos_de_entorno: tuple[int, ...] = (
            (self.cfg.cursos["pruebas"],)
            if "pruebas" in self.cfg.cursos and entorno == "pruebas"
            else ()
        )
        if entorno == "real":
            cursos_de_entorno = self.cfg.reales
        if not cursos_de_entorno:
            codigo = "SIN_CURSO_PRUEBAS" if entorno == "pruebas" else "CURSO_NO_CONFIGURADO"
            return informe.crear(comando, "error", [], [], [codigo], entorno)
        # En el informe, el curso solo si es uno: con varios, cada fichero lleva el suyo.
        curso = cursos_de_entorno[0] if len(cursos_de_entorno) == 1 else None
        if comando == "calificador":
            return self._calificador(peticion, base, entorno, curso)
        documentos: list[Documento] = []
        for nombre in peticion["ficheros"]:
            ruta = _ruta_dentro(base, nombre)
            if ruta is None:
                return informe.crear(
                    comando, "error", [], [], ["RUTA_FUERA_DE_CARPETA"], entorno, curso
                )
            try:
                doc = contenido.cargar(ruta, raiz=base)
            except ErrorContenido as exc:
                return informe.crear(comando, "error", [], [], [exc.codigo], entorno, curso)
            # Defensa en profundidad: ``cargar`` con ``raiz`` ya lo impide.
            if any(not recurso.ruta.resolve().is_relative_to(base) for recurso in doc.recursos):
                return informe.crear(
                    comando, "error", [], [], ["RUTA_FUERA_DE_CARPETA"], entorno, curso
                )
            documentos.append(doc)
        dir_tiza = base / rutas.CARPETA_TRABAJO
        if comando == "ordenar":
            documento = publicacion.ordenar_en_cursos(
                self.aula,
                self.cfg,
                documentos,
                base,
                self.presencia,
                entorno=entorno,
                vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
                cupo=self.cupo,
                avisar_en_pruebas=True,
                nombres=self.nombres,
                debug=self.debug,
            )
            return registrar(documento, base, self.presencia)
        if entorno == "real":
            documento = publicacion.publicar_en_cursos(
                self.aula,
                self.cfg,
                documentos,
                base,
                self.presencia,
                entorno="real",
                visible=peticion["visible"],
                solo_fechas=peticion["solo_fechas"],
                verificados=self.verificados,
                vigente=lambda: buzon.peticion_pendiente(dir_tiza, peticion["id"]),
                nombres=self.nombres,
                dir_vistas=self.dir_vistas,
                debug=self.debug,
            )
            return registrar(documento, base, self.presencia)
        documento = publicacion.publicar_en_cursos(
            self.aula,
            self.cfg,
            documentos,
            base,
            self.presencia,
            entorno="pruebas",
            visible=peticion["visible"],
            solo_fechas=peticion["solo_fechas"],
            cupo=self.cupo,
            avisar_en_pruebas=True,
            debug=self.debug,
        )
        if documento["resultado"] == "ok":
            for fichero in documento["ficheros"]:
                estado.anotar_verificado(
                    self.verificados, fichero["hash"], fichero["nombre"], fichero["cmid"]
                )
        return registrar(documento, base, self.presencia)
