"""Tests de la CLI: TTY, contraseña, informes y comandos offline."""

from __future__ import annotations

import base64
import json
import sys
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from dobles import MoodleFalso, configurar_aula
from tiza import (
    actualizacion,
    aislamiento,
    buzon,
    cli,
    config,
    contenido,
    estado,
    informe,
    publicar,
    sesion,
    sesion_abierta,
    terminal,
)

PAGINA = "---\ntipo: pagina\nnombre: Repaso\nseccion: 3\n---\n\n## Repaso\n\nContenido.\n"


class SalidaFalsa:
    def __init__(self, interactiva: bool = True):
        self._interactiva = interactiva
        self.texto: list[str] = []

    def isatty(self) -> bool:
        return self._interactiva

    def write(self, texto: str) -> int:
        self.texto.append(texto)
        return len(texto)

    def flush(self) -> None:
        pass

    def readline(self) -> str:
        return "s\n"

    def contenido(self) -> str:
        return "".join(self.texto)


def simular_terminal(monkeypatch, interactiva: bool = True) -> SalidaFalsa:
    salida = SalidaFalsa(interactiva)
    monkeypatch.setattr("sys.stdin", salida)
    monkeypatch.setattr("sys.stdout", salida)
    monkeypatch.setattr(terminal.getpass, "getpass", lambda _prompt="": "secreta")
    return salida


def responder(monkeypatch, respuestas: list[str]) -> None:
    pendientes = iter(respuestas)
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(pendientes))


def configurar(tmp_path, monkeypatch, cursos=None) -> None:
    monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
    configurar_aula(tmp_path, cursos or {"pruebas": 1234, "real": 5678})


def escribir_pagina(tmp_path, texto: str = PAGINA) -> Path:
    ruta = tmp_path / "pagina.md"
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def leer_informe(tmp_path) -> dict:
    return json.loads((tmp_path / ".tiza" / "informe.json").read_text(encoding="utf-8"))


