"""Herramienta de administración de La Huerta.

Se ejecuta en el servidor, con el Python del entorno virtual y con sudo,
porque lee la configuración del fichero de entorno del servicio, que solo
puede leer root. Desde la carpeta del repositorio:

    sudo api/.venv/bin/python api/gestion.py preparar
    sudo api/.venv/bin/python api/gestion.py crear-usuario ana cliente
    sudo api/.venv/bin/python api/gestion.py usuarios

    preparar       Crea las tablas que falten y, si están vacías, carga el
                   catálogo y los cupones de productos.json y cupones.json.
                   Se puede repetir sin miedo: no borra nada.
    crear-usuario  Crea un usuario con rol cliente o admin. Pide la
                   contraseña (no se ve al escribirla).
    usuarios       Lista los usuarios y su rol (nunca las contraseñas).

Opción: --env FICHERO para usar otro fichero de entorno
(por defecto, /etc/la-huerta/api.env).
"""

import sys

sys.dont_write_bytecode = True  # que root no deje __pycache__ en el repositorio

import argparse
import getpass
import json
import os
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
FICHERO_ENV = "/etc/la-huerta/api.env"


def cargar_entorno(ruta):
    """Lee las líneas NOMBRE=valor del fichero de entorno, como hace systemd."""
    try:
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    except PermissionError:
        sys.exit("No puedo leer " + ruta + ". ¿Has puesto sudo delante?")
    except FileNotFoundError:
        sys.exit("No existe " + ruta + ". Créalo antes (ver README).")
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        os.environ.setdefault(nombre.strip(), valor.strip().strip('"').strip("'"))


def preparar():
    import bd

    with bd.conectar() as conexion:
        conexion.execute(bd.TABLAS)
        print("Tablas: productos, cupones, usuarios, pedidos, lineas_pedido")

        if conexion.execute("SELECT count(*) FROM productos").fetchone()[0] == 0:
            productos = json.loads((CARPETA / "productos.json").read_text(encoding="utf-8"))
            for p in productos:
                conexion.execute(
                    "INSERT INTO productos (id, nombre, categoria, precio, unidad, icono, stock) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (p["id"], p["nombre"], p["categoria"], p["precio"], p["unidad"], p["icono"], p["stock"]),
                )
            print("Catálogo cargado de productos.json:", len(productos), "productos")
        else:
            print("El catálogo ya tenía datos: no se ha tocado")

        if conexion.execute("SELECT count(*) FROM cupones").fetchone()[0] == 0:
            cupones = json.loads((CARPETA / "cupones.json").read_text(encoding="utf-8"))
            for codigo, c in cupones.items():
                conexion.execute(
                    "INSERT INTO cupones (codigo, tipo, valor) VALUES (%s, %s, %s)",
                    (codigo, c["tipo"], c["valor"]),
                )
            print("Cupones cargados de cupones.json:", len(cupones), "cupones")
        else:
            print("Los cupones ya tenían datos: no se han tocado")


def crear_usuario(nombre, rol):
    import bd

    clave = getpass.getpass("Contraseña para " + nombre + ": ")
    if len(clave) < 8:
        sys.exit("La contraseña tiene que tener al menos 8 caracteres.")
    if getpass.getpass("Repítela: ") != clave:
        sys.exit("Las dos contraseñas no coinciden.")

    with bd.conectar() as conexion:
        if conexion.execute("SELECT 1 FROM usuarios WHERE nombre = %s", (nombre,)).fetchone():
            sys.exit("Ya existe un usuario " + nombre + ".")
        conexion.execute(
            "INSERT INTO usuarios (nombre, clave, rol) VALUES (%s, %s, %s)",
            (nombre, bd.hashear_clave(clave), rol),
        )
    print("Usuario creado:", nombre, "(" + rol + ")")


def listar_usuarios():
    import bd

    with bd.conectar() as conexion:
        filas = conexion.execute(
            "SELECT nombre, rol, to_char(creado, 'DD/MM/YYYY HH24:MI') FROM usuarios ORDER BY id"
        ).fetchall()
    if not filas:
        print("Todavía no hay usuarios.")
    for nombre, rol, creado in filas:
        print(f"{nombre:<15} {rol:<8} creado el {creado}")


def main():
    analizador = argparse.ArgumentParser(description="Administración de La Huerta")
    analizador.add_argument("--env", default=FICHERO_ENV, help="fichero de entorno")
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("preparar", help="crear las tablas y cargar los datos")
    nuevo = ordenes.add_parser("crear-usuario", help="crear un usuario")
    nuevo.add_argument("nombre")
    nuevo.add_argument("rol", choices=["cliente", "admin"])
    ordenes.add_parser("usuarios", help="listar los usuarios")
    argumentos = analizador.parse_args()

    cargar_entorno(argumentos.env)
    sys.path.insert(0, str(CARPETA))

    try:
        if argumentos.orden == "preparar":
            preparar()
        elif argumentos.orden == "crear-usuario":
            crear_usuario(argumentos.nombre, argumentos.rol)
        else:
            listar_usuarios()
    except Exception as error:  # psycopg y otros: mensaje corto, sin traza
        sys.exit("ERROR: " + str(error).strip())


if __name__ == "__main__":
    main()
