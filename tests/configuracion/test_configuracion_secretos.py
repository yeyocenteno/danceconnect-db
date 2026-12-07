import base64
import json
import runpy
import secrets
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import mysql.connector
import pytest
from Crypto.Cipher import AES
from dotenv import dotenv_values

from utils import cifrar, descifrar, generar_uuid, guardar_json, leer_json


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
        "NFS_AES_KEY_BASE64",
        "SPOTIFY_CLIENT_SECRET",
    } <= plantilla.keys()
    assert all(valor == "" for valor in plantilla.values())


def test_leer_json_plano_y_generar_uuid_sin_clave_nfs(tmp_path, monkeypatch):
    monkeypatch.delenv("NFS_AES_KEY_BASE64", raising=False)
    archivo = tmp_path / "plano.json"
    archivo.write_text('{"estilo": "Danza"}', encoding="utf-8")

    assert leer_json(archivo) == {"estilo": "Danza"}
    assert leer_json(tmp_path / "ausente.json") == []
    assert UUID(generar_uuid()).version == 4


def test_clave_del_entorno_conserva_lectura_de_json_cifrado_heredado(tmp_path, monkeypatch):
    clave = secrets.token_bytes(16)
    monkeypatch.setenv("NFS_AES_KEY_BASE64", base64.b64encode(clave).decode("ascii"))
    datos = {"estilo": "Danzón"}
    texto = json.dumps(datos)
    datos_heredados = (texto + " " * (16 - len(texto) % 16)).encode("utf-8")
    cifrado_heredado = AES.new(clave, AES.MODE_ECB).encrypt(datos_heredados)
    archivo = tmp_path / "heredado.json"
    archivo.write_bytes(base64.b64encode(cifrado_heredado))

    assert leer_json(archivo) == datos

    guardar_json(archivo, datos)
    assert base64.b64decode(archivo.read_bytes()) == cifrado_heredado


@pytest.mark.parametrize("valor", ["", "no-es-base64", "YWJj"], ids=["ausente", "base64", "longitud"])
def test_cifrar_sin_clave_nfs_valida_falla_sin_crear_archivo(tmp_path, monkeypatch, valor):
    monkeypatch.setenv("NFS_AES_KEY_BASE64", valor)
    archivo = tmp_path / "sin-clave.json"

    with pytest.raises(RuntimeError, match="NFS_AES_KEY_BASE64"):
        guardar_json(archivo, {"estilo": "Danza"})

    assert not archivo.exists()


def test_cifrar_y_descifrar_texto_utf8_con_padding_por_bytes(monkeypatch):
    clave = base64.b64encode(secrets.token_bytes(32)).decode("ascii")
    monkeypatch.setenv("NFS_AES_KEY_BASE64", clave)
    texto = "México · Danzón"

    assert descifrar(cifrar(texto)) == texto