class TestSinTTY:
    def test_publicar_sin_tty_ni_sesion_falla_y_no_pide_password(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)

        def no_llamar():
            raise AssertionError("no se debe pedir la contraseña sin sesión")

        monkeypatch.setattr(terminal, "pedir_password", no_llamar)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        informe = leer_informe(tmp_path)
        assert "SIN_SESION" in informe["errores"]
        assert "SIN_TTY" not in informe["errores"]

    def test_estructura_sin_tty_ni_sesion_falla(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["estructura"]) == 1
        informe = leer_informe(tmp_path)
        assert "SIN_SESION" in informe["errores"]
        assert "SIN_TTY" not in informe["errores"]

    def test_publicar_sin_tty_en_worktree_lo_dice(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        (tmp_path / ".git").write_text("gitdir: /otra/.git/worktrees/asig\n", encoding="utf-8")
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        informe = leer_informe(tmp_path)
        assert "SIN_SESION" in informe["errores"]
        assert "worktree de git" in informe["pasos"][0]["detalle"]
        assert "worktree de git" in capsys.readouterr().err

    def test_sesion_sin_tty_falla(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["sesion"]) == 1
        assert "SIN_TTY" in leer_informe(tmp_path)["errores"]


class TestPassword:
    def test_no_acepta_password_por_argumento(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit) as exc:
            cli.main(["publicar", "pagina.md", "--en", "pruebas", "--password", "x"])
        assert exc.value.code == 2

    def test_password_solo_desde_la_terminal(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setenv("TIZA_PASSWORD", "desde-el-entorno")
        monkeypatch.setattr(terminal.getpass, "getpass", lambda _prompt="": "desde-la-terminal")
        capturado: dict = {}
        monkeypatch.setattr(
            "tiza.publicar.autenticar",
            lambda url, usuario, password: (
                capturado.update(url=url, usuario=usuario, password=password),
                MoodleFalso(),
            )[1],
        )
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 0
        assert capturado["password"] == "desde-la-terminal"
        assert capturado["usuario"] == "profe"


class TestPublicar:
    def test_publica_en_pruebas_y_registra_verificado(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 0
        informe = leer_informe(tmp_path)
        assert informe["resultado"] == "ok"
        assert informe["ficheros"][0]["cmid"] == 100
        assert informe["ficheros"][0]["oculto"] is True
        verificados = estado.cargar_verificados(tmp_path / ".tiza")
        assert contenido.hash_documento(contenido.cargar(tmp_path / "pagina.md")) in verificados
        assert "Curso de destino: id 1234" in salida.contenido()

    def test_publicar_directo_rechaza_un_recurso_oculto_antes_de_pedir_nada(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        (tmp_path / ".git").mkdir()
        (tmp_path / ".git" / "config").write_text("url = x", encoding="utf-8")
        escribir_pagina(tmp_path, PAGINA.replace("Contenido.", "[config](.git/config)"))
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        llamadas: list = []
        monkeypatch.setattr(
            "tiza.publicar.autenticar", lambda *a, **k: llamadas.append(a) or MoodleFalso()
        )
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        assert "RECURSO_NO_PERMITIDO" in leer_informe(tmp_path)["errores"]
        assert llamadas == []

    def test_publica_en_real_sin_verificar_rechaza(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        llamadas: list = []
        monkeypatch.setattr(
            "tiza.publicar.autenticar",
            lambda *a, **k: llamadas.append(a) or MoodleFalso(),
        )
        assert cli.main(["publicar", "pagina.md", "--en", "real"]) == 1
        informe = leer_informe(tmp_path)
        assert "VERIFICACION_PENDIENTE" in informe["errores"]
        assert llamadas == []

    def test_publica_en_real_con_verificado(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        doc = contenido.cargar(tmp_path / "pagina.md")
        estado.guardar_verificado(
            tmp_path / ".tiza", contenido.hash_documento(doc), "pagina.md", 100
        )
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s", "s"])  # destino y resumen
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["publicar", "pagina.md", "--en", "real"]) == 0
        assert leer_informe(tmp_path)["resultado"] == "ok"
        texto = salida.contenido()
        assert "Se va a publicar en el curso REAL" in texto
        assert "vista previa: " in texto
        # La vista va al directorio privado, no a la carpeta que escribe el agente.
        assert not (tmp_path / ".tiza" / "preview").exists()

    def test_la_publicacion_directa_cierra_la_sesion_del_aula(self, tmp_path, monkeypatch):
        moodle = MoodleFalso()
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 0
        assert moodle.cerradas == 1

    def test_error_de_moodle_no_se_filtra(self, tmp_path, monkeypatch):
        class MoodleQueFalla(MoodleFalso):
            def crear(self, curso_id, seccion_id, tipo, payload):
                raise publicar.ErrorPublicacion("ERROR_CREACION")

        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleQueFalla())
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        texto = (tmp_path / ".tiza" / "informe.json").read_text(encoding="utf-8")
        assert "ERROR_CREACION" in texto
        assert "<" not in texto


class TestEstructura:
    def test_escribe_la_estructura_de_los_dos_cursos(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s", "s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["estructura"]) == 0
        datos = json.loads((tmp_path / ".tiza" / "estructura.json").read_text(encoding="utf-8"))
        assert datos["cursos"]["pruebas"]["id"] == 1234
        assert datos["cursos"]["real"][0]["id"] == 5678
        assert datos["cursos"]["pruebas"]["secciones"][0]["numero"] == 3


class TestComprobar:
    def test_comprobar_ok(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        estado.escribir_estructura(
            tmp_path / ".tiza",
            {
                "pruebas": {
                    "id": 1234,
                    "secciones": [{"numero": 3, "nombre": "Tema 3", "id": 30}],
                }
            },
        )
        assert cli.main(["comprobar", "pagina.md"]) == 0
        assert (tmp_path / ".tiza" / "preview" / "pagina.html").is_file()
        informe = leer_informe(tmp_path)
        assert informe["pasos"][0]["resultado"] == "ok"
        assert informe["ficheros"][0]["seccion"] == "Tema 3"

    def test_comprobar_sin_estructura_falla(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        assert cli.main(["comprobar", "pagina.md"]) == 1
        assert "ESTRUCTURA_AUSENTE" in leer_informe(tmp_path)["errores"]

    def test_comprobar_seccion_ausente_falla(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        estado.escribir_estructura(
            tmp_path / ".tiza",
            {
                "pruebas": {
                    "id": 1234,
                    "secciones": [{"numero": 1, "nombre": "General", "id": 10}],
                }
            },
        )
        assert cli.main(["comprobar", "pagina.md"]) == 1
        assert "SECCION_AUSENTE" in leer_informe(tmp_path)["errores"]

    def test_comprobar_id_de_seccion_indica_el_numero(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path, PAGINA.replace("seccion: 3", "seccion: 12858"))
        estado.escribir_estructura(
            tmp_path / ".tiza",
            {
                "pruebas": {
                    "id": 1234,
                    "secciones": [{"numero": 1, "nombre": "Proyecto", "id": 12858}],
                }
            },
        )
        assert cli.main(["comprobar", "pagina.md"]) == 1
        assert "SECCION_ES_ID" in leer_informe(tmp_path)["errores"]
        assert "seccion: 1" in capsys.readouterr().err

    def test_comprobar_seccion_por_nombre_que_falta_avisa_y_pasa(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path, PAGINA.replace("seccion: 3", 'seccion: "Fracciones"'))
        estado.escribir_estructura(
            tmp_path / ".tiza",
            {
                "pruebas": {
                    "id": 1,
                    "secciones": [{"numero": 1, "nombre": "Proyecto", "id": 9}],
                }
            },
        )
        assert cli.main(["comprobar", "pagina.md"]) == 0
        assert "se creará oculta" in capsys.readouterr().out

    def test_comprobar_html_peligroso_falla(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path, PAGINA.replace("Contenido.", "<script>alert(1)</script>"))
        assert cli.main(["comprobar", "pagina.md"]) == 1
        assert "HTML_PELIGROSO" in leer_informe(tmp_path)["errores"]

    def test_comprobar_muestra_enlace_file(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        cli.main(["comprobar", "pagina.md"])
        salida = capsys.readouterr().out
        esperado = (tmp_path / ".tiza" / "preview" / "pagina.html").resolve().as_uri()
        assert f"Vista previa: {esperado}" in salida

    def test_comprobar_explica_cada_error_con_su_fichero(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "tarea.md").write_text(
            "---\ntipo: tarea\nnombre: T\nseccion: 3\n"
            "apertura: 2026-10-11\nentrega: 2026-10-10\n---\n\nx\n",
            encoding="utf-8",
        )
        (tmp_path / "sin_seccion.md").write_text(
            "---\ntipo: pagina\nnombre: P\n---\n\nx\n", encoding="utf-8"
        )
        assert cli.main(["comprobar", "tarea.md", "sin_seccion.md"]) == 1
        err = capsys.readouterr().err
        assert "tarea.md: FECHAS_INCOHERENTES: debe cumplirse apertura < entrega" in err
        assert "sin_seccion.md: CAMPO_FALTANTE: falta el campo «seccion»" in err
        detalles = [paso["detalle"] for paso in leer_informe(tmp_path)["pasos"]]
        assert "tarea.md: FECHAS_INCOHERENTES" in detalles
        assert "sin_seccion.md: CAMPO_FALTANTE" in detalles

    def test_comprobar_explica_la_seccion_ausente(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        estado.escribir_estructura(
            tmp_path / ".tiza",
            {"pruebas": {"id": 1, "secciones": [{"numero": 1, "nombre": "General", "id": 10}]}},
        )
        assert cli.main(["comprobar", "pagina.md"]) == 1
        assert "pagina.md: SECCION_AUSENTE: no existe la sección 3" in capsys.readouterr().err


def test_enlace_codifica_espacios_y_acentos(tmp_path):
    ruta = tmp_path / "Matemáticas 2º" / "Tema 1.html"
    enlace = terminal.enlace(ruta)
    assert enlace.startswith("file:///")
    assert " " not in enlace and "%20" in enlace


class TestConfigurar:
    def test_guarda_url_y_usuario_sin_password_ni_cursos(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        (tmp_path / "tiza.toml").write_text("[cursos]\nreal = 838\n", encoding="utf-8")
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["https://aula.ejemplo.org", "profe"])

        class RespuestaFalsa:
            url = "https://aula.ejemplo.org/centro/"
            status_code = 200

        monkeypatch.setattr(config.requests, "get", lambda *a, **k: RespuestaFalsa())
        assert cli.main(["configurar"]) == 0
        datos = json.loads((tmp_path / "prefs" / "config.json").read_text(encoding="utf-8"))
        assert datos == {"version": 1, "url": "https://aula.ejemplo.org/centro", "usuario": "profe"}
        # Los cursos son de la carpeta: configurar no los pregunta ni toca su tiza.toml.
        assert (tmp_path / "tiza.toml").read_text(encoding="utf-8") == "[cursos]\nreal = 838\n"
        assert "tiza empezar" in salida.contenido()

    def test_url_inaccesible_explica_que_hacer(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        monkeypatch.setattr(terminal, "exigir_tty", lambda: None)
        responder(monkeypatch, ["https://aula.ejemplo.org"])

        def sin_red(*a, **k):
            raise config.requests.ConnectionError("sin red")

        monkeypatch.setattr(config.requests, "get", sin_red)
        assert cli.main(["configurar"]) == 1
        err = capsys.readouterr().err
        assert "ERROR [URL_INACCESIBLE]" in err
        assert "Qué hacer: " in err

    def test_no_conecta_con_urls_invalidas(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["https://evil.example\\aula.ejemplo.org/centro"])

        def no_conectar(*a, **k):
            raise AssertionError("no se debe conectar con una URL inválida")

        monkeypatch.setattr(config.requests, "get", no_conectar)
        assert cli.main(["configurar"]) == 1
        assert "URL_NO_PERMITIDA" in capsys.readouterr().err

    def test_http_se_convierte_en_https(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        simular_terminal(monkeypatch)
        responder(
            monkeypatch,
            ["http://aula.ejemplo.org/centro", "profe", "", "", ""],
        )
        pedidas: list = []

        class RespuestaFalsa:
            url = "https://aula.ejemplo.org/centro/"
            status_code = 200

        monkeypatch.setattr(
            config.requests, "get", lambda url, **k: pedidas.append(url) or RespuestaFalsa()
        )
        assert cli.main(["configurar"]) == 0
        assert pedidas == ["https://aula.ejemplo.org/centro"]


class TestInstalarSkill:
    def test_copia_la_skill_a_los_destinos(self, tmp_path):
        destinos = cli.instalar_skill(tmp_path)
        assert len(destinos) == 4
        for destino in destinos:
            assert destino.is_file()
            assert destino.name == "SKILL.md"
            assert "tiza comprobar" in destino.read_text(encoding="utf-8")
        nombres = {destino.relative_to(tmp_path).as_posix() for destino in destinos}
        assert nombres == {
            ".claude/skills/tiza/SKILL.md",
            ".agents/skills/tiza/SKILL.md",
            ".codex/skills/tiza/SKILL.md",
            ".config/opencode/skills/tiza/SKILL.md",
        }

    def test_instalar_skill_copia_guias(self, tmp_path):
        cli.instalar_skill(tmp_path)
        assert (tmp_path / ".claude/skills/tiza/guias/unidad.md").is_file()
        registro = tmp_path / ".claude/skills/tiza/.tiza-instalado"
        lineas = registro.read_text(encoding="utf-8").splitlines()
        assert "SKILL.md" in lineas
        assert "guias/unidad.md" in lineas

    def test_instalar_skill_retira_guia_obsoleta(self, tmp_path):
        carpeta = tmp_path / ".claude/skills/tiza"
        (carpeta / "guias").mkdir(parents=True)
        (carpeta / "guias/vieja.md").write_text("vieja", encoding="utf-8")
        (carpeta / "guias/notas.md").write_text("mis notas", encoding="utf-8")
        (carpeta / ".tiza-instalado").write_text("SKILL.md\nguias/vieja.md\n", encoding="utf-8")
        cli.instalar_skill(tmp_path)
        assert not (carpeta / "guias/vieja.md").exists()
        assert (carpeta / "guias/notas.md").read_text(encoding="utf-8") == "mis notas"
        assert (carpeta / "guias/unidad.md").is_file()

    def test_instalar_skill_no_borra_fuera_de_la_carpeta(self, tmp_path):
        carpeta = tmp_path / ".claude/skills/tiza"
        carpeta.mkdir(parents=True)
        ajeno = tmp_path / "ajeno.md"
        ajeno.write_text("no tocar", encoding="utf-8")
        (carpeta / ".tiza-instalado").write_text("../../../ajeno.md\n", encoding="utf-8")
        cli.instalar_skill(tmp_path)
        assert ajeno.read_text(encoding="utf-8") == "no tocar"

    def test_instalar_skill_copia_ejemplos(self, tmp_path):
        cli.instalar_skill(tmp_path)
        carpeta = tmp_path / ".claude/skills/tiza"
        assert (carpeta / "ejemplos/unidad/2-que-es-una-fraccion.html").is_file()
        lineas = (carpeta / ".tiza-instalado").read_text(encoding="utf-8").splitlines()
        assert "ejemplos/unidad/2-que-es-una-fraccion.html" in lineas


def informe_ok(*, comando="publicar", entorno="pruebas", curso=1234) -> dict:
    return informe.crear(comando, "ok", [informe.Paso("LOGIN")], entorno=entorno, curso=curso)


def peticion_publicar(ficheros=("pagina.md",), entorno="pruebas", **cambios) -> dict:
    peticion = {
        "version": buzon.VERSION_PROTOCOLO,
        "id": "a" * 32,
        "comando": "publicar",
        "ficheros": list(ficheros),
        "entorno": entorno,
        "visible": False,
        "solo_fechas": False,
    }
    peticion.update(cambios)
    return peticion


def peticion_estructura() -> dict:
    return {
        "version": buzon.VERSION_PROTOCOLO,
        "id": "a" * 32,
        "comando": "estructura",
        "ficheros": [],
        "entorno": None,
        "visible": False,
        "solo_fechas": False,
    }


class TestBuzonAgente:
    def test_publicar_con_sesion_usa_el_buzon_sin_tty_ni_password(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        salida = simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)

        def no_password():
            raise AssertionError("con sesión abierta no se pide la contraseña")

        monkeypatch.setattr(terminal, "pedir_password", no_password)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe_ok()

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 0
        enviada = capturado["peticion"]
        assert enviada["comando"] == "publicar"
        assert enviada["entorno"] == "pruebas"
        assert enviada["ficheros"] == ["pagina.md"]
        assert enviada["visible"] is None
        assert len(enviada["id"]) == 32 and enviada["id"] == enviada["id"].lower()
        assert "Informe: ok" in salida.contenido()

    def test_publicar_con_sesion_devuelve_error_sin_password(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)

        def no_password():
            raise AssertionError("con sesión abierta no se pide la contraseña")

        monkeypatch.setattr(terminal, "pedir_password", no_password)
        respuesta = informe_ok()
        respuesta["resultado"] = "error"
        respuesta["errores"] = ["ERROR_CREACION"]
        monkeypatch.setattr(buzon, "enviar", lambda *a, **k: respuesta)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1

    def test_publicar_con_sesion_sin_respuesta_registra_informe(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)

        def enviar(*a, **k):
            raise buzon.ErrorBuzon("SIN_RESPUESTA", "la sesión no respondió a tiempo")

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        assert "SIN_RESPUESTA" in leer_informe(tmp_path)["errores"]

    def test_estructura_con_sesion_usa_el_buzon(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        salida = simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe_ok(comando="estructura", entorno=None, curso=None)

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["estructura"]) == 0
        assert capturado["peticion"]["comando"] == "estructura"
        assert capturado["peticion"]["entorno"] is None
        assert capturado["peticion"]["ficheros"] == []
        assert "Informe: ok" in salida.contenido()

    def test_estructura_con_cambios_deja_la_peticion_con_esos_ficheros(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe_ok(comando="estructura", entorno=None, curso=None)

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["estructura", "--cambios", "a.html", "b.md"]) == 0
        assert capturado["peticion"]["ficheros"] == ["a.html", "b.md"]
        assert capturado["peticion"]["entorno"] is None
        buzon.validar_peticion(capturado["peticion"])

    def test_estructura_calificador_lo_pide_en_la_peticion(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe_ok(comando="estructura", entorno=None, curso=None)

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["estructura", "--calificador"]) == 0
        assert capturado["peticion"]["calificador"] is True
        buzon.validar_peticion(capturado["peticion"])


def procesar(peticion, moodle, cfg, base, _dir_tiza=None, **opciones):
    """Lo que hace «tiza sesion» con una petición, con la presencia de la terminal."""
    abierta = sesion_abierta.SesionAbierta(
        moodle, cfg, base, terminal.PresenciaTerminal(), **opciones
    )
    return abierta.atender(peticion)


class TestProcesarPeticion:
    """Solo el despacho de la sesión: la publicación se prueba en ``test_publicacion.py``
    y el ciclo de la sesión, en ``test_sesion.py``."""

    def preparar(self, tmp_path, monkeypatch, cursos=None) -> object:
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch, cursos)
        return config.resolver(tmp_path)

    def test_real_sin_verificar_rechaza_antes_de_confirmar(self, tmp_path, monkeypatch):
        cfg = self.preparar(tmp_path, monkeypatch)
        llamadas: list = []
        monkeypatch.setattr(
            terminal,
            "confirmar_destino",
            lambda entorno, curso, nombre=None: llamadas.append(entorno) or True,
        )
        base = tmp_path.resolve()
        documento = procesar(
            peticion_publicar(entorno="real"),
            MoodleFalso(),
            cfg,
            base,
            base / ".tiza",
        )
        assert "VERIFICACION_PENDIENTE" in documento["errores"]
        assert llamadas == []

    def test_tiza_toml_posterior_no_redirige_la_sesion(self, tmp_path, monkeypatch):
        cfg = self.preparar(tmp_path, monkeypatch)
        base = tmp_path.resolve()
        dir_tiza = base / ".tiza"
        (tmp_path / "tiza.toml").write_text("[cursos]\nreal = 2222\n", encoding="utf-8")
        doc = contenido.cargar(tmp_path / "pagina.md")
        estado.guardar_verificado(dir_tiza, contenido.hash_documento(doc), "pagina.md", 100)
        verificados = estado.cargar_verificados(dir_tiza)  # el registro en memoria de la sesión
        llamadas: list = []
        monkeypatch.setattr(
            terminal,
            "confirmar_destino",
            lambda entorno, curso, nombre=None: llamadas.append((entorno, curso)) or True,
        )
        documento = procesar(
            peticion_publicar(entorno="real"),
            MoodleFalso(),
            cfg,
            base,
            dir_tiza,
            verificados=verificados,
        )
        assert llamadas == [("real", 5678)]
        assert documento["curso"] == 5678

    def test_error_de_moodle_no_se_filtra(self, tmp_path, monkeypatch):
        cfg = self.preparar(tmp_path, monkeypatch)

        class MoodleQueFalla(MoodleFalso):
            def crear(self, curso_id, seccion_id, tipo, payload):
                raise publicar.ErrorPublicacion("ERROR_CREACION")

        base = tmp_path.resolve()
        documento = procesar(peticion_publicar(), MoodleQueFalla(), cfg, base, base / ".tiza")
        texto = json.dumps(documento)
        assert documento["resultado"] == "error"
        assert "ERROR_CREACION" in documento["errores"]
        assert "<" not in texto

    def test_estructura_actualiza_el_fichero(self, tmp_path, monkeypatch):
        cfg = self.preparar(tmp_path, monkeypatch)
        base = tmp_path.resolve()
        dir_tiza = base / ".tiza"
        documento = procesar(peticion_estructura(), MoodleFalso(), cfg, base, dir_tiza)
        assert documento["resultado"] == "ok"
        datos = json.loads((dir_tiza / "estructura.json").read_text(encoding="utf-8"))
        assert datos["cursos"]["pruebas"]["id"] == 1234
        assert datos["cursos"]["real"][0]["id"] == 5678

    def test_estructura_con_calificador_escribe_la_v3_sin_notas(self, tmp_path, monkeypatch):
        from tiza.calificacion import ponderacion

        cfg = self.preparar(tmp_path, monkeypatch)
        base = tmp_path.resolve()
        dir_tiza = base / ".tiza"
        moodle = MoodleFalso()
        moodle.secciones[0]["modulos"] = [{"cmid": 999, "nombre": "Práctica", "tipo": "tarea"}]
        curso = 1234
        raiz = ponderacion.NodoPonderacion(
            "cg1", 1, "", "curso", "Curso", None, None, None, False, False, 13,
            None, None, None, None, False, None, False,
        )  # fmt: skip
        categoria = ponderacion.NodoPonderacion(
            "cg10", 10, "", "categoria", "PRIMERA EVALUACIÓN", "cg1", None, None, False, True, 10,
            False, (0, 10, 11, 12, 2, 4, 6, 8, 13), None, None, False, 10.0, False,
        )  # fmt: skip
        actividad = ponderacion.NodoPonderacion(
            "ig20", 20, "", "actividad", "Práctica", "cg10", 999, "assign", False, False, None,
            None, None, 1.0, 1.0, False, 10.0, False,
        )  # fmt: skip
        moodle.arboles_ponderacion[curso] = ponderacion.ArbolPonderacion(
            curso, (raiz, categoria, actividad), "."
        )
        peticion = {**peticion_estructura(), "calificador": True}
        documento = procesar(peticion, moodle, cfg, base, dir_tiza)
        assert documento["resultado"] == "ok"
        datos = json.loads((dir_tiza / "estructura.json").read_text(encoding="utf-8"))
        assert datos["version"] == 3
        calificador = datos["cursos"]["pruebas"]["calificador"]
        [cat] = calificador["categorias"]
        assert cat["nombre"] == "PRIMERA EVALUACIÓN"
        assert cat["ruta"] == ["PRIMERA EVALUACIÓN"]
        assert cat["calculo"] == "media_ponderada" and cat["tiene_notas"] is True
        [hijo] = cat["hijos"]
        assert hijo == {
            "tipo": "actividad",
            "actividad": "tarea",
            "nombre": "Práctica",
            "seccion": "Tema 3",
            "porcentaje": 100.0,
        }
        assert '"notas"' not in json.dumps(datos["cursos"]["pruebas"])


def test_minutos_tiene_limite():
    with pytest.raises(SystemExit):
        cli._parser().parse_args(["sesion", "--minutos", "100000"])
    assert cli._parser().parse_args(["sesion", "--minutos", "480"]).minutos == 480


_VERSION_NUEVA = cli._version_nueva

WHEEL = f"{cli.REPO_GIT}/releases/download/v0.10.0/tiza-0.10.0-py3-none-any.whl"
ZIP = f"{cli.REPO_GIT}/archive/v0.10.0.zip"


def ultima_release(monkeypatch, destino="https://github.com/balejosg/tiza/releases/tag/v0.10.0"):
    """Simula la redirección de /releases/latest (sin red); devuelve las URL pedidas."""
    pedidas: list[str] = []

    def head(url, **opciones):
        assert opciones.get("allow_redirects") is False
        pedidas.append(url)
        return type("R", (), {"headers": {"Location": destino} if destino else {}})()

    monkeypatch.setattr(actualizacion.requests, "head", head)
    return pedidas


class TestActualizar:
    @pytest.fixture
    def ejecutadas(self, monkeypatch):
        """Simula uv y GitHub: la última release es v0.10.0; uv falla en lo que diga `fallos`."""
        ejecutadas: list[list[str]] = []
        self.fallos: set[str] = set()
        self.pedidas = ultima_release(monkeypatch)
        monkeypatch.delenv("TIZA_REF", raising=False)
        monkeypatch.setattr(cli, "__version__", "0.5.1")
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: f"/bin/{nombre}")
        monkeypatch.setattr(actualizacion, "tiene_ventana", lambda: False)
        # Sin ventana, como en Linux: en Windows y macOS «actualizar» instala también el extra
        # (lo prueban los tests de win32 y darwin, que fijan su propia plataforma).
        monkeypatch.setattr(cli.sys, "platform", "linux")
        # «actualizar» es del docente: hace falta terminal y se confirma. No se sustituye
        # sys.stdout, para que capsys siga viendo la salida.
        monkeypatch.setattr(cli.terminal, "exigir_tty", lambda: None)
        monkeypatch.setattr("builtins.input", lambda _prompt="": "s")

        def run(cmd, **_k):
            ejecutadas.append(cmd)
            codigo = (
                1 if any(cmd[-1].startswith(f) or cmd[-1].endswith(f) for f in self.fallos) else 0
            )
            return type("R", (), {"returncode": codigo, "stdout": ""})()

        monkeypatch.setattr(cli.subprocess, "run", run)
        return ejecutadas

    def test_instala_el_wheel_de_la_ultima_release_y_reinstala_la_skill(self, ejecutadas):
        assert cli.main(["actualizar"]) == 0
        assert self.pedidas == [f"{cli.REPO_GIT}/releases/latest"]
        assert ejecutadas == [
            ["/bin/uv", "tool", "install", "--force", "--python", "3.13", f"tiza @ {WHEEL}"],
            ["/bin/tiza", "instalar-skill"],
        ]

    def test_sin_wheel_en_la_release_instala_el_zip(self, ejecutadas):
        self.fallos = {".whl"}
        assert cli.main(["actualizar"]) == 0
        assert [orden[-1] for orden in ejecutadas] == [
            f"tiza @ {WHEEL}",
            f"tiza @ {ZIP}",
            "instalar-skill",
        ]

    def test_conserva_la_ventana_si_estaba_instalada(self, ejecutadas, monkeypatch):
        monkeypatch.setattr(actualizacion, "tiene_ventana", lambda: True)
        assert cli.main(["actualizar"]) == 0
        assert ejecutadas[0][-1] == f"tiza[ventana] @ {WHEEL}"

    def test_en_linux_no_instala_la_ventana_si_no_estaba(self, ejecutadas):
        # En Linux la ventana trae Qt (cientos de MB): solo si se instaló a propósito.
        assert cli.main(["actualizar"]) == 0
        assert ejecutadas[0][-1] == f"tiza @ {WHEEL}"

    def test_en_macos_lleva_la_ventana_aunque_no_estuviera(self, ejecutadas, monkeypatch):
        monkeypatch.setattr(cli.sys, "platform", "darwin")
        assert cli.main(["actualizar"]) == 0
        assert ejecutadas[0][-1] == f"tiza[ventana] @ {WHEEL}"

    @pytest.fixture
    def lanzadas(self, monkeypatch):
        """Windows: lo que se lanzaría en otra consola (sin lanzar nada)."""
        lanzadas: list[tuple[list[str], dict]] = []
        monkeypatch.setattr(cli.sys, "platform", "win32")
        monkeypatch.setattr(cli.subprocess, "Popen", lambda orden, **k: lanzadas.append((orden, k)))
        return lanzadas

    def test_en_windows_instala_en_otra_consola_cuando_tiza_termina(
        self, ejecutadas, lanzadas, capsys
    ):
        # uv no puede borrar el python.exe ni el tiza.exe en marcha (os error 5).
        assert cli.main(["actualizar"]) == 0
        assert ejecutadas == []
        [(orden, opciones)] = lanzadas
        assert orden[:3] == ["powershell.exe", "-NoProfile", "-EncodedCommand"]
        assert opciones["creationflags"] == 0x10  # CREATE_NEW_CONSOLE
        entorno = opciones["env"]
        assert entorno["TIZA_ACT_PID"] == str(cli.os.getpid())
        assert entorno["TIZA_ACT_UV"] == "/bin/uv"
        assert entorno["TIZA_ACT_REF"] == "v0.10.0"
        assert entorno["TIZA_ACT_PYTHON"] == "3.13"
        assert entorno["TIZA_ACT_VENTANA"] == "1"
        assert entorno["TIZA_ACT_PAQUETES"].split("|") == [
            f"tiza[ventana] @ {WHEEL}",
            f"tiza @ {WHEEL}",
            f"tiza[ventana] @ {ZIP}",
            f"tiza @ {ZIP}",
        ]
        assert "otra ventana" in capsys.readouterr().out

    def test_en_windows_el_guion_es_fijo_y_espera_a_tiza(self, ejecutadas, lanzadas):
        # Los datos van por el entorno: nada de lo que varía entra en el código.
        assert cli.main(["actualizar"]) == 0
        guion = base64.b64decode(lanzadas[0][0][3]).decode("utf-16-le")
        assert guion == actualizacion.GUION_WINDOWS
        assert "Wait-Process -Id ([int]$env:TIZA_ACT_PID)" in guion
        assert guion.index("Wait-Process") < guion.index("Instalar-Paquete $uv $paquete")
        assert "instalar-skill" in guion and "Read-Host" in guion

    def test_en_windows_si_no_se_abre_la_consola_falla(self, ejecutadas, monkeypatch, capsys):
        monkeypatch.setattr(cli.sys, "platform", "win32")

        def sin_consola(*_a, **_k):
            raise OSError("no")

        monkeypatch.setattr(cli.subprocess, "Popen", sin_consola)
        assert cli.main(["actualizar"]) == 1
        assert ejecutadas == []
        assert "ACTUALIZACION_FALLIDA" in capsys.readouterr().err

    def test_si_la_ventana_no_se_instala_sigue_sin_ella(self, ejecutadas, monkeypatch, capsys):
        monkeypatch.setattr(cli.sys, "platform", "darwin")
        self.fallos = {"tiza[ventana]"}
        assert cli.main(["actualizar"]) == 0
        assert [orden[-1] for orden in ejecutadas][:2] == [
            f"tiza[ventana] @ {WHEEL}",
            f"tiza @ {WHEEL}",
        ]
        assert "No se pudo instalar la ventana de entrada" in capsys.readouterr().out

    def test_sin_terminal_no_hace_nada(self, monkeypatch, capsys):
        monkeypatch.delenv("TIZA_REF", raising=False)
        ordenes: list = []
        monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: ordenes.append(a))
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["actualizar"]) == 1
        assert ordenes == []
        assert "SIN_TTY" in capsys.readouterr().err

    def test_pide_confirmacion_con_la_version_y_si_dice_no_no_instala(
        self, ejecutadas, monkeypatch
    ):
        preguntas: list[str] = []
        monkeypatch.setattr("builtins.input", lambda prompt="": preguntas.append(prompt) or "n")
        assert cli.main(["actualizar"]) == 1
        assert ejecutadas == []
        assert "v0.10.0" in preguntas[0] and cli.REPO_GIT in preguntas[0]

    @pytest.mark.parametrize(
        "ref", ["-x", "a b", "a;b", "$(id)", "../x", "a/../b", "a@b", "x" * 101, "-"]
    )
    def test_tiza_ref_invalido_se_rechaza(self, ejecutadas, monkeypatch, capsys, ref):
        monkeypatch.setenv("TIZA_REF", ref)
        assert cli.main(["actualizar"]) == 1
        assert ejecutadas == []
        assert "REF_NO_VALIDA" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("ref", "origen"),
        [
            ("main", f"{cli.REPO_GIT}/archive/main.zip"),
            ("a" * 100, f"{cli.REPO_GIT}/archive/{'a' * 100}.zip"),
            ("v0.7.1", f"{cli.REPO_GIT}/releases/download/v0.7.1/tiza-0.7.1-py3-none-any.whl"),
            # Las ramas con «/» no tienen .zip en GitHub (solo para desarrollo): git.
            ("feature/x-1.2", f"git+{cli.REPO_GIT}@feature/x-1.2"),
        ],
    )
    def test_tiza_ref_elige_la_version_sin_consultar_github(
        self, ejecutadas, monkeypatch, ref, origen
    ):
        monkeypatch.setenv("TIZA_REF", ref)
        assert cli.main(["actualizar"]) == 0
        assert self.pedidas == []
        assert ejecutadas[0] == [
            "/bin/uv",
            "tool",
            "install",
            "--force",
            "--python",
            "3.13",
            f"tiza @ {origen}",
        ]

    def test_con_la_ultima_version_no_reinstala_nada(self, ejecutadas, monkeypatch, capsys):
        ultima_release(monkeypatch, "https://github.com/balejosg/tiza/releases/tag/v0.5.1")
        assert cli.main(["actualizar"]) == 0
        assert ejecutadas == []
        assert "Ya tienes la última versión (0.5.1)" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "destino",
        [
            None,
            "https://github.com/balejosg/tiza/releases",
            "https://github.com/balejosg/tiza/releases/tag/prueba",
            "https://otro.example/releases/tag/v9.9.9/x",
        ],
    )
    def test_si_no_se_sabe_la_version_falla_sin_instalar(
        self, ejecutadas, monkeypatch, capsys, destino
    ):
        ultima_release(monkeypatch, destino)
        assert cli.main(["actualizar"]) == 1
        assert ejecutadas == []
        assert "ACTUALIZACION_FALLIDA" in capsys.readouterr().err

    def test_sin_conexion_falla_sin_instalar(self, ejecutadas, monkeypatch, capsys):
        def sin_red(*_a, **_k):
            raise actualizacion.requests.ConnectionError("sin red")

        monkeypatch.setattr(actualizacion.requests, "head", sin_red)
        assert cli.main(["actualizar"]) == 1
        assert ejecutadas == []
        assert "ACTUALIZACION_FALLIDA" in capsys.readouterr().err

    def test_no_necesita_git(self, ejecutadas, monkeypatch):
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: None if nombre == "git" else "/x")
        assert cli.main(["actualizar"]) == 0
        assert not any("git" in orden[0] for orden in ejecutadas)

    def test_sin_uv_falla_con_codigo_claro(self, monkeypatch, capsys):
        monkeypatch.setattr(cli.terminal, "exigir_tty", lambda: None)
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: None)
        assert cli.main(["actualizar"]) == 1
        assert "UV_NO_ENCONTRADO" in capsys.readouterr().err

    def test_si_uv_falla_no_toca_la_skill(self, ejecutadas, capsys):
        self.fallos = {".whl", ".zip"}
        assert cli.main(["actualizar"]) == 1
        assert len(ejecutadas) == 2
        assert "ACTUALIZACION_FALLIDA" in capsys.readouterr().err


class TestVersionNueva:
    """La consulta de «tiza empezar»: nunca falla ni pregunta si no hay nada nuevo."""

    @pytest.fixture(autouse=True)
    def _real(self, monkeypatch):
        monkeypatch.setattr(cli, "_version_nueva", _VERSION_NUEVA)
        monkeypatch.delenv("TIZA_REF", raising=False)
        monkeypatch.setattr(cli, "__version__", "0.5.1")
        monkeypatch.setattr(actualizacion, "__version__", "0.5.1")
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: f"/bin/{nombre}")

    def test_hay_una_posterior(self, monkeypatch):
        ultima_release(monkeypatch)
        assert cli._version_nueva() == "v0.10.0"  # numérica: 0.10 > 0.5

    @pytest.mark.parametrize("etiqueta", ["v0.5.1", "v0.4.9"])
    def test_igual_o_anterior(self, monkeypatch, etiqueta):
        ultima_release(monkeypatch, f"https://github.com/balejosg/tiza/releases/tag/{etiqueta}")
        assert cli._version_nueva() is None

    def test_sin_conexion_no_pasa_nada(self, monkeypatch):
        def sin_red(*_a, **_k):
            raise actualizacion.requests.Timeout("tarda")

        monkeypatch.setattr(actualizacion.requests, "head", sin_red)
        assert cli._version_nueva() is None

    def test_con_tiza_ref_no_consulta(self, monkeypatch):
        monkeypatch.setenv("TIZA_REF", "main")
        monkeypatch.setattr(
            actualizacion, "ultima_etiqueta", lambda: pytest.fail("no debe consultar")
        )
        assert cli._version_nueva() is None

    def test_sin_uv_no_consulta(self, monkeypatch):
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: None)
        monkeypatch.setattr(
            actualizacion, "ultima_etiqueta", lambda: pytest.fail("no debe consultar")
        )
        assert cli._version_nueva() is None


def test_error_interno_explica_que_hacer(monkeypatch, capsys):
    def romper(_args):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "_despachar", romper)
    assert cli.main(["actualizar"]) == 1
    err = capsys.readouterr().err
    assert "ERROR [ERROR_INTERNO]" in err
    assert "Qué hacer: " in err


