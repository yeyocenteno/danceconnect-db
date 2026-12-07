import base64
import json
import os
import uuid
from pathlib import Path

from Crypto.Cipher import AES


def _clave_aes_heredada():
    valor = os.getenv("NFS_AES_KEY_BASE64")
    if not valor:
        raise RuntimeError("Configura NFS_AES_KEY_BASE64 para usar JSON cifrado del NFS.")
    try:
        clave = base64.b64decode(valor, validate=True)
    except ValueError:
        raise RuntimeError("NFS_AES_KEY_BASE64 debe tener formato Base64 válido.") from None
    if len(clave) not in (16, 24, 32):
        raise RuntimeError("NFS_AES_KEY_BASE64 debe representar 16, 24 o 32 bytes.")
    return clave


def cifrar(texto):
    datos = texto.encode("utf-8")
    datos += b" " * (AES.block_size - len(datos) % AES.block_size)
    cipher = AES.new(_clave_aes_heredada(), AES.MODE_ECB)
    return base64.b64encode(cipher.encrypt(datos)).decode("ascii")


def descifrar(texto_cifrado):
    datos = base64.b64decode(texto_cifrado.strip(), validate=True)
    if not datos or len(datos) % AES.block_size:
        raise ValueError("El JSON cifrado no contiene bloques AES válidos.")
    cipher = AES.new(_clave_aes_heredada(), AES.MODE_ECB)
    return cipher.decrypt(datos).decode("utf-8").strip()


def leer_json(ruta_completa):
    try:
        with open(ruta_completa, encoding="utf-8") as archivo:
            contenido = archivo.read()
        if not contenido.strip():
            return []
        try:
            return json.loads(contenido)
        except json.JSONDecodeError:
            return json.loads(descifrar(contenido))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        print(f"Error leyendo {ruta_completa}: {error}")
        return []


def guardar_json(path, data):
    datos_cifrados = cifrar(json.dumps(data))
    ruta = Path(path)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8") as archivo:
        archivo.write(datos_cifrados)


def generar_uuid():
    """Genera un ID único global (UUID v4) para las nuevas clases."""
    return str(uuid.uuid4())
