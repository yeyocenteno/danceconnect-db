import csv
import os
from datetime import datetime
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv


ARCHIVO_USUARIOS = Path("usuarios.csv")
ARCHIVO_CLASES = Path("clases.csv")


def _configuracion_mysql():
    variables = {
        "host": "MYSQL_HOST",
        "user": "MYSQL_USER",
        "password": "MYSQL_PASSWORD",
        "database": "MYSQL_DATABASE",
    }
    configuracion = {campo: os.getenv(variable) for campo, variable in variables.items()}
    faltantes = [variable for campo, variable in variables.items() if not configuracion[campo]]
    if faltantes:
        raise ValueError(f"Configura estas variables de MySQL: {', '.join(faltantes)}")

    try:
        puerto = int(os.getenv("MYSQL_PORT") or "3306")
    except ValueError:
        raise ValueError("MYSQL_PORT debe ser un entero entre 1 y 65535.") from None
    if not 1 <= puerto <= 65535:
        raise ValueError("MYSQL_PORT debe ser un entero entre 1 y 65535.")
    return {**configuracion, "port": puerto}


def _cargar_archivos(cursor):
    # 2. Cargar la tabla de Usuarios
    print("Step 1: Cargando registros en la tabla 'usuarios'...")
    usuarios_cargados = 0
    usuarios_errores = 0

    # Usamos 'utf-8-sig' por si el archivo viene de Excel con BOM
    with ARCHIVO_USUARIOS.open(encoding='utf-8-sig', errors='replace') as f:
        reader = csv.DictReader(f)
        for row in reader:
            sql = """INSERT INTO usuarios (id, email, name, username, picture, role, bio)
                     VALUES (%s, %s, %s, %s, %s, %s, %s)"""
            try:
                cursor.execute(sql, (
                    row['id'].strip(),
                    row['email'].strip(),
                    row['name'].strip(),
                    row['username'].strip(),
                    row['picture'].strip(),
                    row['role'].strip(),
                    row['bio'].strip()
                ))
                usuarios_cargados += 1
            except mysql.connector.Error as err:
                # Si el usuario ya existe o hay duplicados, te avisa pero no rompe el flujo
                print(f"   [Aviso] No se pudo cargar usuario {row.get('username')}: {err.msg}")
                usuarios_errores += 1

    print(f"-> Fin usuarios. Éxito: {usuarios_cargados} | Saltados/Errores: {usuarios_errores}\n")


    # 3. Cargar la tabla de Clases
    print("Step 2: Cargando registros en la tabla 'clases'...")
    clases_cargadas = 0
    clases_errores = 0

    with ARCHIVO_CLASES.open(encoding='utf-8-sig', errors='replace') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Asegurar que la duración sea un entero puro
            try:
                duracion_final = int(float(row['duration'].strip()))
            except (ValueError, TypeError):
                duracion_final = 0

            # Formatear la fecha dinámicamente para MySQL
            fecha_str = row['publishDate'].strip()
            fecha_mysql = None

            # Intentar procesar formatos de fecha comunes (con o sin segundos)
            for formato in ('%m/%d/%Y %H:%M', '%m/%d/%Y %H:%M:%S', '%Y-%m-%d %H:%M:%S'):
                try:
                    fecha_obj = datetime.strptime(fecha_str, formato)
                    fecha_mysql = fecha_obj.strftime('%Y-%m-%d %H:%M:%S')
                    break
                except ValueError:
                    continue

            # Si el formato es irreconocible, asignamos la hora actual del sistema
            if not fecha_mysql:
                fecha_mysql = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            sql = """INSERT INTO clases
                     (id, publisherId, name, description, style, difficulty, thumbnailUrl, videoUrl, duration, publishDate)
                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
            try:
                cursor.execute(sql, (
                    row['id'].strip(),
                    row['publisherId'].strip(),
                    row['name'].strip(),
                    row['description'].strip(),
                    row['style'].strip(),
                    row['difficulty'].strip(),
                    row['thumbnailUrl'].strip(),
                    row['videoUrl'].strip(),
                    duracion_final,
                    fecha_mysql
                ))
                clases_cargadas += 1
            except mysql.connector.Error as err:
                print(f"   [Aviso] No se pudo cargar clase ID {row.get('id')}: {err.msg}")
                clases_errores += 1

    print(f"-> Fin clases. Éxito: {clases_cargadas} | Saltadas/Errores: {clases_errores}\n")
    return usuarios_cargados, clases_cargadas


def main():
    load_dotenv()
    try:
        configuracion = _configuracion_mysql()
    except ValueError as error:
        print(error)
        return 1

    faltantes = [
        str(archivo) for archivo in (ARCHIVO_USUARIOS, ARCHIVO_CLASES) if not archivo.is_file()
    ]
    if faltantes:
        print(f"Proporciona estos archivos CSV locales: {', '.join(faltantes)}")
        return 1

    try:
        with mysql.connector.connect(**configuracion) as db:
            with db.cursor() as cursor:
                usuarios_cargados, clases_cargadas = _cargar_archivos(cursor)
            db.commit()
    except mysql.connector.Error:
        print("No se pudo completar la carga en MySQL.")
        return 1

    print("=== ¡PROCESO DE CARGA MASIVA TERMINADO ===")
    print(f"Total registros guardados con éxito -> Usuarios: {usuarios_cargados}, Clases: {clases_cargadas}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