def test_avisar_error_interno_explica_que_hacer(capsys):
    sesion._error_interno(RuntimeError("boom"), terminal.PresenciaTerminal(), debug=False)
    err = capsys.readouterr().err
    assert "ERROR [ERROR_INTERNO]" in err
    assert "Qué hacer: " in err


def test_si_falla_la_escritura_del_informe_aun_explica(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".tiza").write_text("no soy un directorio", encoding="utf-8")
    cli._escribir(informe.crear("publicar", "error", [], [], ["SIN_SESION"]))
    salida = capsys.readouterr()
    assert "Qué hacer (SIN_SESION): " in salida.out
    assert "AVISO" in salida.err


TAREA = (
    '---\ntipo: tarea\nnombre: Problemas\nseccion: "Fracciones"\n'
    "apertura: 2026-10-01\nentrega: 2026-10-10\n---\n\nResuelve.\n"
)


def abrir_sesion_falsa(
    tmp_path,
    monkeypatch,
    respuestas,
    moodle=None,
    cursos=None,
    ampliar=(),
    comando="sesion",
    configurado=True,
    autoprueba_ok=True,
    extra=(),
):
    """Ejecuta un comando autenticado sin red: login falso y atención que termina al instante."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
    if configurado:
        configurar_aula(tmp_path, {"pruebas": 1234, "real": 5678} if cursos is None else cursos)
    salida = simular_terminal(monkeypatch)
    responder(monkeypatch, respuestas)
    moodle = moodle or MoodleFalso()
    monkeypatch.setattr(publicar, "autenticar", lambda url, usuario, password: moodle)
    atendidas: list = []
    monkeypatch.setattr(buzon, "atender", lambda *a, **k: atendidas.append(a) or False)
    respuestas_ampliar = iter(ampliar)
    monkeypatch.setattr(
        terminal,
        "preguntar_con_limite",
        lambda *a, **k: next(respuestas_ampliar, False),
    )
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setattr(cli, "_home", lambda: home)
    monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
    if autoprueba_ok:  # si es False, el test pone su propio doble de autoprueba
        monkeypatch.setattr(
            publicar, "autoprueba", lambda m, c: {"resultado": "ok", "pasos": [], "errores": []}
        )
    codigo = cli.main([comando, *extra])
    return codigo, salida.contenido(), atendidas


class TestSesionConNombres:
    def test_confirma_con_los_nombres(self, tmp_path, monkeypatch):
        codigo, salida, atendidas = abrir_sesion_falsa(tmp_path, monkeypatch, ["s"])
        assert codigo == 0
        assert "«Pruebas de Mates» (id 1234)" in salida
        assert "«Matemáticas 2ºB» (id 5678)" in salida
        assert len(atendidas) == 1

    def test_no_abre_si_el_docente_dice_que_no(self, tmp_path, monkeypatch):
        codigo, _salida, atendidas = abrir_sesion_falsa(tmp_path, monkeypatch, ["n"])
        assert codigo == 1
        assert atendidas == []
        assert "ABORTADO" in leer_informe(tmp_path)["errores"]

    def test_elige_cursos_que_faltan_y_los_guarda(self, tmp_path, monkeypatch):
        # pruebas: opción 2 (Pruebas de Mates); real: la lista ya no la incluye -> 1
        codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["2", "1", "s"], cursos={}
        )
        assert codigo == 0
        assert config.cargar_carpeta(tmp_path)["cursos"] == {"pruebas": 1234, "real": 5678}
        assert len(atendidas) == 1

    def test_sin_lista_de_cursos_pide_el_id(self, tmp_path, monkeypatch):
        class SinLista(MoodleFalso):
            def mis_cursos(self):
                raise publicar.ErrorPublicacion("ERROR_CURSOS")

        codigo, salida, _ = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["1234", "5678", "s"], moodle=SinLista(), cursos={}
        )
        assert codigo == 0
        assert "id 1234" in salida

    def test_avisa_si_el_curso_no_es_tuyo(self, tmp_path, monkeypatch):
        _codigo, salida, _ = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["n"], cursos={"pruebas": 1234, "real": 9999}
        )
        assert "No aparece entre tus cursos" in salida

    def test_nombre_de_curso_de_moodle_se_sanea(self, tmp_path, monkeypatch):
        moodle = MoodleFalso(
            cursos=[
                {"id": 1234, "nombre": "Prue\x1b[2Kbas"},
                {"id": 5678, "nombre": "Real\N{RIGHT-TO-LEFT OVERRIDE}"},
            ]
        )
        _codigo, salida, _ = abrir_sesion_falsa(tmp_path, monkeypatch, ["n"], moodle=moodle)
        assert "\x1b" not in salida and "\N{RIGHT-TO-LEFT OVERRIDE}" not in salida

    def test_los_nombres_de_curso_no_llegan_a_tiza(self, tmp_path, monkeypatch):
        abrir_sesion_falsa(tmp_path, monkeypatch, ["s"])
        for ruta in (tmp_path / ".tiza").rglob("*"):
            if ruta.is_file():
                texto = ruta.read_text(encoding="utf-8")
                assert "Matemáticas" not in texto and "Pruebas de Mates" not in texto


class TestAmpliarSesion:
    def test_ampliar_y_luego_cerrar(self, tmp_path, monkeypatch):
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s"], ampliar=[True, False]
        )
        assert codigo == 0
        assert len(atendidas) == 2
        assert "La sesión ha caducado; se cierra." in salida

    def test_sin_ampliar_cierra(self, tmp_path, monkeypatch):
        _codigo, _salida, atendidas = abrir_sesion_falsa(tmp_path, monkeypatch, ["s"])
        assert len(atendidas) == 1

    def test_ampliacion_no_supera_el_maximo(self, monkeypatch):
        apertura = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)
        monkeypatch.setattr(terminal, "preguntar_con_limite", lambda *a, **k: True)
        casi = apertura + timedelta(minutes=sesion.MAX_MINUTOS - 10)
        assert sesion._ofrecer_ampliacion(
            apertura, casi, terminal.PresenciaTerminal(), ahora=lambda: casi
        ) == apertura + timedelta(minutes=sesion.MAX_MINUTOS)

    def test_ampliacion_cuenta_desde_la_caducidad(self, monkeypatch):
        apertura = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)
        caduca = apertura + timedelta(minutes=60)
        monkeypatch.setattr(terminal, "preguntar_con_limite", lambda *a, **k: True)
        assert sesion._ofrecer_ampliacion(
            apertura, caduca, terminal.PresenciaTerminal(), ahora=lambda: apertura
        ) == caduca + timedelta(minutes=sesion.AMPLIACION_MINUTOS)

    def test_al_maximo_no_pregunta(self, monkeypatch, capsys):
        apertura = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)

        def no_preguntar(*a, **k):
            raise AssertionError("no debe preguntar al llegar al máximo")

        monkeypatch.setattr(terminal, "preguntar_con_limite", no_preguntar)
        fin = apertura + timedelta(minutes=sesion.MAX_MINUTOS)
        assert (
            sesion._ofrecer_ampliacion(
                apertura, fin, terminal.PresenciaTerminal(), ahora=lambda: fin
            )
            is None
        )
        assert "máximo" in capsys.readouterr().out

    def test_aviso_previo_una_sola_vez(self, monkeypatch, capsys):
        class Sesion:
            caduca = datetime.now(UTC) + timedelta(minutes=3)

        avisar = sesion._aviso_previo(Sesion(), terminal.PresenciaTerminal())
        avisar()
        avisar()
        assert capsys.readouterr().out.count("Quedan menos de") == 1

    def test_el_cupo_se_conserva_al_ampliar(self, tmp_path, monkeypatch):
        # procesar (y con él cupo_sesion y verificados_sesion) es el mismo objeto
        # en todas las vueltas, y cada vuelta caduca más tarde que la anterior.
        _codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s"], ampliar=[True, False]
        )
        # atendidas guarda los argumentos posicionales: (dir_tiza, procesar, caduca)
        assert atendidas[0][1] is atendidas[1][1]
        assert atendidas[1][2] > atendidas[0][2]


class TestAislar:
    def preparar(self, tmp_path, monkeypatch, ajustes=None):
        home = tmp_path / "home"
        (home / ".claude").mkdir(parents=True)
        if ajustes is not None:
            (home / ".claude" / "settings.json").write_text(json.dumps(ajustes), encoding="utf-8")
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        monkeypatch.chdir(tmp_path)
        return home

    def test_revisar_falla_si_falta(self, tmp_path, monkeypatch, capsys):
        self.preparar(tmp_path, monkeypatch)
        assert cli.main(["revisar"]) == 1
        salida = capsys.readouterr().out
        assert "[FALTA] Claude Code: sandbox activado" in salida
        assert "tiza aislar" in salida

    def test_revisar_no_muestra_secretos(self, tmp_path, monkeypatch, capsys):
        self.preparar(tmp_path, monkeypatch, {"env": {"ANTHROPIC_API_KEY": "sk-secreta"}})
        cli.main(["revisar"])
        assert "sk-secreta" not in capsys.readouterr().out

    def test_aislar_sin_tty_no_toca_nada(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch, {"a": 1})
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["aislar"]) == 1
        assert json.loads((home / ".claude" / "settings.json").read_text("utf-8")) == {"a": 1}

    def test_aislar_con_no_no_toca_nada(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch, {"a": 1})
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["n"])
        assert cli.main(["aislar", "--global"]) == 1
        assert json.loads((home / ".claude" / "settings.json").read_text("utf-8")) == {"a": 1}

    def test_aislar_escribe_con_copia_y_luego_revisar_pasa(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch, {"env": {"ANTHROPIC_API_KEY": "sk-secreta"}})
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0
        datos = json.loads((home / ".claude" / "settings.json").read_text("utf-8"))
        assert datos["env"] == {"ANTHROPIC_API_KEY": "sk-secreta"}
        assert datos["sandbox"]["enabled"] is True
        assert list((home / ".claude").glob("settings.json.antes-de-tiza-*"))
        assert cli.main(["revisar"]) == 0

    def test_aislar_sin_cambios_no_escribe(self, tmp_path, monkeypatch):
        from tiza import aislamiento

        completo, _ = aislamiento.fusionar_claude({}, "Linux")
        home = self.preparar(tmp_path, monkeypatch, completo)
        simular_terminal(monkeypatch)
        responder(monkeypatch, [])  # no debe preguntar
        assert cli.main(["aislar", "--global"]) == 0
        assert not list((home / ".claude").glob("*.antes-de-tiza-*"))

    def test_aislar_ajustes_rotos_no_los_toca(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch)
        (home / ".claude" / "settings.json").write_text("{roto", encoding="utf-8")
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 1
        assert (home / ".claude" / "settings.json").read_text("utf-8") == "{roto"

    def preparar_codex(self, tmp_path, monkeypatch, texto=""):
        home = tmp_path / "home"
        (home / ".codex").mkdir(parents=True)
        (home / ".codex" / "config.toml").write_text(texto, encoding="utf-8")
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        monkeypatch.chdir(tmp_path)
        return home

    def test_aislar_completa_codex_y_no_edita_opencode(self, tmp_path, monkeypatch):
        home = self.preparar_codex(tmp_path, monkeypatch, '# mi config\nmodel = "gpt"\n')
        carpeta = home / ".config" / "opencode"
        carpeta.mkdir(parents=True)
        original = aislamiento.contenido_opencode("Linux")
        (carpeta / "opencode.json").write_text(original, encoding="utf-8")
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0
        texto = (home / ".codex" / "config.toml").read_text("utf-8")
        assert 'sandbox_mode = "workspace-write"' in texto
        assert "# mi config" in texto
        assert (carpeta / "opencode.json").read_text("utf-8") == original
        assert not (carpeta / "opencode.jsonc").exists()

    def test_aislar_global_crea_opencode_si_no_existe(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch)
        (home / ".config" / "opencode").mkdir(parents=True)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0
        assert (home / ".config" / "opencode" / "opencode.jsonc").is_file()
        assert cli.main(["revisar"]) == 0

    def test_aislar_global_avisa_si_opencode_existente_falla(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch)
        carpeta = home / ".config" / "opencode"
        carpeta.mkdir(parents=True)
        existente = carpeta / "opencode.json"
        existente.write_text("{}", encoding="utf-8")
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 1
        assert existente.read_text("utf-8") == "{}"
        assert not (carpeta / "opencode.jsonc").exists()
        assert "añade a mano" in salida.contenido()

    def test_aislar_codex_ilegible_no_lo_toca(self, tmp_path, monkeypatch, capsys):
        home = self.preparar_codex(tmp_path, monkeypatch)
        original = b"\xff\xfe\x00roto"
        (home / ".codex" / "config.toml").write_bytes(original)
        simular_terminal(monkeypatch)
        assert cli.main(["aislar", "--global"]) == 1
        assert (home / ".codex" / "config.toml").read_bytes() == original
        assert "AJUSTES_ILEGIBLES" in capsys.readouterr().err

    def test_aislar_claude_no_regular_no_lo_toca(self, tmp_path, monkeypatch, capsys):
        home = tmp_path / "home"
        (home / ".claude" / "settings.json").mkdir(parents=True)
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch)
        assert cli.main(["aislar", "--global"]) == 1
        assert (home / ".claude" / "settings.json").is_dir()
        assert "AJUSTES_ILEGIBLES" in capsys.readouterr().err

    def preparar_proyecto(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        (home / ".claude").mkdir(parents=True)
        (home / ".codex").mkdir()
        carpeta = tmp_path / "asignatura"
        carpeta.mkdir()
        (carpeta / "pagina.md").write_text(PAGINA, encoding="utf-8")
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        monkeypatch.chdir(carpeta)
        return home, carpeta

    def test_aislar_anade_el_servidor_configurado(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch)
        configurar_aula(tmp_path / "otra", {"real": 5678})
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0
        datos = json.loads((home / ".claude" / "settings.json").read_text("utf-8"))
        assert "aula.ejemplo.org" in datos["sandbox"]["network"]["deniedDomains"]
        assert "WebFetch(domain:aula.ejemplo.org)" in datos["permissions"]["deny"]
        assert cli.main(["revisar"]) == 0

    def test_aislar_por_defecto_solo_la_carpeta(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 0
        proyecto = json.loads((carpeta / ".claude" / "settings.json").read_text("utf-8"))
        assert proyecto["sandbox"]["enabled"] is True
        codex = (carpeta / ".codex" / "config.toml").read_text("utf-8")
        assert 'sandbox_mode = "workspace-write"' in codex
        assert not (home / ".claude" / "settings.json").exists()
        global_codex = tomllib.loads((home / ".codex" / "config.toml").read_text("utf-8"))
        assert "sandbox_mode" not in global_codex
        assert global_codex["projects"][str(carpeta.resolve())]["trust_level"] == "trusted"
        assert cli.main(["revisar"]) == 0

    def test_aislar_global_en_windows_no_toca_claude_y_avisa(self, tmp_path, monkeypatch):
        home = self.preparar(tmp_path, monkeypatch, {"a": 1})
        monkeypatch.setattr(cli, "_sistema", lambda: "Windows")
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, [])  # no debe preguntar: no hay nada que escribir
        cli.main(["aislar", "--global"])
        assert json.loads((home / ".claude" / "settings.json").read_text("utf-8")) == {"a": 1}
        assert not list((home / ".claude").glob("*.antes-de-tiza-*"))
        assert "En Windows, Claude Code se aísla por carpeta" in salida.contenido()
        assert "«tiza aislar»" in salida.contenido()

    def test_aislar_carpeta_en_windows_escribe_el_perfil_sin_sandbox(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        monkeypatch.setattr(cli, "_sistema", lambda: "Windows")
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 0
        proyecto = json.loads((carpeta / ".claude" / "settings.json").read_text("utf-8"))
        assert "sandbox" not in proyecto
        assert proyecto["permissions"]["defaultMode"] == "dontAsk"
        assert proyecto["permissions"]["blockReadsOutsideWorkingDirectories"] is True
        assert "PowerShell(tiza publicar *)" in proyecto["permissions"]["allow"]
        assert "Edit(/tiza.toml)" in proyecto["permissions"]["deny"]
        assert not (home / ".claude" / "settings.json").exists()
        assert cli.main(["revisar"]) == 0

    def test_aislar_carpeta_en_windows_quita_los_comandos_de_mas(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        monkeypatch.setattr(cli, "_sistema", lambda: "Windows")
        (carpeta / ".claude").mkdir()
        local = carpeta / ".claude" / "settings.local.json"
        local.write_text(
            json.dumps({"permissions": {"allow": ["PowerShell(tiza sesion *)", "WebSearch"]}}),
            encoding="utf-8",
        )
        (home / ".claude" / "settings.json").write_text(
            json.dumps({"permissions": {"allow": ["Bash(curl *)"]}}), encoding="utf-8"
        )
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        cli.main(["aislar"])
        assert json.loads(local.read_text("utf-8")) == {"permissions": {"allow": ["WebSearch"]}}
        texto = salida.contenido()
        assert "dejar de permitir PowerShell(tiza sesion *)" in texto
        # El global no se toca en Windows: se dice qué quitar a mano.
        global_ = json.loads((home / ".claude" / "settings.json").read_text("utf-8"))
        assert global_["permissions"]["allow"] == ["Bash(curl *)"]
        assert "Quita a mano" in texto and "Bash(curl *)" in texto

    def test_aislar_crea_opencode_si_no_existe(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        (home / ".config" / "opencode").mkdir(parents=True)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 0
        creada = carpeta / "opencode.jsonc"
        assert creada.is_file()
        datos = json.loads(creada.read_text("utf-8"))
        assert any(
            r.get("action") == "webfetch" and r.get("effect") == "deny"
            for r in datos["permissions"]
        )
        assert cli.main(["revisar"]) == 0

    def test_aislar_no_toca_opencode_existente(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        (home / ".config" / "opencode").mkdir(parents=True)
        existente = carpeta / "opencode.json"
        existente.write_text('{"permissions": []}', encoding="utf-8")
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 1
        assert existente.read_text("utf-8") == '{"permissions": []}'
        assert not (carpeta / "opencode.jsonc").exists()
        assert "añade a mano" in salida.contenido()
        assert "copia a mano las reglas" in salida.contenido()

    def test_aislar_avisa_si_opencode_ilegible(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        (home / ".config" / "opencode").mkdir(parents=True)
        existente = carpeta / "opencode.json"
        existente.write_text("{roto", encoding="utf-8")
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 0
        assert existente.read_text("utf-8") == "{roto"
        assert "añade a mano" in salida.contenido()

    def test_aislar_carpeta_que_no_parece_asignatura_pregunta(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        (home / ".claude").mkdir(parents=True)
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["n"])
        assert cli.main(["aislar"]) == 1
        assert not (tmp_path / ".claude").exists()

    def test_aislar_con_copilot_solo_imprime_la_receta(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        (home / ".copilot").mkdir(parents=True)
        carpeta = tmp_path / "asignatura"
        carpeta.mkdir()
        (carpeta / "pagina.md").write_text(PAGINA, encoding="utf-8")
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        monkeypatch.chdir(carpeta)
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, [])  # no debe preguntar
        assert cli.main(["aislar"]) == 0
        texto = salida.contenido()
        assert "Ajustes › Proyectos › Sandbox" in texto
        assert str(home / ".config" / "google-chrome") in texto
        assert not (home / ".copilot" / "settings.json").exists()

    def test_revisar_avisa_si_solo_global(self, tmp_path, monkeypatch):
        self.preparar(tmp_path, monkeypatch)
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0
        assert cli.main(["revisar"]) == 0
        assert "todos tus proyectos" in salida.contenido()

    def test_aislar_en_la_carpeta_personal_se_rechaza(self, tmp_path, monkeypatch, capsys):
        home = tmp_path / "home"
        (home / ".claude").mkdir(parents=True)
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.chdir(home)
        simular_terminal(monkeypatch)
        responder(monkeypatch, [])
        assert cli.main(["aislar"]) == 1
        assert not (home / ".claude" / "settings.json").exists()
        assert not (home / ".codex").exists()
        assert "CARPETA_NO_VALIDA" in capsys.readouterr().err

    def test_aislar_error_no_deja_escrituras_a_medias(self, tmp_path, monkeypatch, capsys):
        _home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        (carpeta / ".claude").mkdir()
        (carpeta / ".claude" / "settings.json").mkdir()
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar"]) == 1
        assert not (carpeta / ".codex").exists()
        assert "AJUSTES_ILEGIBLES" in capsys.readouterr().err

    def test_aislar_proyecto_cancelado_no_escribe(self, tmp_path, monkeypatch):
        home, carpeta = self.preparar_proyecto(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["n"])
        assert cli.main(["aislar"]) == 1
        assert not (carpeta / ".claude" / "settings.json").exists()
        assert not (carpeta / ".codex").exists()
        assert not (home / ".codex" / "config.toml").exists()

    def test_aislar_global_no_pregunta_por_la_carpeta(self, tmp_path, monkeypatch):
        self.preparar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["aislar", "--global"]) == 0


class TestAutopruebaRegistra:
    def test_autoprueba_ok_registra(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr(publicar, "autenticar", lambda *a: MoodleFalso())
        monkeypatch.setattr(
            publicar,
            "autoprueba",
            lambda moodle, curso: {"resultado": "ok", "pasos": [], "errores": []},
        )
        assert cli.main(["autoprueba"]) == 0
        from datetime import date

        from tiza import __version__

        assert config.necesita_autoprueba(1234, date.today(), __version__) is False


class TestSinCursoDePruebasCli:
    def preparar_solo_real(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch, {"real": 5678})
        return simular_terminal(monkeypatch)

    def test_autoprueba_sin_curso_de_pruebas(self, tmp_path, monkeypatch):
        salida = self.preparar_solo_real(tmp_path, monkeypatch)
        assert cli.main(["autoprueba"]) == 1
        assert "SIN_CURSO_PRUEBAS" in leer_informe(tmp_path)["errores"]
        assert "Qué hacer (SIN_CURSO_PRUEBAS)" in salida.contenido()

    def test_publicar_en_pruebas_sin_curso(self, tmp_path, monkeypatch):
        salida = self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
        assert "SIN_CURSO_PRUEBAS" in leer_informe(tmp_path)["errores"]
        assert "Servidor" not in salida.contenido()  # ni siquiera pide la contraseña

    def test_estructura_directa_solo_con_el_curso_real(self, tmp_path, monkeypatch):
        self.preparar_solo_real(tmp_path, monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["estructura"]) == 0
        datos = json.loads((tmp_path / ".tiza" / "estructura.json").read_text(encoding="utf-8"))
        assert set(datos["cursos"]) == {"real"}
        assert datos["cursos"]["real"][0]["secciones"][0]["numero"] == 3

    def test_estructura_directa_con_cambios_dice_que_pagina_no_retocaste(
        self, tmp_path, monkeypatch
    ):
        self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["estructura", "--cambios", "pagina.md"]) == 0
        informe = leer_informe(tmp_path)
        assert [(f["nombre"], f["accion"]) for f in informe["ficheros"]] == [
            ("pagina.md", "sin_registro")
        ]
        assert (tmp_path / ".tiza" / "estructura.json").is_file()

    def test_estructura_directa_con_cambios_y_fichero_invalido_no_entra_al_aula(
        self, tmp_path, monkeypatch
    ):
        self.preparar_solo_real(tmp_path, monkeypatch)
        (tmp_path / "mal.md").write_text("---\ntipo: nada\n---\n\nx\n", encoding="utf-8")
        llamadas: list = []
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: llamadas.append(a))
        assert cli.main(["estructura", "--cambios", "mal.md"]) == 1
        assert len(leer_informe(tmp_path)["errores"]) == 1
        assert llamadas == []

    @pytest.mark.parametrize("visibilidad", [[], ["--visible"]])
    def test_publicar_directo_en_real_sin_pruebas_exige_oculto(
        self, tmp_path, monkeypatch, visibilidad
    ):
        auto = self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        llamadas: list = []
        monkeypatch.setattr(
            "tiza.publicar.autenticar", lambda *a, **k: llamadas.append(a) or MoodleFalso()
        )
        assert cli.main(["publicar", "pagina.md", "--en", "real", *visibilidad]) == 1
        informe = leer_informe(tmp_path)
        assert "SOLO_OCULTO_SIN_PRUEBAS" in informe["errores"]
        assert llamadas == []
        assert "Servidor" not in auto.contenido()  # no llega a pedir la contraseña

    def test_publicar_directo_en_real_sin_pruebas_oculto(self, tmp_path, monkeypatch):
        salida = self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        responder(monkeypatch, ["s", "s"])  # destino y resumen corto
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: MoodleFalso())
        assert cli.main(["publicar", "pagina.md", "--en", "real", "--oculto"]) == 0
        informe = leer_informe(tmp_path)
        assert informe["resultado"] == "ok"
        assert informe["ficheros"][0]["oculto"] is True
        texto = salida.contenido()
        assert "Sin curso de pruebas: se publicará solo en oculto." in texto
        assert "Se va a publicar en el curso REAL" in texto
        assert "Página «Repaso»" in texto

    def test_publicar_directo_rechaza_el_destino_sin_pedir_password(self, tmp_path, monkeypatch):
        auto = self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        responder(monkeypatch, ["n"])  # primer [s/N]: curso de destino

        def no_password():
            raise AssertionError("no se debe pedir la contraseña si cancela el destino")

        monkeypatch.setattr(terminal, "pedir_password", no_password)
        llamadas: list = []
        monkeypatch.setattr(
            "tiza.publicar.autenticar", lambda *a, **k: llamadas.append(a) or MoodleFalso()
        )
        assert cli.main(["publicar", "pagina.md", "--en", "real", "--oculto"]) == 1
        assert "ABORTADO" in leer_informe(tmp_path)["errores"]
        assert llamadas == []
        assert "Sin curso de pruebas: no habrá verificación previa" in auto.contenido()

    def test_publicar_directo_rechaza_el_resumen_y_no_publica(self, tmp_path, monkeypatch):
        self.preparar_solo_real(tmp_path, monkeypatch)
        escribir_pagina(tmp_path)
        responder(monkeypatch, ["s", "n"])  # destino sí, resumen corto no
        moodle = MoodleFalso()
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        assert cli.main(["publicar", "pagina.md", "--en", "real", "--oculto"]) == 1
        assert "ABORTADO" in leer_informe(tmp_path)["errores"]
        assert not any(llamada[0] == "crear" for llamada in moodle.llamadas)


class TestEmpezar:
    def test_abre_lee_estructura_y_atiende(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        # cursos "s", autoprueba "n"
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "n"], comando="empezar"
        )
        assert codigo == 0
        assert len(atendidas) == 1
        assert (tmp_path / ".tiza" / "estructura.json").is_file()

    def test_primera_vez_configura(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)

        class RespuestaFalsa:
            url = "https://aula.ejemplo.org/centro/"
            status_code = 200

        monkeypatch.setattr(config.requests, "get", lambda *a, **k: RespuestaFalsa())
        respuestas = [
            "https://aula.ejemplo.org",
            "profe",
            "2",
            "1",  # elegir pruebas y real
            "s",  # confirmar cursos
            "n",  # autoprueba
        ]
        codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, respuestas, comando="empezar", configurado=False
        )
        assert codigo == 0 and len(atendidas) == 1
        assert (tmp_path / "prefs" / "config.json").is_file()
        assert config.cargar_carpeta(tmp_path)["cursos"] == {"pruebas": 1234, "real": 5678}

    @pytest.mark.parametrize("nombre", ["tema.md", "tema.html", "tema.htm", "TEMA.HTML"])
    def test_una_carpeta_con_contenido_parece_asignatura(self, tmp_path, nombre):
        assert cli._parece_asignatura(tmp_path) is False
        (tmp_path / nombre).write_text("x", encoding="utf-8")
        assert cli._parece_asignatura(tmp_path) is True

    def test_carpeta_que_no_parece_asignatura_pregunta(self, tmp_path, monkeypatch):
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["n"], comando="empezar", cursos={}
        )
        assert codigo == 1 and atendidas == []
        assert "no parece la carpeta de una asignatura" in salida

    def test_falta_aislamiento_y_dice_que_no(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        (tmp_path / "home" / ".claude").mkdir(parents=True)
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["n", "n"], comando="empezar"
        )
        assert codigo == 1 and atendidas == []
        assert "[FALTA]" in salida and "no está aislada" in salida

    def test_con_version_nueva_ofrece_actualizar_y_si_dice_no_sigue(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        monkeypatch.setattr(cli, "_version_nueva", lambda: "v9.0.0")
        instaladas: list = []
        monkeypatch.setattr(cli, "_instalar_version", lambda *a: instaladas.append(a) or True)
        # actualizar: "n"; cursos: "s"; autoprueba: "n"
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["n", "s", "n"], comando="empezar"
        )
        assert codigo == 0 and len(atendidas) == 1
        assert instaladas == []
        assert "Hay una versión nueva de tiza: 9.0.0" in salida

    def test_con_version_nueva_actualiza_y_pide_volver_a_abrir(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        monkeypatch.setattr(cli, "_version_nueva", lambda: "v9.0.0")
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: f"/bin/{nombre}")
        instaladas: list = []
        monkeypatch.setattr(cli, "_instalar_version", lambda *a: instaladas.append(a) or True)
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s"], comando="empezar"
        )
        # La sesión no se abre con el código viejo: se responde SESION_DESACTUALIZADA si no.
        assert codigo == 0 and atendidas == []
        assert instaladas == [("/bin/uv", "v9.0.0")]
        assert "Vuelve a abrir la sesión" in salida
        assert ("otra ventana" in salida) == (sys.platform == "win32")

    def test_si_la_actualizacion_falla_sigue_con_la_que_tiene(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        monkeypatch.setattr(cli, "_version_nueva", lambda: "v9.0.0")
        monkeypatch.setattr(cli.shutil, "which", lambda nombre: f"/bin/{nombre}")
        monkeypatch.setattr(cli, "_instalar_version", lambda *a: False)
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "s", "n"], comando="empezar"
        )
        assert codigo == 0 and len(atendidas) == 1
        assert "Se sigue con la versión que tienes" in salida

    def test_empezar_ofrece_aislar_y_lo_aplica(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        (tmp_path / "home" / ".claude").mkdir(parents=True)
        # aplicar: "s"; confirmar cambios: "s"; cursos: "s"; autoprueba: "n"
        codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "s", "s", "n"], comando="empezar"
        )
        assert codigo == 0 and len(atendidas) == 1
        assert (tmp_path / ".claude" / "settings.json").is_file()

    def test_aislar_carpeta_en_descargas_queda_aislada(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        (home / ".claude").mkdir(parents=True)
        carpeta = home / "Descargas" / "IABach"
        carpeta.mkdir(parents=True)
        monkeypatch.setattr(cli, "_home", lambda: home)
        monkeypatch.setattr(cli, "_sistema", lambda: "Linux")
        monkeypatch.setattr(config, "directorio_global", lambda: tmp_path / "prefs")
        plan = aislamiento.planear_carpeta(carpeta, home, "Linux", "aula.ejemplo.org")
        aislamiento.aplicar(plan)
        ajustes = json.loads((carpeta / ".claude" / "settings.json").read_text(encoding="utf-8"))
        assert ajustes["sandbox"]["filesystem"]["allowRead"] == [str(carpeta.resolve())]

    def test_autoprueba_fallida_no_abre(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        monkeypatch.setattr(
            publicar,
            "autoprueba",
            lambda m, c: {"resultado": "error", "pasos": [], "errores": ["ERROR_CREACION"]},
        )
        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "s"], comando="empezar", autoprueba_ok=False
        )
        assert codigo == 1 and atendidas == []
        assert "Qué hacer (ERROR_CREACION)" in salida

    def test_autoprueba_ok_no_se_vuelve_a_ofrecer(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)
        abrir_sesion_falsa(tmp_path, monkeypatch, ["s", "s"], comando="empezar")
        # Segunda vez: solo se confirman los cursos; si preguntara por la
        # autoprueba, responder() se quedaría sin respuestas y fallaría.
        codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s"], comando="empezar"
        )
        assert codigo == 0 and len(atendidas) == 1

    def test_estructura_fallida_no_impide_la_sesion(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)

        class SinEstructura(MoodleFalso):
            def estructura(self, curso_id):
                raise publicar.ErrorPublicacion("ERROR_ESTRUCTURA")

        codigo, salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "n"], comando="empezar", moodle=SinEstructura()
        )
        assert codigo == 0 and len(atendidas) == 1
        assert "ERROR_ESTRUCTURA" in salida

    def test_estructura_caducada_cierra(self, tmp_path, monkeypatch):
        escribir_pagina(tmp_path)

        class Caducada(MoodleFalso):
            def estructura(self, curso_id):
                raise publicar.ErrorPublicacion("SESION_CADUCADA")

        codigo, _salida, atendidas = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s", "n"], comando="empezar", moodle=Caducada()
        )
        assert codigo == 1 and atendidas == []


class TestUnaSolaSesionCli:
    def test_segunda_sesion_no_pide_la_contrasena(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        buzon.crear_sesion(tmp_path / ".tiza", datetime.now(UTC) + timedelta(minutes=5))

        def no_password():
            raise AssertionError("no se debe pedir la contraseña")

        monkeypatch.setattr(terminal, "pedir_password", no_password)
        assert cli.main(["sesion"]) == 1
        assert "SESION_YA_ABIERTA" in leer_informe(tmp_path)["errores"]

    def test_reserva_ocupada_al_abrir_no_atiende(self, tmp_path, monkeypatch):
        carpeta = buzon.carpeta_buzon(tmp_path / ".tiza")
        carpeta.mkdir(parents=True)
        (carpeta / buzon.RESERVA).write_text("1\n", encoding="utf-8")
        codigo, _salida, atendidas = abrir_sesion_falsa(tmp_path, monkeypatch, ["s"])
        assert codigo == 1
        assert atendidas == []
        assert "SESION_YA_ABIERTA" in leer_informe(tmp_path)["errores"]


class TestAutopruebaConElDoble:
    def test_autoprueba_completa_desde_la_cli(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        monkeypatch.setattr(publicar, "autenticar", lambda *a: MoodleFalso())
        assert cli.main(["autoprueba"]) == 0
        codigos = [paso["codigo"] for paso in leer_informe(tmp_path)["pasos"]]
        assert codigos[0] == "LOGIN"
        assert "VERIFICAR_FECHAS" in codigos
        assert "LIMPIAR" in codigos


class TestVisibilidadCli:
    def test_oculto_y_visible_viajan_en_la_peticion(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        enviadas: list = []
        monkeypatch.setattr(
            buzon,
            "enviar",
            lambda dir_tiza, peticion, *a, **k: enviadas.append(peticion) or informe_ok(),
        )
        cli.main(["publicar", "pagina.md", "--en", "pruebas", "--oculto"])
        cli.main(["publicar", "pagina.md", "--en", "pruebas", "--visible"])
        assert [peticion["visible"] for peticion in enviadas] == [False, True]

    def test_visible_y_oculto_son_incompatibles(self):
        with pytest.raises(SystemExit) as exc:
            cli.main(["publicar", "pagina.md", "--en", "pruebas", "--visible", "--oculto"])
        assert exc.value.code == 2


def test_ctrl_c_no_muestra_traza(monkeypatch, capsys):
    def interrumpir(_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_despachar", interrumpir)
    assert cli.main(["comprobar", "x.md"]) == 130
    err = capsys.readouterr().err
    assert "Operación cancelada." in err
    assert "Traceback" not in err


def test_version_de_la_cli(capsys):
    from tiza import __version__

    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"tiza {__version__}"


def test_la_version_sale_de_pyproject():
    import tomllib

    from tiza import __version__

    raiz = Path(__file__).resolve().parents[1]
    datos = tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))
    assert __version__ == datos["project"]["version"]


def test_publicar_con_sesion_incompatible_lo_explica(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    escribir_pagina(tmp_path)
    simular_terminal(monkeypatch, interactiva=False)
    monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: False)
    monkeypatch.setattr(buzon, "sesion_incompatible", lambda *a, **k: "9.0.0")
    assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 1
    assert "SESION_INCOMPATIBLE" in leer_informe(tmp_path)["errores"]


class TestSoloFechasEnCli:
    def test_solo_fechas_con_oculto_se_rechaza_sin_tocar_nada(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        assert cli.main(["publicar", "pagina.md", "--en", "real", "--solo-fechas", "--oculto"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["PETICION_INVALIDA"]

    def test_con_sesion_el_flag_viaja_en_la_peticion(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturadas: list = []
        monkeypatch.setattr(
            cli,
            "_responder_buzon",
            lambda comando, peticion, dir_tiza, **k: capturadas.append(peticion) or 0,
        )
        assert cli.main(["publicar", "pagina.md", "--en", "real", "--solo-fechas"]) == 0
        [peticion] = capturadas
        assert peticion["solo_fechas"] is True and peticion["visible"] is None

    def test_directo_en_real_lee_el_aula_y_pide_confirmacion_antes_de_cambiar(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "tarea.md").write_text(TAREA, encoding="utf-8")
        configurar(tmp_path, monkeypatch)
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])
        moodle = MoodleFalso(
            secciones=[
                {
                    "numero": 3,
                    "nombre": "Fracciones",
                    "id": 30,
                    "modulos": [{"cmid": 55, "nombre": "Problemas", "tipo": "tarea"}],
                }
            ]
        )
        moodle.formularios[55] = {"name": "Problemas", "visible": "1"}
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        assert cli.main(["publicar", "tarea.md", "--en", "real", "--solo-fechas"]) == 0
        assert moodle.leer_modulo(55)["fechas"]["duedate"] == (2026, 10, 10, 23, 59)
        mostrado = "".join(salida.texto)
        assert "cambiar solo las fechas" in mostrado
        assert "entrega antes sin fecha → ahora 10/10/2026 23:59" in mostrado
        assert not any(llamada[0] in ("crear", "subir") for llamada in moodle.llamadas)


class TestVariosCursosRealesCli:
    CURSOS = {"pruebas": 1234, "real": [101, 102]}

    def preparar(self, tmp_path, monkeypatch, cursos=None):
        monkeypatch.chdir(tmp_path)
        escribir_pagina(tmp_path)
        configurar(tmp_path, monkeypatch, cursos or self.CURSOS)
        doc = contenido.cargar(tmp_path / "pagina.md")
        estado.guardar_verificado(
            tmp_path / ".tiza", contenido.hash_documento(doc), "pagina.md", 100
        )
        simular_terminal(monkeypatch)
        moodle = MoodleFalso(
            secciones_por_curso={
                101: [{"numero": 3, "nombre": "Tema 3", "id": 30, "modulos": []}],
                102: [{"numero": 3, "nombre": "Tema 3", "id": 31, "modulos": []}],
            }
        )
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        return moodle

    def test_publicar_directo_confirma_cada_curso_y_publica_en_todos(self, tmp_path, monkeypatch):
        moodle = self.preparar(tmp_path, monkeypatch)
        responder(monkeypatch, ["s", "s", "s", "s"])  # destino y resumen de cada curso
        assert cli.main(["publicar", "pagina.md", "--en", "real"]) == 0
        informe = leer_informe(tmp_path)
        assert informe["curso"] is None
        assert [f["curso"] for f in informe["ficheros"]] == [101, 102]
        assert [ll[1] for ll in moodle.llamadas if ll[0] == "crear"] == [101, 102]

    def test_decir_que_no_a_un_curso_publica_en_el_otro(self, tmp_path, monkeypatch):
        moodle = self.preparar(tmp_path, monkeypatch)
        responder(monkeypatch, ["n", "s", "s"])  # no al destino del primero; el segundo, sí
        assert cli.main(["publicar", "pagina.md", "--en", "real"]) == 0
        informe = leer_informe(tmp_path)
        assert [f["curso"] for f in informe["ficheros"]] == [102]
        assert {"codigo": "CURSO_OMITIDO", "resultado": "ok", "detalle": "101"} in informe["pasos"]
        assert [ll[1] for ll in moodle.llamadas if ll[0] == "crear"] == [102]

    def test_decir_que_no_a_todos_no_pide_password_y_aborta(self, tmp_path, monkeypatch):
        moodle = self.preparar(tmp_path, monkeypatch)
        responder(monkeypatch, ["n", "n"])
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["publicar", "pagina.md", "--en", "real"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["ABORTADO"]
        assert not any(ll[0] == "crear" for ll in moodle.llamadas)

    def test_pruebas_sigue_siendo_un_curso(self, tmp_path, monkeypatch):
        self.preparar(tmp_path, monkeypatch)
        responder(monkeypatch, ["s"])
        assert cli.main(["publicar", "pagina.md", "--en", "pruebas"]) == 0
        assert leer_informe(tmp_path)["curso"] == 1234

    def test_estructura_directa_confirma_todos_los_cursos(self, tmp_path, monkeypatch):
        self.preparar(tmp_path, monkeypatch)
        responder(monkeypatch, ["s", "s", "s"])  # pruebas y los dos reales
        assert cli.main(["estructura"]) == 0
        datos = json.loads((tmp_path / ".tiza" / "estructura.json").read_text(encoding="utf-8"))
        assert datos["version"] == 2
        assert [c["id"] for c in datos["cursos"]["real"]] == [101, 102]


class TestElegirCursosCli:
    @pytest.mark.parametrize("comando", ["sesion", "empezar"])
    def test_elegir_cursos_vuelve_a_preguntar_y_guarda(self, tmp_path, monkeypatch, comando):
        # Ya hay cursos (9 y 8): con el flag se elige otra vez. Pruebas: opción 2 (1234);
        # reales: lo que queda es la opción 1 (5678). Después, «s» para abrir.
        respuestas = ["2", "1", "s"] + (["n"] if comando == "empezar" else [])
        codigo, _salida, _atendidas = abrir_sesion_falsa(
            tmp_path,
            monkeypatch,
            respuestas,
            cursos={"pruebas": 9, "real": 8},
            comando=comando,
            extra=("--elegir-cursos",),
        )
        assert codigo == 0
        assert config.cargar_carpeta(tmp_path)["cursos"] == {"pruebas": 1234, "real": 5678}

    def test_sin_el_flag_no_pregunta_aunque_haya_varios(self, tmp_path, monkeypatch):
        codigo, salida, _ = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["s"], cursos={"pruebas": 1234, "real": [5678, 5679]}
        )
        assert codigo == 0
        assert "id 5678" in salida and "id 5679" in salida
        assert "CURSOS REALES" not in salida

    def test_elige_varios_reales_de_golpe(self, tmp_path, monkeypatch):
        moodle = MoodleFalso(
            cursos=[
                {"id": 1, "nombre": "Pruebas"},
                {"id": 101, "nombre": "1º A"},
                {"id": 102, "nombre": "1º B"},
            ]
        )
        codigo, _, _ = abrir_sesion_falsa(
            tmp_path, monkeypatch, ["1", "2,1", "s"], moodle=moodle, cursos={}
        )
        assert codigo == 0
        assert config.cargar_carpeta(tmp_path)["cursos"] == {"pruebas": 1, "real": [102, 101]}


class TestOrdenarEnCli:
    def dos_paginas(self, tmp_path):
        for nombre in ("Uno", "Dos"):
            (tmp_path / f"{nombre.lower()}.md").write_text(
                f"---\ntipo: pagina\nnombre: {nombre}\nseccion: 3\n---\n\nTexto\n", encoding="utf-8"
            )

    def aula(self):
        return MoodleFalso(
            secciones=[
                {
                    "numero": 3,
                    "nombre": "Tema 3",
                    "id": 30,
                    "modulos": [
                        {"cmid": 1, "nombre": "Dos", "tipo": "pagina"},
                        {"cmid": 2, "nombre": "Uno", "tipo": "pagina"},
                    ],
                }
            ]
        )

    def test_sin_tty_ni_sesion_pide_empezar_y_no_pide_password(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        self.dos_paginas(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["ordenar", "uno.md", "dos.md", "--en", "pruebas"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["SIN_SESION"]

    def test_con_sesion_usa_el_buzon_con_el_comando_ordenar(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        self.dos_paginas(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe_ok(comando="ordenar")

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["ordenar", "uno.md", "dos.md", "--en", "real"]) == 0
        enviada = capturado["peticion"]
        assert (enviada["comando"], enviada["entorno"], enviada["ficheros"]) == (
            "ordenar",
            "real",
            ["uno.md", "dos.md"],
        )
        assert enviada["visible"] is None and enviada["solo_fechas"] is False
        buzon.validar_peticion(enviada)

    def test_sesion_incompatible_lo_explica(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        self.dos_paginas(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: False)
        monkeypatch.setattr(buzon, "sesion_incompatible", lambda *a, **k: "9.0.0")
        assert cli.main(["ordenar", "uno.md", "--en", "pruebas"]) == 1
        assert "SESION_INCOMPATIBLE" in leer_informe(tmp_path)["errores"]

    def test_directo_en_pruebas_ordena(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        self.dos_paginas(tmp_path)
        simular_terminal(monkeypatch)
        responder(monkeypatch, ["s"])  # destino
        moodle = self.aula()
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        assert cli.main(["ordenar", "uno.md", "dos.md", "--en", "pruebas"]) == 0
        informe_ = leer_informe(tmp_path)
        assert informe_["comando"] == "ordenar"
        assert [f["accion"] for f in informe_["ficheros"]] == ["ordenada", "ordenada"]
        assert [m["cmid"] for m in moodle.secciones[0]["modulos"]] == [2, 1]

    def test_directo_en_real_ensena_el_orden_y_si_se_dice_que_no_no_mueve(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        self.dos_paginas(tmp_path)
        salida = simular_terminal(monkeypatch)
        responder(monkeypatch, ["n"])  # el resumen de orden
        moodle = self.aula()
        monkeypatch.setattr("tiza.publicar.autenticar", lambda *a, **k: moodle)
        assert cli.main(["ordenar", "uno.md", "dos.md", "--en", "real"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["ABORTADO"]
        assert "Se va a reordenar en el curso REAL" in salida.contenido()
        assert not any(ll[0] == "mover" for ll in moodle.llamadas)

    def test_directo_con_un_fichero_que_no_vale_falla_antes_de_pedir_nada(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        configurar(tmp_path, monkeypatch)
        simular_terminal(monkeypatch)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["ordenar", "no-existe.md", "--en", "pruebas"]) == 1
        assert leer_informe(tmp_path)["comando"] == "ordenar"


class TestCalificadorEnCli:
    """``tiza calificador``: lo pide el agente a la sesión del docente; sin sesión no hay modo directo."""

    def test_sin_sesion(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["calificador", "calificacion.yaml", "--en", "pruebas"]) == 1
        informe_ = leer_informe(tmp_path)
        assert (informe_["comando"], informe_["errores"]) == ("calificador", ["SIN_SESION"])
        assert informe_["entorno"] == "pruebas"
        assert "SIN_SESION" in capsys.readouterr().err

    def test_con_sesion_usa_el_buzon_con_el_comando_calificador(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, espera, *a, **k):
            capturado["peticion"] = peticion
            capturado["espera"] = espera
            return informe_ok(comando="calificador", entorno="real", curso=5678)

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["calificador", "calificacion.yaml", "--en", "real"]) == 0
        assert capturado["espera"] == buzon.ESPERA_CALIFICADOR > buzon.ESPERA_POR_DEFECTO
        enviada = capturado["peticion"]
        assert (enviada["comando"], enviada["entorno"], enviada["ficheros"]) == (
            "calificador",
            "real",
            ["calificacion.yaml"],
        )
        assert enviada["visible"] is None and enviada["solo_fechas"] is False
        buzon.validar_peticion(enviada)

    def test_la_ponderacion_sin_sesion_da_sin_sesion_igual_que_el_calificador(
        self, tmp_path, monkeypatch, capsys
    ):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "ponderacion.yaml").write_text("ponderacion: []\n", encoding="utf-8")
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["calificador", "ponderacion.yaml", "--en", "real"]) == 1
        informe_ = leer_informe(tmp_path)
        assert (informe_["comando"], informe_["errores"]) == ("calificador", ["SIN_SESION"])
        assert informe_["entorno"] == "real"
        assert "SIN_SESION" in capsys.readouterr().err

    def test_la_ponderacion_con_sesion_envia_el_yaml_por_el_buzon(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, espera, *a, **k):
            capturado["peticion"] = peticion
            capturado["espera"] = espera
            return informe_ok(comando="calificador", entorno="real", curso=5678)

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["calificador", "ponderacion.yaml", "--en", "real"]) == 0
        assert capturado["espera"] == buzon.ESPERA_CALIFICADOR
        enviada = capturado["peticion"]
        assert (enviada["comando"], enviada["entorno"], enviada["ficheros"]) == (
            "calificador",
            "real",
            ["ponderacion.yaml"],
        )
        buzon.validar_peticion(enviada)

    def test_sesion_incompatible_lo_explica(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: False)
        monkeypatch.setattr(buzon, "sesion_incompatible", lambda *a, **k: "0.25.0")
        assert cli.main(["calificador", "calificacion.yaml", "--en", "pruebas"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["SESION_INCOMPATIBLE"]

    def test_el_destino_y_el_esquema_son_obligatorios(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit):
            cli.main(["calificador", "calificacion.yaml"])
        with pytest.raises(SystemExit):
            cli.main(["calificador", "--en", "pruebas"])

    def test_comprobar_acepta_el_esquema(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "calificacion.yaml").write_text(
            "organizacion: elementos\nelementos:\n  - {id: RA1, nombre: Redes, peso: 100}\n"
            "evaluaciones:\n  - {nombre: Primera, secciones: [1]}\nfinal: {de: elementos}\n",
            encoding="utf-8",
        )
        assert cli.main(["comprobar", "calificacion.yaml"]) == 0
        assert leer_informe(tmp_path)["comando"] == "comprobar"
        assert (tmp_path / ".tiza" / "cobertura.json").is_file()
        assert "Paso COBERTURA: ok — .tiza/cobertura.json" in capsys.readouterr().out


class TestCopia:
    """``tiza copia``: la pide el agente a la sesión del docente; sin sesión no hay modo directo."""

    def test_copia_sin_sesion(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(terminal, "pedir_password", lambda: pytest.fail("sin contraseña"))
        assert cli.main(["copia", "pruebas"]) == 1
        informe_ = leer_informe(tmp_path)
        assert (informe_["comando"], informe_["errores"]) == ("copia", ["SIN_SESION"])
        assert "SIN_SESION" in capsys.readouterr().err

    def test_con_sesion_usa_el_buzon_con_el_comando_copia(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        salida = simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}
        hecha = informe.CopiaHecha(
            "pruebas", ".tiza/copias/pruebas-20261019-1030.mbz", 1234, {"page": 3}, True
        )

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe.crear("copia", "ok", [], [], [], "pruebas", 1234, [hecha])

        monkeypatch.setattr(buzon, "enviar", enviar)
        assert cli.main(["copia", "pruebas"]) == 0
        enviada = capturado["peticion"]
        assert (enviada["comando"], enviada["curso"]) == ("copia", "pruebas")
        assert enviada["ficheros"] == [] and enviada["entorno"] is None
        buzon.validar_peticion(enviada)
        texto = salida.contenido()
        assert ".tiza/copias/pruebas-20261019-1030.mbz" in texto and "page 3" in texto

    def test_actividad_pide_la_copia_de_esos_ficheros(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        capturado: dict = {}

        def enviar(dir_tiza, peticion, *a, **k):
            capturado["peticion"] = peticion
            return informe.crear("copia", "ok", [], [], [], "real", 5678, [])

        monkeypatch.setattr(buzon, "enviar", enviar)
        argumentos = ["copia", "real", "--actividad", "a.md", "--actividad", "aula/b.html"]
        assert cli.main(argumentos) == 0
        enviada = capturado["peticion"]
        assert (enviada["comando"], enviada["curso"]) == ("copia", "real")
        assert enviada["ficheros"] == ["a.md", "aula/b.html"] and enviada["entorno"] is None
        buzon.validar_peticion(enviada)

    def test_el_error_de_la_sesion_sale_con_su_que_hacer(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        salida = simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: True)
        monkeypatch.setattr(
            buzon,
            "enviar",
            lambda *a, **k: informe.crear("copia", "error", [], [], ["COPIA_NO_PERMITIDA"]),
        )
        assert cli.main(["copia", "real"]) == 1
        assert "Qué hacer (COPIA_NO_PERMITIDA)" in salida.contenido()

    def test_sesion_incompatible_lo_explica(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        simular_terminal(monkeypatch, interactiva=False)
        monkeypatch.setattr(buzon, "sesion_activa", lambda *a, **k: False)
        monkeypatch.setattr(buzon, "sesion_incompatible", lambda *a, **k: "0.22.0")
        assert cli.main(["copia", "pruebas"]) == 1
        assert leer_informe(tmp_path)["errores"] == ["SESION_INCOMPATIBLE"]

    def test_el_curso_es_obligatorio(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit):
            cli.main(["copia"])
