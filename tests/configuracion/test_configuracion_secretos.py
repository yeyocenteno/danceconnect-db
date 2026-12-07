import runpy
import secrets
from pathlib import Path
from unittest.mock import MagicMock

import mysql.connector
import pytest
from dotenv import dotenv_values


@pytest.fixture
def mysql_simulado(monkeypatch):
    variables = {
        "MYSQL_HOST": "mysql.example.invalid",
        "MYSQL_USER": "importador_de_prueba",
        "MYSQL_PASSWORD": secrets.token_urlsafe(16),
        "MYSQL_DATABASE": "danceconnect_test",
        "MYSQL_PORT": "3307",
    }
    for nombre, valor in variables.items():
        monkeypatch.setenv(nombre, valor)

    conexion = MagicMock()
    conexion.__enter__.return_value = conexion
    cursor = conexion.cursor.return_value.__enter__.return_value
    conectar = MagicMock(return_value=conexion)
    monkeypatch.setattr(mysql.connector, "connect", conectar)
    return variables, conectar, conexion, cursor


def test_importar_cargador_no_abre_conexion_mysql(mysql_simulado):
    _, conectar, _, _ = mysql_simulado

    runpy.run_module("cargar_datos")

    conectar.assert_not_called()


def test_cargador_lee_mysql_del_entorno_y_persiste_los_csv(tmp_path, monkeypatch, mysql_simulado):
    from cargar_datos import main

    variables, conectar, conexion, cursor = mysql_simulado
    monkeypatch.chdir(tmp_path)
    (tmp_path / "usuarios.csv").write_text(
        "id,email,name,username,picture,role,bio\n"
        "u1,usuario@example.invalid,Usuario,usuario,,student,\n",
        encoding="utf-8",
    )
    (tmp_path / "clases.csv").write_text(
        "id,publisherId,name,description,style,difficulty,"
        "thumbnailUrl,videoUrl,duration,publishDate\n"
        "c1,u1,Salsa,,Salsa,Principiante,,,60,2026-01-01 12:00:00\n",
        encoding="utf-8",
    )

    assert main() == 0

    conectar.assert_called_once_with(
        host=variables["MYSQL_HOST"],
        user=variables["MYSQL_USER"],
        password=variables["MYSQL_PASSWORD"],
        database=variables["MYSQL_DATABASE"],
        port=3307,
    )
    usuario_insertado, clase_insertada = cursor.execute.call_args_list
    assert usuario_insertado.args[1][:2] == ("u1", "usuario@example.invalid")
    assert clase_insertada.args[1][:2] == ("c1", "u1")
    conexion.commit.assert_called_once_with()


@pytest.mark.parametrize(
    ("variable", "valor"), [("MYSQL_PASSWORD", ""), ("MYSQL_PORT", "invalido")]
)
def test_cargador_rechaza_configuracion_invalida_antes_de_conectar(
    monkeypatch, capsys, mysql_simulado, variable, valor
):
    from cargar_datos import main

    _, conectar, _, _ = mysql_simulado
    monkeypatch.setenv(variable, valor)

    assert main() == 1
    assert variable in capsys.readouterr().out
    conectar.assert_not_called()


def test_configuracion_flask_lee_secret_key_del_entorno_sin_valor_por_defecto(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    assert runpy.run_module("config")["Config"].SECRET_KEY is None

    clave = secrets.token_urlsafe(32)
    monkeypatch.setenv("SECRET_KEY", clave)
    assert runpy.run_module("config")["Config"].SECRET_KEY == clave


def test_cargador_pide_el_csv_local_de_usuarios_sin_conectar(
    tmp_path, monkeypatch, capsys, mysql_simulado
):
    from cargar_datos import main

    _, conectar, _, _ = mysql_simulado
    monkeypatch.chdir(tmp_path)
    (tmp_path / "clases.csv").touch()

    assert main() == 1
    assert "usuarios.csv" in capsys.readouterr().out
    conectar.assert_not_called()


def test_plantilla_env_enumera_variables_sin_valores():
    raiz = Path(__file__).resolve().parents[2]
    plantilla = dotenv_values(raiz / ".env.example")

    assert {
        "DATABASE_URL",
        "JWT_SECRET_KEY",
        "MYSQL_PASSWORD",
        "MYSQL_ROOT_PASSWORD",
        "SPOTIFY_CLIENT_SECRET",
    } <= plantilla.keys()
    assert all(valor == "" for valor in plantilla.values())
